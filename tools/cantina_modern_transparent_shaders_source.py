"""Read-only original 757/777 program recovery; writes only the NEW package."""
import os, sys, json, hashlib, struct, re
from pathlib import Path
sys.dont_write_bytecode = True
for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
import UnityPy
import numpy as np
from UnityPy.helpers.CompressionHelper import decompress_lz4
from disassemble_cantina_shaders import disassemble

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets/cantina-modern-transparent-shaders'
sha = lambda value: hashlib.sha256(value).hexdigest()

def write(path, data):
    if not path.resolve().is_relative_to(OUT.resolve()):
        raise ValueError('Outside owned output package')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

def run():
    specbytes = (ROOT / 'assets/cantina-modern/scene-spec.json').read_bytes()
    support = json.loads((ROOT / 'assets/cantina-modern-runtime/support.json').read_bytes())
    if sha(specbytes) != support['sceneSpecSha256']:
        raise ValueError('Pinned original Modern scene revision differs')
    spec = json.loads(specbytes)
    game = Path(r'C:\Program Files\EA Games\SWGoH\SWGoH_Data\resources.assets')
    with game.open('rb') as handle:
        sourcefile = hashlib.file_digest(handle, 'sha256').hexdigest()
    env = UnityPy.load(str(game)); shaders = {}
    for obj in env.objects:
        if obj.assets_file.name != 'resources.assets' or obj.path_id not in (757, 777):
            continue
        pid = obj.path_id; s = obj.read(); tree = obj.read_typetree(); programs = []; parameters = []
        original = (ROOT / f'assets/cantina-modern/shaders/resources.assets_{pid}.unity-shader.bin').read_bytes()
        if sha(original) != sha(obj.get_raw_data()):
            raise ValueError('Installed/pinned shader revision differs')
        for pi, platform in enumerate(s.platforms):
            for segment, (offset, length, size) in enumerate(zip(s.offsets[pi], s.compressedLengths[pi], s.decompressedLengths[pi])):
                raw = decompress_lz4(bytes(s.compressedBlob[offset:offset + length]), size)
                count = struct.unpack_from('<I', raw)[0]
                entries = [struct.unpack_from('<III', raw, 4 + i * 12) for i in range(count)]
                for i, (start, n, _) in enumerate(entries):
                    if b'DXBC' not in raw[start:start + n]:
                        blob = raw[start:start + n]; filename = f'source/{pid}-{platform}-{segment}-{i}.params.bin'
                        write(OUT / filename, blob)
                        parameters.append(dict(entry=i, file=filename, sha256=sha(blob)))
                for match in re.finditer(b'DXBC', raw):
                    at = match.start(); n = struct.unpack_from('<I', raw, at + 24)[0]
                    if n < 32 or at + n > len(raw):
                        raise ValueError('Invalid original DXBC')
                    entry = next(i for i, (off, length, _) in enumerate(entries) if off <= at < off + length)
                    code = raw[at:at + n]; assembly = '\n'.join(line.rstrip() for line in disassemble(code).splitlines()) + '\n'
                    name = f'{pid}-{platform}-{segment}-{entry}'
                    write(OUT / 'source' / f'{name}.dxbc', code); write(OUT / 'source' / f'{name}.asm', assembly.encode())
                    programs.append(dict(entry=entry, platform=platform, segment=segment, sourceOffset=at,
                        stage='vertex' if '\nvs_' in assembly else 'fragment', dxbcFile=f'source/{name}.dxbc', dxbcSha256=sha(code),
                        assemblyFile=f'source/{name}.asm', assemblySha256=sha(assembly.encode())))
        shaders[str(pid)] = dict(id=f'resources.assets:{pid}', name=s.m_ParsedForm.m_Name,
            serializedSha256=sha(obj.get_raw_data()), parsedForm=tree['m_ParsedForm'], programs=programs, parameters=parameters)
    if set(shaders) != {'757', '777'}:
        raise ValueError('Both exact installed shaders are required')
    wanted = {'resources.assets:757', 'resources.assets:777'}
    materials = [m for m in spec['materials'] if m['shader'] in wanted]; mid = {m['id'] for m in materials}; bindings = []
    for renderer in spec['renderers']:
        for slot, material in enumerate(renderer['materials']):
            if material in mid:
                bindings.append(dict(rendererId=renderer['id'], nodeId=renderer['nodeId'], materialSlot=slot,
                    materialId=material, meshId=renderer['mesh'], rendererType=renderer['type'], staticBatched=renderer['staticBatched'],
                    geometryWorldMatrix=renderer.get('geometryWorldMatrix'), groups=renderer['groups']))
    textureids = {t['texture'] for m in materials for t in m['textures'] if t['texture']}
    textures = [t for t in spec['textures'] if t['id'] in textureids]; meshids = {b['meshId'] for b in bindings}
    meshes = [m for m in spec['meshes'] if m['id'] in meshids]
    # Retain the ORIGINAL absent-channel evidence, not a guessed runtime default.
    native_meshes = {}
    for relative, file in [('level2', 'level2'), ('Resources/unity default resources', 'unity default resources')]:
        for obj in UnityPy.load(str(game.parent / relative)).objects:
            key = file + ':' + str(obj.path_id)
            if obj.type.name == 'Mesh' and key in meshids:
                native_meshes[key] = obj
    for mesh in meshes:
        obj = native_meshes[mesh['id']]
        if sha(obj.get_raw_data()) != mesh['nativeSerializedSha256']:
            raise ValueError('Installed/pinned original mesh differs')
        mesh['nativeInputChannels'] = obj.read_typetree()['m_VertexData']['m_Channels']
        raw = (ROOT / 'assets/cantina-modern' / mesh['path']).read_bytes()
        if sha(raw) != mesh['sha256']:
            raise ValueError('Pinned original geometry differs')
        mesh['transparentAttributeProofs'] = {}
        for name in ('position', 'normal', 'uv', 'color'):
            a = mesh['attributes'].get(name)
            if not a:
                continue
            data = np.frombuffer(raw, dtype=a['type'], count=a['count'] * a['itemSize'], offset=a['offset']).reshape(a['count'], a['itemSize'])
            if name == 'normal' and a['itemSize'] == 4:
                data = data[:, :3].copy()
            mesh['transparentAttributeProofs'][name] = dict(sha256=sha(data.tobytes()), itemSize=data.shape[1], count=a['count'])
        index = mesh['attributes']['index']; indices = np.frombuffer(raw, dtype=index['type'], count=index['count'] * index['itemSize'], offset=index['offset'])
        for b in (b for b in bindings if b['meshId'] == mesh['id']):
            renderer = next(r for r in spec['renderers'] if r['id'] == b['rendererId']); selected = []; groups = []; cursor = 0
            for i in range(renderer['groups']['count']):
                g = mesh['groups'][renderer['groups']['first'] + i]
                selected.extend(indices[g['start']:g['start'] + g['count']]); groups.append(dict(start=cursor, count=g['count'], materialIndex=min(i, len(renderer['materials']) - 1))); cursor += g['count']
            b['indexSha256'] = sha(np.array(selected, dtype='<u4').tobytes()); b['drawGroups'] = groups
    data = dict(schema='cantina-modern-transparent-source/v1', baseCommit=support['baseCommit'], sceneSpecSha256=sha(specbytes),
        resourcesSha256=sourcefile, shaders=shaders, materials=materials, textures=textures, bindings=bindings, meshes=meshes)
    write(OUT / 'source.json', (json.dumps(data, indent=2, allow_nan=False) + '\n').encode())
    print(json.dumps(dict(shaders={k: dict(name=v['name'], programs=len(v['programs'])) for k, v in shaders.items()}, materials=len(materials), bindings=len(bindings), textures=len(textures)), indent=2))

if __name__ == '__main__':
    run()
