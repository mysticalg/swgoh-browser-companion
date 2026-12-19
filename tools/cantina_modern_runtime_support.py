"""Read pinned native evidence; generate runtime channels and shader disassembly.
uv run --with UnityPy==1.25.4 --with numpy==2.4.2 python -B tools/cantina_modern_runtime_support.py
Only the two new runtime directories are writable. No network/game calls.
"""
import os
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
import ctypes
import hashlib
import json
from pathlib import Path
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'assets/cantina-modern'
OUT = ROOT / 'assets/cantina-modern-runtime'
WORK = ROOT / 'work/cantina-modern-runtime'
GAME = Path('C:/Program Files/EA Games/SWGoH/SWGoH_Data')
BASE_COMMIT = '1e21851b8f3f6ac8711b7c41db4c126d496114c5'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    path = path.resolve()
    if not any(path.is_relative_to(p.resolve()) for p in (OUT, WORK)):
        raise ValueError('Output outside exclusively owned runtime paths')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def dump(path, value):
    write(path, (json.dumps(value, separators=(',', ':'), allow_nan=False) + '\n').encode())


def streamed_channels(stream):
    raw = struct.pack('<' + 'I' * len(stream['data']), *stream['data'])
    at = 0
    channels = [[] for _ in range(stream['curveCount'])]
    while at < len(raw):
        time, count = struct.unpack_from('<fi', raw, at)
        at += 8
        if count < 0 or at + count * 20 > len(raw):
            raise ValueError('Invalid original streamed key count')
        for _ in range(count):
            index, *coeff = struct.unpack_from('<i4f', raw, at)
            at += 20
            # Infinity frames are end sentinels, not playable keys.
            if abs(time) < 1e20:
                channels[index].append([time, *coeff])
    return channels


def clip_channels(native):
    clip = native['m_MuscleClip']['m_Clip']['data']
    stream, dense, const = clip['m_StreamedClip'], clip['m_DenseClip'], clip['m_ConstantClip']['data']
    result = [{'kind': 'cubic', 'keys': keys} for keys in streamed_channels(stream)]
    n = dense['m_CurveCount']
    for i in range(n):
        result.append({'kind': 'dense', 'begin': dense['m_BeginTime'], 'rate': dense['m_SampleRate'],
                       'values': dense['m_SampleArray'][i::n]})
    result.extend({'kind': 'constant', 'value': value} for value in const)
    return result


def disassemble(code):
    lib = ctypes.WinDLL('d3dcompiler_47.dll')
    call = lib.D3DDisassemble
    call.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint, ctypes.c_char_p, ctypes.POINTER(ctypes.c_void_p)]
    call.restype = ctypes.c_long
    source = ctypes.create_string_buffer(code)
    out = ctypes.c_void_p()
    if call(source, len(code), 0, None, ctypes.byref(out)) != 0:
        raise ValueError('Native D3D disassembler rejected bytecode')
    table = ctypes.cast(out, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    ptr = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p)(table[3])
    size = ctypes.WINFUNCTYPE(ctypes.c_size_t, ctypes.c_void_p)(table[4])
    release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])
    try:
        return ctypes.string_at(ptr(out), size(out)).rstrip(b'\0')
    finally:
        release(out)


def build():
    import UnityPy
    import numpy as np
    from UnityPy.helpers import CompressionHelper
    spec = json.loads((BASE / 'scene-spec.json').read_text())
    records = json.loads((BASE / 'native-animation.json').read_text())
    animations = {r['id']: r for r in records}
    nodes = {n['id']: n for n in spec['nodes']}
    transform_go = {n['transformId']: n['id'] for n in spec['nodes']}
    original = json.loads((BASE / 'source-proof.json').read_text())
    for name in ('resources.assets', 'sharedassets2.assets'):
        source = next(s for s in original['sourceFiles'] if Path(s['path']).name == name)
        if digest((GAME / name).read_bytes()) != source['sha256']:
            raise ValueError('Installed source differs from immutable extraction: ' + name)
    meshes = {o.path_id: o for o in UnityPy.load(str(GAME / 'sharedassets2.assets')).objects}
    skin = []
    for r in spec['renderers']:
        if r['type'] != 'SkinnedMeshRenderer':
            continue
        m = next(m for m in spec['meshes'] if m['id'] == r['mesh'])
        native = meshes[int(r['mesh'].split(':')[1])].read_typetree()
        channels = native['m_VertexData']['m_Channels']
        rigid = channels[12]['dimension'] == 0 and channels[13]['dimension'] == 1
        if 'skinWeight' not in m['attributes'] and not rigid:
            raise ValueError('Unknown skin-weight representation')
        skin.append({'rendererId': r['id'], 'rigidSingleIndex': rigid,
                     'originalChannels12and13': channels[12:14],
                     'nativeSerializedSha256': digest(meshes[int(r['mesh'].split(':')[1])].get_raw_data())})
    actors = []
    for extra in spec['extras']:
        if extra['type'] != 'Animator' or extra['data']['m_Controller']['m_PathID'] == '0':
            continue
        ex = extra['data']
        root = ex['m_GameObject']['m_PathID']
        ctrl_id = 'sharedassets2.assets:' + ex['m_Controller']['m_PathID']
        avatar_id = 'sharedassets2.assets:' + ex['m_Avatar']['m_PathID']
        ctrl, avatar = animations[ctrl_id]['native'], animations[avatar_id]['native']
        paths = {'': root}
        pending = [('', root)]
        while pending:
            path, go = pending.pop()
            for n in nodes.values():
                if n['parentId'] == go:
                    child_path = (path + '/' if path else '') + n['name']
                    paths[child_path] = n['id']
                    pending.append((child_path, n['id']))
        hashes = {zlib.crc32(k.encode()): (k, v) for k, v in paths.items()}
        tos = {int(k): v for k, v in avatar['m_TOS']}
        for key, value in tos.items():
            if zlib.crc32(value.encode()) != key:
                raise ValueError('Avatar path hash differs from CRC32')
            # Evolve's native Scaler wrapper is outside the imported Avatar path.
            matches = [(path, go) for path, go in paths.items() if path == value or path.endswith('/' + value)]
            if len(matches) == 1:
                hashes[key] = (value, matches[0][1])
            elif len(matches) > 1:
                raise ValueError('Ambiguous Avatar path inside original actor')
        sm = ctrl['m_Controller']['m_StateMachineArray'][0]['data']
        state = sm['m_StateConstantArray'][sm['m_DefaultState']]['data']
        clip_index = state['m_BlendTreeConstantArray'][0]['data']['m_NodeArray'][0]['data']['m_ClipID']
        clip_ids = ['sharedassets2.assets:' + p['m_PathID'] for p in ctrl['m_AnimationClips']]
        clips = []
        for clip_id in clip_ids:
            native = animations[clip_id]['native']
            scalars = clip_channels(native)
            tracks, omitted, offset = [], [], 0
            for binding in native['m_ClipBindingConstant']['genericBindings']:
                width = {1: 3, 2: 4, 3: 3, 4: 3}.get(binding['attribute'], 1) if binding['typeID'] == 4 else 1
                if binding['typeID'] == 4 and binding['attribute'] in (1, 2, 3) and binding['path'] in hashes:
                    path, go = hashes[binding['path']]
                    tracks.append({'nodeId': go, 'path': path, 'pathHash': binding['path'],
                                   'attribute': binding['attribute'], 'channels': scalars[offset:offset + width],
                                   'scalarOffset': offset})
                else:
                    omitted.append({'binding': binding, 'scalarOffset': offset, 'width': width})
                offset += width
            if offset != len(scalars):
                raise ValueError(f'Channel count does not match bindings: {clip_id}: {offset} != {len(scalars)}')
            unresolved_transforms = [x for x in omitted if x['binding']['typeID'] == 4]
            clips.append({'id': clip_id, 'name': native['m_Name'], 'sourceSha256': animations[clip_id]['sha256'],
                          'start': native['m_MuscleClip']['m_StartTime'], 'stop': native['m_MuscleClip']['m_StopTime'],
                          'loop': native['m_MuscleClip']['m_LoopTime'], 'sampleRate': native['m_SampleRate'],
                          'tracks': tracks, 'omittedBindings': omitted,
                          'supported': any(t['path'] for t in tracks) and not unresolved_transforms,
                          'unresolvedTransformBindings': unresolved_transforms,
                          'rootMotionApplied': False})
        actors.append({'nodeId': root, 'name': nodes[root]['name'], 'controller': ctrl_id, 'avatar': avatar_id,
                       'avatarSourceSha256': animations[avatar_id]['sha256'], 'controllerSourceSha256': animations[ctrl_id]['sha256'],
                       'defaultState': dict(ctrl['m_TOS'])[state['m_NameID']], 'defaultClip': clip_ids[clip_index],
                       'speed': state['m_Speed'], 'clips': clips,
                       'note': 'Native generic Transform tracks only; Humanoid muscles/IK/state-machine transitions are not synthesized'})
    # Source physical anatomy uses only each main body mesh: no tools, weapon,
    # hologram, finger proxy, coat proxy or particle renderer is included.
    body_ids = {'753': '4484', '1680': '4479', '1456': '4482', '624': '4483', '880': '4478'}
    bodies = []
    for actor, rid in body_ids.items():
        r = next(r for r in spec['renderers'] if r['id'] == rid)
        m = next(m for m in spec['meshes'] if m['id'] == r['mesh'])
        raw = (BASE / m['path']).read_bytes()
        def attr(name):
            a = m['attributes'][name]
            return np.frombuffer(raw, dtype=a['type'], count=a['count'] * a['itemSize'], offset=a['offset']).reshape(-1, a['itemSize'])
        pos, indices = attr('position'), attr('skinIndex')
        weights = attr('skinWeight') if 'skinWeight' in m['attributes'] else np.ones((len(pos), 1))
        matrices = []
        for bone, inverse in zip(r['native']['m_Bones'], m['bindPoses']):
            go = transform_go[bone['m_PathID']]
            world = np.array(nodes[go]['worldMatrix']).reshape(4, 4).T
            bp = np.array([[inverse[f'e{i}{j}'] for j in range(4)] for i in range(4)])
            matrices.append(world @ bp)
        vertices = np.column_stack((pos, np.ones(len(pos))))
        skin_pos = np.zeros((len(pos), 4))
        for j in range(weights.shape[1]):
            for i, matrix in enumerate(matrices):
                mask = indices[:, j] == i
                skin_pos[mask] += (vertices[mask] @ matrix.T) * weights[mask, j:j + 1]
        lo, hi = skin_pos[:, :3].min(0), skin_pos[:, :3].max(0)
        bone_heads = [{'nodeId': transform_go[b['m_PathID']], 'name': nodes[transform_go[b['m_PathID']]]['name'],
                       'positionNative': nodes[transform_go[b['m_PathID']]]['worldMatrix'][12:15]}
                      for b in r['native']['m_Bones'] if 'head' in nodes[transform_go[b['m_PathID']]]['name'].lower()]
        bodies.append({'actorNodeId': actor, 'rendererId': rid, 'mesh': m['id'],
                       'boundsNativeAuthoredSkinned': {'min': lo.tolist(), 'max': hi.tolist()},
                       'heightNative': float(hi[1] - lo[1]), 'headBones': bone_heads,
                       'method': 'Original main-body vertices weighted by original bone-world * inverse-bind matrices; authored pose; clothing/hair intrinsic to that body remain; separate props/effects excluded'})
    resources = {o.path_id: o for o in UnityPy.load(str(GAME / 'resources.assets')).objects}
    shader_evidence = []
    for pid in (796, 808):
        shader = resources[pid].read()
        raw = CompressionHelper.decompress_lz4(bytes(shader.compressedBlob), shader.decompressedLengths[0][0])
        n = struct.unpack_from('<I', raw)[0]
        entries = [struct.unpack_from('<III', raw, 4 + i * 12) for i in range(n)]
        cursor, programs = 0, []
        while True:
            at = raw.find(b'DXBC', cursor)
            if at < 0:
                break
            size = struct.unpack_from('<I', raw, at + 24)[0]
            if size < 32 or at + size > len(raw):
                raise ValueError('Invalid native DXBC container')
            code = raw[at:at + size]
            text = b'\n'.join(line.rstrip() for line in disassemble(code).splitlines()) + b'\n'
            index = next(i for i, (offset, length, _) in enumerate(entries) if offset <= at < offset + length)
            path = f'shader-evidence/{pid}-{index}.d3dasm.txt'
            write(WORK / path, text)
            programs.append({'entryIndex': index, 'offset': at, 'bytes': size, 'dxbcSha256': digest(code),
                             'assembly': path, 'assemblySha256': digest(text)})
            cursor = at + size
        shader_evidence.append({'source': f'resources.assets:{pid}', 'nativeSerializedSha256': digest(resources[pid].get_raw_data()),
                                'decompressedBlobSha256': digest(raw), 'programs': programs})
    dump(WORK / 'shader-evidence.json', shader_evidence)
    dump(OUT / 'support.json', {'baseCommit': BASE_COMMIT, 'sceneSpecSha256': digest((BASE / 'scene-spec.json').read_bytes()),
         'animationSourceSha256': digest((BASE / 'native-animation.json').read_bytes()), 'actors': actors,
         'skin': skin, 'bodyMeasurements': bodies, 'shaderEvidence': 'work/cantina-modern-runtime/shader-evidence.json',
         'unresolved': ['Humanoid muscle/IK playback for B7N5', 'Gonk clip hashes 3978723492/4091673000 lack matching native Avatar paths; playback disabled',
                        'Animator transition execution', 'Dynamic native content and particles',
                        'Engine-populated lightmap decode multiplier and active fog override require explicit parent evidence']})
    print(json.dumps({'actors': [(a['nodeId'], a['defaultClip'], len(a['clips'][0]['tracks'])) for a in actors],
                      'skins': len(skin), 'bodies': len(bodies), 'DXBCPrograms': sum(len(s['programs']) for s in shader_evidence)}))


if __name__ == '__main__':
    build()
