"""Extract the cached SWGoH Cantina and selected character prefabs as GLB.

This reads Unity's downloaded asset bundles and writes browser-ready static
meshes under assets/cantina/. The Unity source files are never modified.
Requires UnityPy, numpy, and Pillow in the invoking Python environment.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import struct
from pathlib import Path

import numpy as np
import UnityPy
from PIL import Image
from UnityPy.helpers.MeshHelper import MeshHandler,unpack_ints


DEFAULT_CACHE = Path.home() / "AppData/LocalLow/Unity/Electronic Arts_SWGoH"
DEFAULT_MODELS = [
    "luke_ep4", "mandalorian", "leia_princess", "jediconsular",
    "visas_marr", "savageopress", "obiwanep4", "fifthbrother",
    "kylo_unmasked",
]
REFLECTION = np.diag([1.0, 1.0, -1.0, 1.0])


def object_key(value):
    reader = getattr(value, "object_reader", None)
    source = getattr(reader, "assetsfile", None) if reader else None
    return (getattr(source, "name", ""), getattr(reader, "path_id", 0), getattr(value, "m_Name", ""))


def bundle_data(cache: Path, name: str) -> Path:
    matches = list((cache / name).rglob("__data"))
    if not matches:
        raise FileNotFoundError(f"No cached bundle data for {name}")
    return max(matches, key=lambda item: item.stat().st_mtime)


def load_bundle(cache: Path, name: str, *, include_animation=True):
    path = bundle_data(cache, name)
    env = UnityPy.load(str(path))
    for dependency in ("shared_resourcecontainer", "shared_shadercontainer", *(("shared_animationcontainer",) if include_animation else ())):
        try:
            env.load_file(str(bundle_data(cache, dependency)))
        except FileNotFoundError:
            pass
    source_name = next(obj.assets_file.name for obj in env.objects if obj.type.name == "GameObject")
    return env, path, source_name


def as_vec(value, width: int) -> np.ndarray:
    if hasattr(value, "r"):
        return np.asarray([getattr(value, axis) for axis in "rgba"[:width]], dtype=np.float64)
    if hasattr(value, "x"):
        return np.asarray([getattr(value, axis) for axis in "xyzw"[:width]], dtype=np.float64)
    return np.asarray(value, dtype=np.float64).reshape(width)


def local_matrix(transform) -> np.ndarray:
    p = as_vec(transform.m_LocalPosition, 3)
    q = as_vec(transform.m_LocalRotation, 4)
    s = as_vec(transform.m_LocalScale, 3)
    x, y, z, w = q
    result = np.eye(4)
    result[:3, :3] = np.asarray([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]) @ np.diag(s)
    result[:3, 3] = p
    return result


def transform_maps(objects, *, activate_roots=False):
    gameobjects, transforms, transform_for_go = {}, {}, {}
    for obj in objects:
        if obj.type.name != "GameObject":
            continue
        go = obj.read()
        gameobjects[obj.path_id] = go
        for ptr in go.m_Components:
            component = ptr.read()
            if type(component).__name__ == "Transform":
                transforms[component.object_reader.path_id] = component
                transform_for_go[obj.path_id] = component
    world_cache = {}

    def world(path_id):
        if path_id in world_cache:
            return world_cache[path_id]
        transform = transforms.get(path_id)
        if transform is None:
            return np.eye(4)
        own = local_matrix(transform)
        parent = transform.m_Father.m_PathID
        result = world(parent) @ own if parent in transforms else own
        world_cache[path_id] = result
        return result

    active_cache = {}

    def active(go_id):
        if go_id in active_cache:
            return active_cache[go_id]
        go = gameobjects.get(go_id)
        if go is None:
            active_cache[go_id] = False
            return False
        transform = transform_for_go.get(go_id)
        father = transform.m_Father.read() if transform and transform.m_Father.m_PathID else None
        parent = father.m_GameObject.m_PathID if father else 0
        # A character prefab may be pooled inactive until the game spawns it.
        # Standalone previews activate that outer root, while retaining native
        # disabled child branches (alternate weapons, VFX and LOD variants).
        if not go.m_IsActive and not (activate_roots and not parent):
            active_cache[go_id] = False
            return False
        answer = active(parent) if parent else True
        active_cache[go_id] = answer
        return answer

    return gameobjects, transforms, transform_for_go, world, active


def matrix4(value) -> np.ndarray:
    return np.asarray([[getattr(value, f"e{r}{c}") for c in range(4)] for r in range(4)], dtype=np.float64)


def compressed_skin_weights(weight_data, index_data, vertex_count):
    """Unity compressed skin: three explicit 5-bit weights, implicit fourth.

    Keep the accumulator in integer 0..31 units until each weight is divided
    by31. UnityPy's implicit `1 - sum` mixes units and produces negative
    fourth weights; clamping those values would still leave incorrect poses.
    """
    weights=np.zeros((vertex_count,4),dtype=np.float32)
    indices=np.zeros((vertex_count,4),dtype=np.int32)
    bone_indices=iter(index_data);vertex=slot=total=0
    for value in weight_data:
        value=int(value)
        if vertex>=vertex_count or not 0<=value<=31 or total+value>31:
            raise ValueError('Invalid compressed skin weight stream')
        try:indices[vertex,slot]=int(next(bone_indices))
        except StopIteration:raise ValueError('Truncated compressed bone index stream') from None
        weights[vertex,slot]=value/31;total+=value;slot+=1
        if total==31:
            vertex+=1;slot=total=0
        elif slot==3:
            weights[vertex,3]=(31-total)/31
            try:indices[vertex,3]=int(next(bone_indices))
            except StopIteration:raise ValueError('Missing implicit-weight bone index') from None
            vertex+=1;slot=total=0
    if vertex!=vertex_count or slot or next(bone_indices,None) is not None:
        raise ValueError('Compressed skin stream does not match vertex count')
    return indices,weights


def normalized_vertex_weights(values,channel_format):
    weights=np.asarray(values)
    if channel_format in (2,4) and np.issubdtype(weights.dtype,np.integer):
        weights=weights.astype(np.float32)/(255 if channel_format==2 else 65535)
    return weights.astype(np.float32)


def compact_skin(bones,indices,weights):
    positive=weights>0;used=np.unique(indices[positive]);remapped=np.zeros_like(indices)
    for new,old in enumerate(used):remapped[(indices==old)&positive]=new
    return dict(bones=[bones[int(index)] for index in used],indices=remapped,weights=weights)


def native_lightmap_uvs(values,scale_offset):
    result=np.asarray(values,dtype=np.float32).reshape((-1,2)).copy()
    sx,sy,ox,oy=scale_offset
    result[:,0]=result[:,0]*sx+ox;result[:,1]=1-(result[:,1]*sy+oy)
    return result


def mesh_arrays(mesh):
    handler = MeshHandler(mesh)
    handler.process()
    positions = np.asarray(handler.m_Vertices, dtype=np.float32).reshape((-1, 3))
    compressed=mesh.m_CompressedMesh
    if compressed and compressed.m_Weights.m_NumItems:
        indices,weights=compressed_skin_weights(unpack_ints(compressed.m_Weights),unpack_ints(compressed.m_BoneIndices),len(positions))
        handler.m_BoneIndices=indices.tolist();handler.m_BoneWeights=weights.tolist()
    elif len(mesh.m_VertexData.m_Channels)>12:
        channel=mesh.m_VertexData.m_Channels[12]
        if channel.dimension:handler.m_BoneWeights=normalized_vertex_weights(handler.m_BoneWeights,channel.format).tolist()
    normal_data = np.asarray(handler.m_Normals, dtype=np.float32).reshape(-1) if handler.m_Normals else np.zeros(0, dtype=np.float32)
    normal_width = normal_data.size // len(positions) if len(positions) and normal_data.size % len(positions) == 0 else 0
    normals = normal_data.reshape((len(positions), normal_width))[:, :3] if normal_width >= 3 else None
    uv_data = np.asarray(handler.m_UV0, dtype=np.float32).reshape(-1) if handler.m_UV0 else np.zeros(0, dtype=np.float32)
    uv_width = uv_data.size // len(positions) if len(positions) and uv_data.size % len(positions) == 0 else 0
    uvs = uv_data.reshape((len(positions), uv_width))[:, :2] if uv_width >= 2 else np.zeros((len(positions), 2), dtype=np.float32)
    triangles = [np.asarray(part, dtype=np.uint32).reshape(-1) for part in handler.get_triangles()]
    if normals is None or len(normals) != len(positions):
        normals = np.zeros_like(positions)
        for indices in triangles:
            faces = indices.reshape((-1, 3))
            p0, p1, p2 = positions[faces[:, 0]], positions[faces[:, 1]], positions[faces[:, 2]]
            face_normals = np.cross(p1 - p0, p2 - p0)
            for corner in range(3):
                np.add.at(normals, faces[:, corner], face_normals)
        lengths = np.linalg.norm(normals, axis=1)
        normals /= np.maximum(lengths[:, None], 1e-8)
    return positions, normals, uvs, triangles, handler


class Glb:
    def __init__(self):
        self.binary = bytearray()
        self.views, self.accessors = [], []
        self.images, self.textures, self.materials = [], [], []
        self.meshes, self.nodes, self.skins = [], [], []
        self.texture_index, self.material_index = {}, {}
        self.sampler_added = False

    def _append(self, payload: bytes, target=None):
        while len(self.binary) % 4:
            self.binary.append(0)
        offset = len(self.binary)
        self.binary.extend(payload)
        view = {"buffer": 0, "byteOffset": offset, "byteLength": len(payload)}
        if target:
            view["target"] = target
        self.views.append(view)
        return len(self.views) - 1

    def accessor(self, array, kind, component=5126, target=34962):
        dtype = {5126: "<f4", 5123: "<u2", 5125: "<u4"}[component]
        data = np.asarray(array, dtype=dtype)
        width={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[kind]
        if data.size!=len(data)*width:raise ValueError(f'{kind} accessor data does not match its component count')
        count = len(data)
        raw = data.tobytes(order="C")
        view = self._append(raw, target)
        item = {"bufferView": view, "componentType": component, "count": count, "type": kind}
        if component == 5126 and kind == "VEC3" and count:
            item["min"] = data.min(axis=0).astype(float).tolist()
            item["max"] = data.max(axis=0).astype(float).tolist()
        self.accessors.append(item)
        return len(self.accessors) - 1

    def texture(self, unity_texture):
        key = object_key(unity_texture)
        if key in self.texture_index:
            return self.texture_index[key]
        image = unity_texture.image
        if image is None:
            return None
        image = image.convert("RGBA")
        if max(image.size) > 2048:
            image.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
        stream = io.BytesIO()
        image.save(stream, format="PNG", optimize=True)
        view = self._append(stream.getvalue())
        image_index = len(self.images)
        self.images.append({"name": unity_texture.m_Name, "bufferView": view, "mimeType": "image/png"})
        if not self.sampler_added:
            self.samplers = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]
            self.sampler_added = True
        self.textures.append({"source": image_index, "sampler": 0})
        self.texture_index[key] = len(self.textures) - 1
        return self.texture_index[key]

    def material(self, material):
        key = object_key(material)
        if key in self.material_index:
            return self.material_index[key]
        factor = [1.0, 1.0, 1.0, 1.0]
        texture_info = None
        scale, offset = None, None
        mode = 0
        for name, color in material.m_SavedProperties.m_Colors:
            if name == "_Color":
                factor = as_vec(color, 4).astype(float).tolist()
        for name, value in material.m_SavedProperties.m_Floats:
            if name == "_Mode":
                mode = int(value)
        for name, entry in material.m_SavedProperties.m_TexEnvs:
            if name != "_MainTex" or not entry.m_Texture.m_PathID:
                continue
            try:
                texture_id = self.texture(entry.m_Texture.read())
                if texture_id is not None:
                    texture_info = {"index": texture_id}
                    uv_scale = as_vec(entry.m_Scale, 2).astype(float).tolist()
                    uv_offset = as_vec(entry.m_Offset, 2).astype(float).tolist()
                    if uv_scale != [1.0, 1.0] or uv_offset != [0.0, 0.0]:
                        scale, offset = uv_scale, uv_offset
            except Exception:
                pass
        pbr = {"baseColorFactor": factor, "metallicFactor": 0.0, "roughnessFactor": 0.88}
        if texture_info:
            pbr["baseColorTexture"] = texture_info
        item = {"name": material.m_Name, "pbrMetallicRoughness": pbr, "doubleSided": True}
        shader=material.m_Shader.read()
        shader_name=getattr(getattr(shader,'m_ParsedForm',None),'m_Name',None) or getattr(shader,'m_Name','')
        native=dict(shader=shader_name,colors={name:as_vec(color,4).astype(float).tolist() for name,color in material.m_SavedProperties.m_Colors},floats={name:float(value) for name,value in material.m_SavedProperties.m_Floats},textures={})
        state=shader.m_ParsedForm.m_SubShaders[0].m_Passes[0].m_State
        resolve=lambda entry:native['floats'].get(entry.name,entry.val)
        native['pass']=dict(culling=resolve(state.culling),depthWrite=bool(resolve(state.zWrite)),srcBlend=resolve(state.rtBlend0.srcBlend),dstBlend=resolve(state.rtBlend0.destBlend))
        for name,entry in material.m_SavedProperties.m_TexEnvs:
            if name not in ('_Mask','_ScanTex','_MaskTex','_Layer2Tex','_Layer3Tex','_MatCap','_MatCapB') or not entry.m_Texture.m_PathID:continue
            texture_id=self.texture(entry.m_Texture.read())
            if texture_id is not None:native['textures'][name]=dict(index=texture_id,scale=as_vec(entry.m_Scale,2).astype(float).tolist(),offset=as_vec(entry.m_Offset,2).astype(float).tolist())
        item['extras']={'nativeMaterial':native}
        if mode in (2, 3) or factor[3] < 0.999:
            item["alphaMode"] = "BLEND"
        if texture_info and (scale or offset):
            uv_scale=scale or [1.0,1.0];uv_offset=offset or [0.0,0.0]
            texture_info.setdefault('extensions',{})['KHR_texture_transform']={'scale':uv_scale,'offset':[uv_offset[0],1.0-uv_scale[1]-uv_offset[1]]}
        self.materials.append(item)
        self.material_index[key] = len(self.materials) - 1
        return self.material_index[key]

    def mesh(self, name, positions, normals, uvs, submeshes, skin=None,*,uv1=None):
        primitives = []
        position_id = self.accessor(positions, "VEC3")
        normal_id = self.accessor(normals, "VEC3")
        uv_id = self.accessor(uvs, "VEC2")
        light_uv_id=self.accessor(uv1,'VEC2') if uv1 is not None else None
        skin_attributes={}
        if skin is not None:
            arrays={}
            for key in ('indices','weights'):
                array=np.asarray(skin[key])
                if array.ndim!=2 or not 1<=array.shape[1]<=4:raise ValueError('Unsupported skin influence width')
                arrays[key]=np.pad(array,((0,0),(0,4-array.shape[1])))
            skin_attributes={"JOINTS_0":self.accessor(arrays['indices'],'VEC4',5123),"WEIGHTS_0":self.accessor(arrays['weights'],'VEC4')}
        for indices, material_id in submeshes:
            if not len(indices):
                continue
            max_index = int(indices.max(initial=0))
            component = 5123 if max_index < 65536 else 5125
            index_id = self.accessor(indices, "SCALAR", component, 34963)
            primitive = {"attributes": {"POSITION": position_id, "NORMAL": normal_id, "TEXCOORD_0": uv_id}, "indices": index_id, "mode": 4}
            primitive['attributes'].update(skin_attributes)
            if material_id is not None:
                primitive["material"] = material_id
            primitives.append(primitive)
            if light_uv_id is not None:primitive['attributes']['TEXCOORD_1']=light_uv_id
        self.meshes.append({"name": name, "primitives": primitives})
        return len(self.meshes) - 1

    def node(self, name, mesh_id, matrix=None):
        node = {"name": name, "mesh": mesh_id}
        if matrix is not None:
            node["matrix"] = np.asarray(matrix, dtype=np.float64).reshape(16, order="F").astype(float).tolist()
        self.nodes.append(node)
        return len(self.nodes) - 1

    def write(self, path: Path, extras=None):
        children={child for node in self.nodes for child in node.get('children',[])}
        gltf = {
            "asset": {"version": "2.0", "generator": "SWGoH Unity cache extractor"},
            "scene": 0,
            "scenes": [{"nodes": [index for index in range(len(self.nodes)) if index not in children]}],
            "nodes": self.nodes,
            "meshes": self.meshes,
            "materials": self.materials,
            "textures": self.textures,
            "images": self.images,
            "samplers": getattr(self, "samplers", []),
            "bufferViews": self.views,
            "accessors": self.accessors,
            "buffers": [{"byteLength": len(self.binary)}],
        }
        if extras:
            gltf["asset"]["extras"] = extras
        if self.skins:gltf['skins']=self.skins
        if any('extensions' in m.get('pbrMetallicRoughness',{}).get('baseColorTexture',{}) for m in self.materials):gltf['extensionsUsed']=['KHR_texture_transform']
        json_chunk = json.dumps(gltf, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        while len(json_chunk) % 4:
            json_chunk += b" "
        while len(self.binary) % 4:
            self.binary.append(0)
        total = 12 + 8 + len(json_chunk) + 8 + len(self.binary)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as target:
            target.write(struct.pack("<4sII", b"glTF", 2, total))
            target.write(struct.pack("<I4s", len(json_chunk), b"JSON"))
            target.write(json_chunk)
            target.write(struct.pack("<I4s", len(self.binary), b"BIN\x00"))
            target.write(self.binary)


def renderer_parts(env, main_file, gameobjects, transform_for_go, world, active, glb, *, character_root=None,exclude_go_ids=None,lightmaps=None):
    rows, geometry_cache = [], {}
    for obj in env.objects:
        if obj.assets_file.name != main_file or obj.type.name != "GameObject":
            continue
        go = gameobjects.get(obj.path_id)
        if exclude_go_ids and obj.path_id in exclude_go_ids:continue
        if not go or not active(obj.path_id):
            continue
        components = [ptr.read() for ptr in go.m_Components]
        renderer = next((c for c in components if type(c).__name__ in ("MeshRenderer", "SkinnedMeshRenderer")), None)
        if not renderer or not renderer.m_Enabled or not renderer.m_Materials:
            continue
        kind = type(renderer).__name__
        # The static home-scene prefab also contains animated patrons. Their
        # skinned meshes need the game's live animation rig; exporting them as
        # ordinary room geometry bakes incorrect global bone coordinates into
        # the room. Player characters are exported separately with bind poses.
        if character_root is None and kind == "SkinnedMeshRenderer":
            continue
        try:
            mesh = renderer.m_Mesh.read() if kind == "SkinnedMeshRenderer" else next((c.m_Mesh.read() for c in components if type(c).__name__ == "MeshFilter"), None)
        except Exception:
            continue
        if not mesh:
            continue
        if character_root is not None and ("shadow" in go.m_Name.lower() or "shadow" in mesh.m_Name.lower()):
            continue
        positions, normals, uvs, triangles, handler = mesh_arrays(mesh)
        lightmap=(lightmaps or {}).get(obj.path_id);light_uv=None
        if lightmap:
            raw=np.asarray(handler.m_UV1,dtype=np.float32)
            if raw.size!=len(positions)*2:raise ValueError(f'Missing native lightmap UVs in {mesh.m_Name}')
            light_uv=native_lightmap_uvs(raw,lightmap['scaleOffset'])
        tr = transform_for_go.get(obj.path_id)
        object_world = world(tr.object_reader.path_id) if tr else np.eye(4)
        skin=None
        if kind == "SkinnedMeshRenderer":
            bone_ptrs = renderer.m_Bones or []
            bindposes = mesh.m_BindPose or []
            raw_indices = np.asarray(handler.m_BoneIndices, dtype=np.int32).reshape(-1)
            raw_weights = np.asarray(handler.m_BoneWeights, dtype=np.float32).reshape(-1)
            index_width = raw_indices.size // len(positions) if len(positions) and raw_indices.size % len(positions) == 0 else 0
            weight_width = raw_weights.size // len(positions) if len(positions) and raw_weights.size % len(positions) == 0 else 0
            skin_width = min(index_width, weight_width)
            skin_indices = raw_indices.reshape((len(positions), index_width))[:, :skin_width] if skin_width else np.zeros((0, 0), dtype=np.int32)
            skin_weights = raw_weights.reshape((len(positions), weight_width))[:, :skin_width] if skin_width else np.zeros((0, 0), dtype=np.float32)
            if bone_ptrs and len(bindposes) == len(bone_ptrs) and len(skin_indices) == len(positions):
                if not np.isfinite(skin_weights).all() or (skin_weights<0).any() or not np.allclose(skin_weights.sum(axis=1),1,atol=1e-6):
                    raise ValueError(f'Invalid bone weights in {mesh.m_Name}')
                if ((skin_indices<0)|(skin_indices>=len(bone_ptrs)))[skin_weights>0].any():
                    raise ValueError(f'Bone index outside renderer rig in {mesh.m_Name}')
                object_positions = np.zeros_like(positions, dtype=np.float64)
                object_normals = np.zeros_like(normals, dtype=np.float64)
                for bone_index, pointer in enumerate(bone_ptrs):
                    mask = skin_indices == bone_index
                    if not mask.any():
                        continue
                    weights = np.where(mask, skin_weights, 0).sum(axis=1)
                    if not weights.any():continue
                    try:
                        bone_transform = pointer.read()
                        bone_world = world(bone_transform.object_reader.path_id)
                        skin_matrix = np.linalg.inv(character_root) @ bone_world @ matrix4(bindposes[bone_index]) if character_root is not None else bone_world @ matrix4(bindposes[bone_index])
                        weights = np.where(mask, skin_weights, 0).sum(axis=1)
                        if not weights.any():
                            continue
                        object_positions += ((positions @ skin_matrix[:3, :3].T) + skin_matrix[:3, 3]) * weights[:, None]
                        normal_matrix = np.linalg.inv(skin_matrix[:3, :3]).T
                        object_normals += (normals @ normal_matrix.T) * weights[:, None]
                    except Exception as error:
                        raise ValueError(f'Cannot resolve skin bone {bone_index} in {mesh.m_Name}') from error
                positions = object_positions.astype(np.float32)
                lengths = np.linalg.norm(object_normals, axis=1)
                normals = (object_normals / np.maximum(lengths[:, None], 1e-8)).astype(np.float32)
                skin=compact_skin([ptr.m_PathID for ptr in bone_ptrs],skin_indices,skin_weights)
        elif character_root is not None:
            relative = np.linalg.inv(character_root) @ object_world
            positions = (relative[:3, :3] @ positions.T + relative[:3, 3:4]).T.astype(np.float32)
            normals = (np.linalg.inv(relative[:3, :3]).T @ normals.T).T.astype(np.float32)
            if tr:skin=dict(bones=[tr.object_reader.path_id],indices=np.zeros((len(positions),4),dtype=np.int32),weights=np.tile([1.,0.,0.,0.],(len(positions),1)))
        materials = [glb.material(ptr.read()) for ptr in renderer.m_Materials]
        submeshes = []
        for index, faces in enumerate(triangles):
            if len(faces) < 3:
                continue
            # Reflect Unity's forward axis into Three.js coordinates.
            faces = faces.reshape((-1, 3))[:, [0, 2, 1]].reshape(-1)
            material_id = materials[min(index, len(materials) - 1)] if materials else None
            submeshes.append((faces, material_id))
        if not submeshes:
            continue
        if character_root is None and kind != "SkinnedMeshRenderer":
            positions = positions.copy(); positions[:, 2] *= -1
            normals = normals.copy(); normals[:, 2] *= -1
            # Keep room geometry local and carry each Unity transform on its
            # node. This also lets repeated meshes share geometry safely.
            matrix = REFLECTION @ object_world @ REFLECTION
        else:
            # Character rows remain in Unity coordinates until export_character
            # centers/scales the complete actor and reflects it exactly once.
            # Reflecting here as well reverses handedness twice while triangle
            # winding changes once, causing inverted lighting/back faces.
            positions = positions.copy()
            normals = normals.copy()
            matrix = None
        if len(uvs) != len(positions):
            uvs = np.zeros((len(positions), 2), dtype=np.float32)
        # Each material owns its UV transform. Baking all material scales into
        # the shared mesh UVs compounds them and moves unrelated atlas tiles.
        if character_root is None:
            uvs=uvs.copy();uvs[:,1]=1.0-uvs[:,1]
        key = (object_key(mesh), tuple(materials),tuple(lightmap['scaleOffset']) if lightmap else None)
        if character_root is None and kind != "SkinnedMeshRenderer" and key in geometry_cache:
            mesh_id = geometry_cache[key]
            node=glb.node(go.m_Name, mesh_id, matrix)
            if lightmap:glb.nodes[node]['extras']={'nativeLightmap':lightmap}
        else:
            if character_root is not None:
                rows.append((positions, normals, uvs, submeshes, go.m_Name,skin,dict(lightmap=lightmap,uv1=light_uv)) if lightmap else (positions, normals, uvs, submeshes, go.m_Name,skin))
            else:
                mesh_id = glb.mesh(go.m_Name or mesh.m_Name, positions, normals, uvs, submeshes,uv1=light_uv)
                if kind != "SkinnedMeshRenderer":
                    geometry_cache[key] = mesh_id
                node=glb.node(go.m_Name, mesh_id, matrix)
                if lightmap:glb.nodes[node]['extras']={'nativeLightmap':lightmap}
    return rows


def native_scene_lightmaps(source_objects,glb):
    atlas_textures={};parameters={}
    for obj in source_objects:
        if obj.type.name!='MonoBehaviour':continue
        component=obj.read()
        if not component.m_Script.m_PathID:continue
        name=component.m_Script.read().m_ClassName
        if name not in ('LightmapParameters','EnvironmentLightmapIndices'):continue
        data=obj.read_typetree()
        if name=='LightmapParameters':parameters[data['m_GameObject']['m_PathID']]=data
        else:
            for index,pointer in zip(data['LightmapIndices'],data['Lightmaps']):
                if pointer['m_FileID']!=0:raise ValueError('External native lightmap reference is not resolved')
                texture=next(item.read() for item in source_objects if item.path_id==pointer['m_PathID']);texture_index=glb.texture(texture)
                sampler=len(glb.samplers);glb.samplers.append(dict(magFilter=9729,minFilter=9987,wrapS=33071,wrapT=33071));glb.textures[texture_index]['sampler']=sampler
                atlas_textures[index]=texture_index
    lightmaps={go:dict(index=atlas_textures[data['LightMapIndex']],decodeMultiplier=5.,scaleOffset=[data['LightMapOffset'][key] for key in 'xyzw'],uvTransformBaked=True,source='LightmapParameters') for go,data in parameters.items() if data['LightMapIndex'] in atlas_textures}
    return lightmaps


def export_scene(cache: Path, output: Path):
    env, source_path, main_file = load_bundle(cache, "env_home_screen_cantina_01_pre")
    source_objects = [obj for obj in env.objects if obj.assets_file.name == main_file]
    gameobjects, transforms, transform_for_go, world, active = transform_maps(source_objects)
    glb = Glb()
    lightmaps=native_scene_lightmaps(source_objects,glb)
    actor_roots=set()
    for obj in source_objects:
        if obj.type.name!='Animator':continue
        animator=obj.read()
        if animator.m_Enabled and animator.m_Avatar.m_PathID and animator.m_Controller.m_PathID and active(animator.m_GameObject.m_PathID):
            actor_roots.add(transform_for_go[animator.m_GameObject.m_PathID].object_reader.path_id)
    excluded=set()
    for go_id,tr in transform_for_go.items():
        at=tr.object_reader.path_id
        while at in transforms:
            if at in actor_roots:excluded.add(go_id);break
            at=transforms[at].m_Father.m_PathID
    renderer_parts(env, main_file, gameobjects, transform_for_go, world, active, glb,exclude_go_ids=excluded,lightmaps=lightmaps)
    lights=[]
    for obj in source_objects:
        if obj.type.name!='Light':continue
        data=obj.read_typetree();go=gameobjects.get(data['m_GameObject']['m_PathID'])
        if not go or not active(go.object_reader.path_id) or not data['m_Enabled']:continue
        tr=transform_for_go[go.object_reader.path_id];matrix=world(tr.object_reader.path_id)
        lights.append(dict(name=go.m_Name,type=data['m_Type'],color=[data['m_Color'][key] for key in 'rgb'],intensity=data['m_Intensity'],range=data['m_Range'],renderMode=data['m_RenderMode'],shadows=data['m_Shadows']['m_Type'],position=(REFLECTION@matrix@REFLECTION)[:3,3].tolist(),direction=(REFLECTION[:3,:3]@matrix[:3,:3]@np.array([0,0,1])).tolist()))
    glb.write(output, {"sourceBundle": "env_home_screen_cantina_01_pre", "unityCacheFile": source_path.name,"nativeLights":lights})
    print(f"Cantina: {len(glb.nodes)} renderers, {len(glb.meshes)} meshes, {output.stat().st_size:,} bytes")


def export_character(cache: Path, slug: str, output: Path):
    bundle = f"char_{slug}_pre"
    env, source_path, main_file = load_bundle(cache, bundle, include_animation=False)
    source_objects = [obj for obj in env.objects if obj.assets_file.name == main_file]
    gameobjects, transforms, transform_for_go, world, active = transform_maps(source_objects, activate_roots=True)
    root_transforms = [tr for tr in transforms.values() if not tr.m_Father.m_PathID]
    main_root = None
    for obj in source_objects:
        if obj.type.name != "GameObject":
            continue
        go = gameobjects.get(obj.path_id)
        if not go:
            continue
        for ptr in go.m_Components:
            component = ptr.read()
            if type(component).__name__ == "SkinnedMeshRenderer" and component.m_RootBone.m_PathID:
                bone = component.m_RootBone.read()
                tr = transforms.get(bone.object_reader.path_id)
                while tr and tr.m_Father.m_PathID in transforms:
                    tr = transforms[tr.m_Father.m_PathID]
                main_root = world(tr.object_reader.path_id) if tr else np.eye(4)
                break
        if main_root is not None:
            break
    if main_root is None:
        main_root = world(root_transforms[0].object_reader.path_id) if root_transforms else np.eye(4)
    glb = Glb()
    parts = renderer_parts(env, main_file, gameobjects, transform_for_go, world, active, glb, character_root=main_root)
    if not parts:
        raise RuntimeError(f"No visible character meshes found in {bundle}")
    meshes,vertices=write_character_rig(glb,parts,transforms,gameobjects,world,main_root,output,{"sourceBundle":bundle,"unityCacheFile":source_path.name})
    print(f"Avatar {slug}: {meshes} meshes, {vertices:,} vertices, {output.stat().st_size:,} bytes")


def write_character_rig(glb,parts,transforms,gameobjects,world,main_root,output,extras,*,normalize=True):
    all_positions = np.concatenate([part[0] for part in parts], axis=0).astype(np.float64)
    minimum, maximum = all_positions.min(axis=0), all_positions.max(axis=0)
    height = max(0.1, float(maximum[1] - minimum[1]))
    scale = 1.75 / height if normalize else 1.
    center = np.asarray([(minimum[0] + maximum[0]) * 0.5, minimum[1], (minimum[2] + maximum[2]) * 0.5])
    if not normalize:center=np.zeros(3)
    normalization=np.diag([scale,scale,-scale,1.])
    normalization[:3,3]=[-center[0]*scale,-center[1]*scale,center[2]*scale]
    normalized_world={id:normalization @ np.linalg.inv(main_root) @ world(id) for id in transforms}
    needed=set()
    for part in parts:
        for bone in (part[5] or {}).get('bones',[]):
            while bone in transforms and bone not in needed:
                needed.add(bone);bone=transforms[bone].m_Father.m_PathID
    bone_nodes={}
    for id in sorted(needed):
        tr=transforms[id];parent=tr.m_Father.m_PathID
        matrix=np.linalg.inv(normalized_world[parent])@normalized_world[id] if parent in needed else normalized_world[id]
        name=gameobjects.get(tr.m_GameObject.m_PathID).m_Name
        bone_nodes[id]=len(glb.nodes)
        glb.nodes.append(dict(name=name,matrix=matrix.reshape(16,order='F').astype(float).tolist(),extras={'nativeBoneName':name}))
    for id,index in bone_nodes.items():
        parent=transforms[id].m_Father.m_PathID
        if parent in bone_nodes:glb.nodes[bone_nodes[parent]].setdefault('children',[]).append(index)
    for part in parts:
        positions,normals,uvs,submeshes,name,skin=part[:6]
        mapping=part[6] if len(part)>6 else None
        positions = ((positions.astype(np.float64) - center) * scale).astype(np.float32)
        positions[:, 2] *= -1
        normals = normals.copy(); normals[:, 2] *= -1
        # Unity UVs use a lower-left origin; glTF's image convention is
        # upper-left. Preserve the atlas layout instead of wrapping head/body
        # textures onto the wrong parts of the model.
        uvs = uvs.copy(); uvs[:, 1] = 1.0 - uvs[:, 1]
        glb.mesh(name, positions, normals, uvs, submeshes,skin,uv1=mapping['uv1'] if mapping else None)
        node=glb.node(name, len(glb.meshes) - 1)
        if mapping:glb.nodes[node]['extras']={'nativeLightmap':mapping['lightmap']}
        if skin:
            inverse_binds=np.array([np.linalg.inv(normalized_world[id]).reshape(16,order='F') for id in skin['bones']],dtype=np.float32)
            glb.nodes[node]['skin']=len(glb.skins)
            glb.skins.append(dict(joints=[bone_nodes[id] for id in skin['bones']],inverseBindMatrices=glb.accessor(inverse_binds,'MAT4',target=None)))
    glb.write(output, {**extras,"normalizedHeight":1.75 if normalize else height,"nativeRig":True})
    return len(parts),len(all_positions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "assets/cantina")
    parser.add_argument("--models", nargs="*", default=DEFAULT_MODELS, help="Unity character bundle slugs")
    args = parser.parse_args()
    export_scene(args.cache, args.output / "cantina.glb")
    exported = []
    for slug in dict.fromkeys(args.models):
        try:
            export_character(args.cache, slug, args.output / "avatars" / f"{slug}.glb")
            exported.append(slug)
        except FileNotFoundError as error:
            print(f"Skip {slug}: {error}")
    manifest = {"models": exported, "source": "Unity downloaded cache", "scene": "cantina.glb"}
    (args.output / "avatars.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
