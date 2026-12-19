"""Original native Imperial hangar + all cached ship prefabs, no human normalization.

Original static reference skin is evaluated from original mesh/bind/bone data.
No animation/landing/physical-metre or native home-hangar parity is invented.
"""
import sys,os,json,io,gc,struct
from pathlib import Path
sys.dont_write_bytecode=True
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
from ship_hangar_source import ROOT,OUT,WORK,sha,dump
from extract_cantina_assets import DEFAULT_CACHE,load_bundle,transform_maps,renderer_parts,Glb,object_key,as_vec,native_scene_lightmaps,REFLECTION,mesh_arrays
import numpy as np
from PIL import Image

class NativeGlb(Glb):
 def __init__(self,room=False):super().__init__();self.samplers=[];self.room=room;self.source_colors={}
 def mesh(self,name,positions,normals,uvs,submeshes,skin=None,*,uv1=None):
  if self.room:
   uvs=uvs.copy();uvs[:,1]=1-uvs[:,1]
   if uv1 is not None:uv1=uv1.copy();uv1[:,1]=1-uv1[:,1]
  index=super().mesh(name,positions,normals,uvs,submeshes,skin,uv1=uv1)
  colors=self.source_colors.get(name)
  if colors is not None:
   if colors.size!=len(positions)*4:raise ValueError('Source vertex color width/count mismatch')
   accessor=self.accessor(colors.reshape(-1,4),'VEC4')
   for p in self.meshes[index]['primitives']:p['attributes']['COLOR_0']=accessor
  return index
 def texture(self,texture):
  key=object_key(texture)
  if key in self.texture_index:return self.texture_index[key]
  image=texture.image.convert('RGBA');stream=io.BytesIO();image.save(stream,format='PNG',optimize=True);raw=stream.getvalue();digest=sha(raw);file='textures/'+digest+'.png';target=OUT/file;target.parent.mkdir(parents=True,exist_ok=True)
  if not target.exists():target.write_bytes(raw)
  t=texture.object_reader.read_typetree();settings=t['m_TextureSettings'];meta=dict(name=texture.m_Name,file=file,pngSha256=digest,width=image.width,height=image.height,nativeSerializedSha256=sha(texture.object_reader.get_raw_data()),nativeTextureFormat=t['m_TextureFormat'],nativeMipCount=t.get('m_MipCount'),nativeColorSpace=t.get('m_ColorSpace'),nativeLightmapFormat=t.get('m_LightmapFormat'),settings=settings,exportedLevels='Original decoded base level, full resolution. Runtime overview mips/resize are APP LOD, not original mip-chain parity.')
  self.images.append(dict(name=texture.m_Name,uri='../'+file,extras=meta));sampler=len(self.samplers);self.samplers.append(dict(magFilter=9728 if settings['m_FilterMode']==0 else 9729,minFilter=9728 if settings['m_FilterMode']==0 else 9729,wrapS={0:10497,1:33071,2:33648}.get(settings['m_WrapU'],33071),wrapT={0:10497,1:33071,2:33648}.get(settings['m_WrapV'],33071)))
  self.textures.append(dict(source=len(self.images)-1,sampler=sampler,extras=meta));self.texture_index[key]=len(self.textures)-1;return self.texture_index[key]
 def material(self,material):
  key=object_key(material)
  if key in self.material_index:return self.material_index[key]
  shader=material.m_Shader.read();tree=material.object_reader.read_typetree();native=dict(name=material.m_Name,shader=shader.m_ParsedForm.m_Name,shaderSha256=sha(shader.object_reader.get_raw_data()),serializedSha256=sha(material.object_reader.get_raw_data()),keywords=tree.get('m_ValidKeywords',[]),colors={n:as_vec(c,4).tolist() for n,c in material.m_SavedProperties.m_Colors},floats={n:float(v) for n,v in material.m_SavedProperties.m_Floats},textures={},state=shader.object_reader.read_typetree()['m_ParsedForm']['m_SubShaders'][0]['m_Passes'][0]['m_State'])
  for name,t in material.m_SavedProperties.m_TexEnvs:
   if not t.m_Texture.m_PathID:continue
   texture=t.m_Texture.read();index=self.texture(texture);native['textures'][name]=dict(index=index,scale=as_vec(t.m_Scale,2).tolist(),offset=as_vec(t.m_Offset,2).tolist(),sourceName=texture.m_Name)
  index=len(self.materials);self.materials.append(dict(name=material.m_Name,pbrMetallicRoughness=dict(baseColorFactor=[1,1,1,1],metallicFactor=0,roughnessFactor=1),extras=dict(nativeMaterial=native)));self.material_index[key]=index;return index

def validate(path):
 data=path.read_bytes();assert data[:4]==b'glTF';n=struct.unpack_from('<I',data,12)[0];doc=json.loads(data[20:20+n]);base=28+n;bounds=[];vertices=0
 for node in doc['nodes']:
  if 'mesh' not in node:continue
  m=doc['meshes'][node['mesh']]
  for p in m['primitives']:
   a=doc['accessors'][p['attributes']['POSITION']];v=doc['bufferViews'][a['bufferView']];positions=np.frombuffer(data,dtype='<f4',count=a['count']*3,offset=base+v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3);assert np.isfinite(positions).all();matrix=np.array(node.get('matrix',np.eye(4).reshape(16,order='F').tolist())).reshape(4,4,order='F');positions=(np.c_[positions,np.ones(len(positions))]@matrix.T)[:,:3];bounds.append((positions.min(0),positions.max(0)));vertices+=len(positions)
 return doc,dict(sha256=sha(data),bytes=len(data),vertices=vertices,meshes=len(doc['meshes']),bounds=dict(min=np.min([b[0] for b in bounds],0).tolist(),max=np.max([b[1] for b in bounds],0).tolist()))

def export_ship(bundle):
 key=bundle.removeprefix('ship_').removesuffix('_pre');target=OUT/'models'/f'{key}.glb';receipt=OUT/'models'/f'{key}.json'
 if target.exists() and receipt.exists():
  prior=json.loads(receipt.read_text())
  if prior.get('recipe')==2:return prior
 env,path,file=load_bundle(DEFAULT_CACHE,bundle);objects=[o for o in env.objects if o.assets_file.name==file];gos,trs,bygo,world,active=transform_maps(objects,activate_roots=True);roots=[t for t in trs.values() if not t.m_Father.m_PathID];root=next((t for t in roots if gos[t.m_GameObject.m_PathID].m_Name=='unit.'+bundle),None)
 if root is None:
  containers=[(name,obj) for name,obj in env.container.items() if name.endswith('/unit.'+bundle+'.prefab')]
  if len(containers)!=1:raise ValueError('Exact original prefab container absent/ambiguous')
  root=next((t for t in roots if t.m_GameObject.m_PathID==containers[0][1].path_id),None)
  if root is None:raise ValueError('Prefab container does not resolve its original root')
 M=world(root.object_reader.path_id);glb=NativeGlb();source_meshes=[]
 for o in objects:
  if o.type.name not in ['MeshRenderer','SkinnedMeshRenderer']:continue
  r=o.read();go=r.m_GameObject.read()
  if not r.m_Enabled or not active(go.object_reader.path_id):continue
  components=[p.read() for p in go.m_Components]
  mf=next((c for c in components if type(c).__name__=='MeshFilter'),None)
  ptr=r.m_Mesh if o.type.name=='SkinnedMeshRenderer' else mf.m_Mesh if mf else None
  if ptr is None or not ptr.m_PathID:continue
  mesh=ptr.read();p,n,u,tr,h=mesh_arrays(mesh);colors=np.asarray(h.m_Colors if h.m_Colors is not None else [],dtype=np.float32)
  if colors.size:glb.source_colors[go.m_Name]=colors
  source_meshes.append(dict(rendererId=str(o.path_id),gameObjectId=str(go.object_reader.path_id),name=go.m_Name,meshId=str(ptr.m_PathID),meshSha256=sha(mesh.object_reader.get_raw_data()),vertices=len(p),colorChannels=int(colors.size),boneIds=[str(b.m_PathID) for b in getattr(r,'m_Bones',[])],bindPoseSha256=sha(json.dumps(mesh.object_reader.read_typetree().get('m_BindPose',[]),sort_keys=True).encode())))
 parts=renderer_parts(env,file,gos,bygo,world,active,glb,character_root=M)
 if not parts:raise ValueError('No original visible body geometry')
 for positions,normals,uvs,submeshes,name,*rest in parts:
  p=positions.copy();p[:,2]*=-1;norm=normals.copy();norm[:,2]*=-1
  # Native shader receives original Unity UV numbers; texture decoder flips once.
  mesh=glb.mesh(name,p,norm,uvs,submeshes);glb.node(name,mesh)
 presentation=[];controllers=[]
 for o in objects:
  if o.type.name=='MonoBehaviour':
   c=o.read();name=c.m_Script.read().m_ClassName if c.m_Script.m_PathID else ''
   if name in ['ShipUnitPresentation','UnitComponent','ShipComponent']:presentation.append(dict(type=name,data=o.read_typetree()))
  if o.type.name=='Animator':
   a=o.read();ctrl=a.m_Controller.read_typetree() if a.m_Controller.m_PathID else None;av=a.m_Avatar.read_typetree() if a.m_Avatar.m_PathID else None;controllers.append(dict(animatorId=str(o.path_id),controllerId=str(a.m_Controller.m_PathID),avatarId=str(a.m_Avatar.m_PathID),controller=ctrl,avatarSha256=sha(json.dumps(av,sort_keys=True).encode()) if av else None,animationEnabled=False,reason='Authored prefab reference skin only; no combat/default-controller execution or landing-gear motion claimed'))
 target.parent.mkdir(parents=True,exist_ok=True);glb.write(target,dict(sourceBundle=bundle,sourceBundleSha256=sha(path.read_bytes()),nativePrefab='unit.'+bundle,normalization=None,sourceToDisplay='One Fz reflection; no height normalization/centering/source curve edit',pose='Original prefab reference transforms; static original weighted skin evaluation',nativeRootWorld=M.reshape(16,order='F').tolist()))
 doc,metrics=validate(target);record=dict(key=key,prefab='unit.'+bundle,bundle=bundle,bundleSha256=sha(path.read_bytes()),assetFile=file,file=f'models/{key}.glb',**metrics,materialShaders=sorted(set(m['extras']['nativeMaterial']['shader'] for m in doc['materials'])),sourceMaterialCount=len(doc['materials']),sourceTextureCount=len(doc.get('textures',[])),presentation=presentation,controllers=controllers,pose='original-prefab-reference-static',originalSourceUnitScale=1,ownership='Not ownership evidence; join only verified UnitDef.unitPrefab from injected root data')
 record.update(recipe=2,sourceMeshes=source_meshes,vertexColorPolicy='Original COLOR_0 when serialized; absent channel remains absent, optional additive draw not admitted without it')
 dump(receipt,record);print(json.dumps(dict(ship=key,vertices=metrics['vertices'],bounds=metrics['bounds'])),flush=True);return record

def export_room():
 bundle='env_empire_hangar_pre';env,path,file=load_bundle(DEFAULT_CACHE,bundle)
 builtin=Path('C:/Program Files/EA Games/SWGoH/SWGoH_Data/Resources/unity default resources');env.load_file(str(builtin))
 objects=[o for o in env.objects if o.assets_file.name==file];gos,trs,bygo,world,active=transform_maps(objects);glb=NativeGlb(room=True);lightmaps=native_scene_lightmaps(objects,glb);excluded=set();unavailable=[]
 supported={'Custom/Unlit/Texture (Lightmap)','Custom/Unlit/Texture (Lightmap, Tile, Tint, Emissive)','Custom/Unlit/Haze Skybox','Unlit/Transparent Tint','Custom/Unlit/Texture (No Fog)','Legacy Shaders/Particles/Additive'}
 for o in objects:
  if o.type.name!='MeshRenderer':continue
  r=o.read();goid=r.m_GameObject.m_PathID;names=[p.read().m_Shader.read().m_ParsedForm.m_Name for p in r.m_Materials if p.m_PathID]
  if not names or any(n not in supported for n in names):excluded.add(goid);unavailable.append(dict(rendererId=str(o.path_id),name=r.m_GameObject.read().m_Name,shaders=names,reason='Unsupported decorative/FX shader; omitted, not a silent fallback'));continue
  components=[p.read() for p in gos[goid].m_Components];mf=next((c for c in components if type(c).__name__=='MeshFilter'),None)
  if any('Lightmap' in n for n in names) and mf and goid in lightmaps:
   p,_,_,_,handler=mesh_arrays(mf.m_Mesh.read())
   if np.asarray(handler.m_UV1).size!=len(p)*2:excluded.add(goid);unavailable.append(dict(rendererId=str(o.path_id),name=gos[goid].m_Name,reason='Source LightmapParameters without matching UV1; not repaired with a made-up channel'))
 lightmaps={go:value for go,value in lightmaps.items() if go not in excluded and any('Lightmap' in p.read().m_Shader.read().m_ParsedForm.m_Name for c in [ptr.read() for ptr in gos[go].m_Components] if type(c).__name__=='MeshRenderer' for p in c.m_Materials if p.m_PathID)}
 renderer_parts(env,file,gos,bygo,world,active,glb,lightmaps=lightmaps,exclude_go_ids=excluded);target=OUT/'room/imperial-hangar.glb';target.parent.mkdir(parents=True,exist_ok=True);lights=[];environment=[]
 for o in objects:
  if o.type.name=='Light':lights.append(dict(id=str(o.path_id),native=o.read_typetree(),matrix=world(bygo[o.read().m_GameObject.m_PathID].object_reader.path_id).reshape(16,order='F').tolist()))
  if o.type.name=='MonoBehaviour':
   c=o.read()
   if c.m_Script.m_PathID and c.m_Script.read().m_ClassName=='EnvironmentComponent':environment.append(o.read_typetree())
 glb.write(target,dict(sourceBundle=bundle,bundleSha256=sha(path.read_bytes()),style='Original Imperial combat hangar. Fleet exhibition/layout/camera APP-authored; not a native Death Star home hangar',normalization=None))
 doc,metrics=validate(target);record=dict(bundle=bundle,bundleSha256=sha(path.read_bytes()),builtinResourceSha256=sha(builtin.read_bytes()),floor=dict(gameObjectId='1218079085136896265',meshId='10210',meshName='Quad',source='Original prefab MeshFilter -> installed unity default resources; original source transform unchanged',colorInput='APP display COLOR white where native engine absent-channel default is unproved; not native backbuffer parity'),file='room/imperial-hangar.glb',**metrics,lights=lights,environment=environment,lightmaps=lightmaps,unavailableRenderers=unavailable,materialShaders=sorted(set(m['extras']['nativeMaterial']['shader'] for m in doc['materials'])))
 dump(OUT/'room/source.json',record);print('ROOM',len(doc['nodes']),metrics['bytes'],flush=True);return record
def main():
 OUT.mkdir(parents=True,exist_ok=True);models={};missing={};room=export_room()
 for path in sorted(DEFAULT_CACHE.glob('ship_*_pre')):
  try:r=export_ship(path.name);models[r['prefab']]=r
  except Exception as e:missing[path.name]=str(e);print('UNAVAILABLE',path.name,str(e),flush=True)
  gc.collect()
 defs=json.loads((ROOT/'assets/roster/catalogue.json').read_text());fleet={d:v for d,v in defs['units'].items() if v['type']==2}
 summaries={p:{k:v for k,v in r.items() if k not in ['presentation','controllers','sourceMeshes']} for p,r in models.items()}
 dump(OUT/'catalogue.json',dict(schema='original-ship-hangar/v1',baseCommit='f15192b719275a01b3f59ba4a8bf950639652b6a',room={k:v for k,v in room.items() if k not in ['lights','environment','lightmaps','unavailableRenderers']},models=summaries,unavailableNativeBundles=missing,shipDefinitions=fleet,definitionBinding='Injected source-proven UnitDef.unitPrefab required; thumbnail/name similarity never binds an owned model',ownership='87 supplied ownerships is not unique count; no real accounts included',presentation='Native reference shapes/relative authoring units; no canonical metre claim, no equal-size normalization. Capital classification comes from exact UnitDef category, kept in separate outer-preview berths.'))
 print('COMPLETE',len(models),'native ship prefabs;',len(fleet),'known SHIP definitions;',len(missing),'bundle failures',flush=True)
if __name__=='__main__':main()
