"""Read-only, version-pinned engine evidence and offline x64 arithmetic checks.

uv run --with UnityPy==1.25.4 --with pefile --with capstone --with unicorn python -B tools/cantina_modern_engine_globals_export.py
No native DLL is loaded. Unicorn executes only bounded original arithmetic spans;
the graphics-context accessor is replaced by a synthetic pointer, never an OS call.
"""
import hashlib
import json
from pathlib import Path
import struct

from cantina_modern_engine_globals_probe import NativePE, ROOT, WORK, write

OUT = ROOT / 'assets/cantina-modern-engine-globals'
PIN = '3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324'
BASE = 'b9040af366bb75357cfdc731f08c863859b8fe28'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def output(path, value):
    if not path.resolve().is_relative_to(OUT.resolve()):
        raise ValueError('Outside owned catalogue path')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(value, indent=2) + '\n').encode('utf-8'))


def emulate(pe, encoding=2, texture_space=0, fog=None):
    """Original bytes, synthetic data, bounded instruction count; Gamma path only."""
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
                                  UC_X86_REG_RAX, UC_X86_REG_RSP, UC_X86_REG_RIP,
                                  UC_X86_REG_XMM0, UC_X86_REG_XMM1,
                                  UC_X86_REG_XMM6, UC_X86_REG_XMM7)
    u = Uc(UC_ARCH_X86, UC_MODE_64)
    size = (pe.pe.OPTIONAL_HEADER.SizeOfImage + 4095) & ~4095
    u.mem_map(pe.base, size)
    # Map original initialized sections; zero-fill unbacked native globals.
    for s in pe.pe.sections:
        if s.SizeOfRawData:
            u.mem_write(pe.base + s.VirtualAddress, s.get_data())
    arena, stack = 0x10000000, 0x20000000
    u.mem_map(arena, 0x10000); u.mem_map(stack, 0x10000)
    u.reg_write(UC_X86_REG_RSP, stack + 0xff08)
    stop = arena + 0xf000
    u.mem_write(stack + 0xff08, struct.pack('<Q', stop))
    u.mem_write(pe.base + 0x21f3b10, struct.pack('<Q', arena + 0x1000))
    u.mem_write(arena + 0x11fc, struct.pack('<I', 0))  # authored Gamma build
    steps = [0]
    def hook(uc, address, size, _):
        steps[0] += 1
        if fog is not None and address == pe.base + 0x6fb6f0:
            uc.reg_write(UC_X86_REG_RAX, arena + 0x3000)
            rsp = uc.reg_read(UC_X86_REG_RSP)
            uc.reg_write(UC_X86_REG_RIP, struct.unpack('<Q', uc.mem_read(rsp, 8))[0])
            uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        elif not pe.base <= address < pe.base + size_image:
            raise RuntimeError('Unexpected execution outside original image')
    size_image = size
    u.hook_add(UC_HOOK_CODE, hook)
    if fog is None:
        u.reg_write(UC_X86_REG_RCX, arena)
        u.reg_write(UC_X86_REG_RDX, encoding)
        u.reg_write(UC_X86_REG_R8, texture_space)
        u.emu_start(pe.base + 0x41b5f0, stop, count=200)
        value = list(struct.unpack('<4f', u.mem_read(arena, 16)))
    else:
        u.reg_write(UC_X86_REG_RCX, arena)
        u.mem_write(arena + 0x150, struct.pack('<?3xi4f3f', fog['enabled'], fog['mode'],
                    *fog['color'], 1, fog['start'], fog['end'], fog['density']))
        u.emu_start(pe.base + 0x317e60, pe.base + 0x318013, count=250)
        if u.reg_read(UC_X86_REG_RIP) != pe.base + 0x318013:
            raise RuntimeError('Native fog did not reach bounded stop')
        def scalar(reg):
            return struct.unpack('<f', u.reg_read(reg).to_bytes(16, 'little')[:4])[0]
        value = {'packed': list(struct.unpack('<4f', u.mem_read(arena + 0x3000 + 0xdc8 + 0x594, 16))),
                 'color': [scalar(r) for r in (UC_X86_REG_XMM6, UC_X86_REG_XMM7, UC_X86_REG_XMM0, UC_X86_REG_XMM1)]}
    return {'result': value, 'instructions': steps[0], 'method': 'original x64 bytes in Unicorn; synthetic Gamma data; no DLL/OS execution'}


def main():
    import UnityPy
    from UnityPy.helpers.TypeTreeNode import TypeTreeNode
    pe = NativePE()
    if digest(pe.raw) != PIN:
        raise ValueError('UnityPlayer version/hash changed; re-audit required')
    spec_path = ROOT / 'assets/cantina-modern/scene-spec.json'
    spec = json.loads(spec_path.read_text())
    proof = json.loads((ROOT / 'assets/cantina-modern/source-proof.json').read_text())
    source_records = []
    for record in proof['sourceFiles']:
        if Path(record['path']).name not in ('level2', 'sharedassets2.assets', 'globalgamemanagers'):
            continue
        raw = Path(record['path']).read_bytes()
        if digest(raw) != record['sha256']:
            raise ValueError('Pinned original serialized source changed')
        source_records.append(record)
    ggm = pe.path.parent / 'SWGoH_Data/globalgamemanagers'
    env = UnityPy.load(str(ggm))
    ps = next(o for o in env.objects if o.type.name == 'PlayerSettings')
    entries = ps._get_typetree_node().to_dict_list()
    ix = next(i for i, e in enumerate(entries) if e['m_Name'] == 'm_ActiveColorSpace')
    prefix = TypeTreeNode.from_list([{k: v for k, v in e.items() if k != 'm_Children'} for e in entries[:ix + 1]])
    from UnityPy.helpers import TypeTreeHelper
    ps.reset()
    selected = TypeTreeHelper.read_typetree(prefix, ps.reader, byte_size=None,
                                          check_read=False, assetsfile=ps.assets_file)
    end = ps.Position
    raw = ps.get_raw_data()
    offset = end - ps.byte_start - 4
    if selected['m_ActiveColorSpace'] != 0 or raw[offset:offset + 4] != b'\0' * 4:
        raise ValueError(f'Color prefix check: value={selected["m_ActiveColorSpace"]}, end={end}, start={ps.byte_start}, size={len(raw)}, offset={offset}')
    color_evidence = {'object': str(ps.path_id), 'type': 'PlayerSettings', 'field': 'm_ActiveColorSpace',
                      'value': 0, 'domain': 'UnityEngine.ColorSpace.Gamma', 'objectSha256': digest(raw),
                      'fieldObjectByteOffset': offset, 'fieldFileByteOffset': ps.byte_start + offset,
                      'fieldBytesHex': raw[offset:offset + 4].hex(),
                      'parser': 'UnityPy 1.25.4 version schema, prefix through selected int field only'}
    # Source-selected data only: never export unrelated PlayerSettings/BuildSettings.
    selected_objects = []
    scene = UnityPy.load(str(pe.path.parent / 'SWGoH_Data/level2'))
    for obj in scene.objects:
        if obj.assets_file.name != 'level2' or obj.type.name not in ('RenderSettings', 'LightmapSettings'):
            continue
        data = obj.read_typetree()
        def normalized(v):
            if isinstance(v, dict):
                return {k: str(x) if k == 'm_PathID' else normalized(x) for k, x in v.items()}
            if isinstance(v, list):
                return [normalized(x) for x in v]
            return v
        if normalized(data) != spec['settings'][obj.type.name]:
            raise ValueError('Immutable extraction does not match original scene settings')
        selected_objects.append({'id': 'level2:' + str(obj.path_id), 'type': obj.type.name,
                                 'byteOffset': obj.byte_start, 'byteLength': obj.byte_size,
                                 'serializedSha256': digest(obj.get_raw_data()), 'data': data})
    component = next(c for n in spec['nodes'] for c in n['components'] if c.get('script') == 'EnvironmentComponent')
    fog_scene = spec['settings']['RenderSettings']
    f = component['data']['_environmentFogSettings']
    def rgb(c):
        return [c[k] for k in 'rgb']
    profiles = {
        'scene-authored': {'enabled': bool(fog_scene['m_Fog']), 'mode': fog_scene['m_FogMode'],
            'start': fog_scene['m_LinearFogStart'], 'end': fog_scene['m_LinearFogEnd'],
            'density': fog_scene['m_FogDensity'], 'color': rgb(fog_scene['m_FogColor'])},
        'environment-authored': {'enabled': bool(f['FogEnabled']), 'mode': f['FogMode'],
            'start': f['LinearFogStart'], 'end': f['LinearFogEnd'], 'density': f['FogDensity'], 'color': rgb(f['FogColor'])}}
    spans = [(0x17620, 0x17633), (0x18160, 0x18173), (0x88db0, 0x88dc0),
             (0x836d0, 0x83790), (0x90340, 0x90510), (0x74d830, 0x74d910), (0x1347920, 0x1347cac),
             (0x1348c8e, 0x1348d05), (0x41b5f0, 0x41b6ac),
             (0x317e60, 0x3180d3), (0x3be2ea, 0x3be381), (0x48f360, 0x48f410)]
    for begin, end in spans:
        pe.evidence(begin, end)
    # Preserve the switch as DATA, not fake disassembly beyond the return.
    switch = list(struct.unpack('<9I', pe.read(0x41b6ac, 36)))
    # Exact original internal-call name/function pairs bind native offsets to Unity API.
    icalls = []
    for i in range(3973):
        ptr = struct.unpack('<Q', pe.read(0x1d2c470 + i * 8, 8))[0] - pe.base
        name = pe.read(ptr, 240).split(b'\0')[0].decode('ascii')
        if name in ('UnityEngine.LightmapSettings::get_lightmaps', 'UnityEngine.LightmapSettings::set_lightmaps',
                    'UnityEngine.QualitySettings::get_activeColorSpace', 'UnityEngine.RenderSettings::get_fog',
                    'UnityEngine.RenderSettings::set_fog', 'UnityEngine.RenderSettings::set_fogColor_Injected'):
            fn = struct.unpack('<Q', pe.read(0x1d24840 + i * 8, 8))[0] - pe.base
            icalls.append({'name': name, 'nameRva': hex(ptr), 'functionRva': hex(fn),
                           'namePointerRva': hex(0x1d2c470 + i * 8), 'functionPointerRva': hex(0x1d24840 + i * 8)})
    native_results = {'bakedDecode': [{'encoding': i, 'textureSpaceArgument': 0, **emulate(pe, i)} for i in (0, 1, 2, 3, 4)],
                      'fog': {key: {'input': value, **emulate(pe, fog=value)} for key, value in profiles.items()}}
    for mode in (1, 2, 3):
        inp = {**profiles['scene-authored'], 'mode': mode}
        native_results['fog']['test-mode-' + str(mode)] = {'input': inp, **emulate(pe, fog=inp)}
    assert native_results['bakedDecode'][2]['result'] == [5.0, 1.0, 0.0, 1.0]
    lightmap = next(t for t in spec['textures'] if t['id'] == spec['lightmaps'][0])
    metadata_path = pe.path.parent / 'SWGoH_Data/il2cpp_data/Metadata/global-metadata.dat'
    metadata = metadata_path.read_bytes()
    header = struct.unpack_from('<95I', metadata)
    if header[:3] != (0xfab11baf, 39, 380):
        raise ValueError('Unsupported original metadata version')
    sections = [header[i:i + 3] for i in range(2, 95, 3)]
    def text(index):
        begin = sections[2][0] + index
        return metadata[begin:metadata.index(0, begin)].decode('utf-8')
    type_offset = sections[19][0] + 20909 * 82
    if text(struct.unpack_from('<I', metadata, type_offset)[0]) != 'ColorSpace':
        raise ValueError('ColorSpace metadata type changed')
    enum_fields = []
    for field_id, expected in ((114544, 'Uninitialized'), (114545, 'Gamma'), (114546, 'Linear')):
        field_offset = sections[11][0] + field_id * 12
        if text(struct.unpack_from('<I', metadata, field_offset)[0]) != expected:
            raise ValueError('ColorSpace field changed')
        for off in range(sections[7][0], sections[7][0] + sections[7][1], 12):
            field, _, data_index = struct.unpack_from('<3i', metadata, off)
            if field == field_id:
                byte_offset = sections[8][0] + data_index
                encoded = metadata[byte_offset]
                # IL2CPP metadata compressed signed integer, these one-byte defaults.
                if encoded >= 128:
                    raise ValueError('Unexpected enum default integer encoding')
                value = -(encoded >> 1) - 1 if encoded & 1 else encoded >> 1
                enum_fields.append({'name': expected, 'value': value, 'fieldIndex': field_id,
                                    'defaultByteOffset': byte_offset, 'defaultByteHex': f'{encoded:02x}'})
                break
    assert [e['value'] for e in enum_fields] == [-1, 0, 1]
    game = NativePE('GameAssembly.dll')
    if digest(game.raw) != 'be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6':
        raise ValueError('GameAssembly changed')
    controller_methods = []
    for method_index in (6285, 6289, 6290):
        off = sections[5][0] + method_index * 32
        token = struct.unpack_from('<I', metadata, off + 20)[0]
        pointer_rva = 0x56c6dd0 + ((token & 0xffffff) - 1) * 8
        rva = struct.unpack('<Q', game.read(pointer_rva, 8))[0] - game.base
        end = {6285: 0xf9dbcd, 6289: 0xf9ed40, 6290: 0xf9ef80}[method_index]
        game.evidence(rva, end)
        names = []
        import capstone
        for ins in game.block(rva, end):
            if ins.mnemonic != 'lea':
                continue
            for op in ins.operands:
                if op.type == capstone.CS_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
                    target = ins.address + ins.size + op.mem.disp - game.base
                    try:
                        value = game.read(target, 160).split(b'\0')[0].decode('ascii')
                        if value.startswith('UnityEngine.'):
                            names.append({'instructionRva': hex(ins.address - game.base), 'stringRva': hex(target), 'name': value})
                    except (ValueError, UnicodeError):
                        pass
        controller_methods.append({'name': text(struct.unpack_from('<I', metadata, off)[0]), 'methodIndex': method_index,
            'token': hex(token), 'methodPointerRva': hex(pointer_rva), 'functionRva': hex(rva), 'boundInternalCalls': names})
    controller_evidence = {'gameAssemblyPath': str(game.path), 'sha256': digest(game.raw),
        'codeGenModuleRva': '0x4c45840', 'moduleName': 'Assembly-CSharp.dll', 'methodPointerArrayRva': '0x56c6dd0',
        'codeGenModuleHeaderHex': game.read(0x4c45840, 24).hex(),
        'verifiedBehavior': 'ApplyFogSettings caches the previous RenderSettings at this+0xbc..0xe0, then sends authored values at this+0x78..0xa0 to RenderSettings setters. RestoreFogSettings sends the cached values back.',
        'activationBoundary': 'Initialize inspected; actual caller/order of ApplyFogSettings versus RestoreFogSettings for current home state not proved',
        'methods': controller_methods}
    catalogue = {'schema': 1, 'baseRuntimeCommit': BASE, 'baseSceneCommit': '1e21851b8f3f6ac8711b7c41db4c126d496114c5',
        'unityVersion': proof['buildSettings']['version'], 'unityPlayer': {'path': str(pe.path), 'sha256': PIN, 'imageBase': hex(pe.base)},
        'sources': source_records, 'sceneSpecSha256': digest(spec_path.read_bytes()),
        'projectColorSpace': color_evidence, 'colorSpaceEnum': {'metadataPath': str(metadata_path),
             'metadataSha256': digest(metadata), 'typeIndex': 20909, 'typeRecordByteOffset': type_offset, 'fields': enum_fields},
        'serializedSettings': selected_objects,
        'environmentComponent': component, 'environmentControllerNative': controller_evidence, 'lightmap': lightmap,
        'bakedLightmapHDR': {'value': [5, 1, 0, 1], 'validWhen': 'pinned source, authored Gamma project, first baked lightmap format 2; no parent replacement',
             'formulaThisShader': 'decodedRGB = sampledRGB * sampledAlpha * unity_Lightmap_HDR.x',
             'cacheBuilderRva': '0x1347920', 'cacheWriteRva': '0x1347c9c', 'decodeFunctionRva': '0x41b5f0',
             'switchRva': '0x41b6ac', 'switchTargetsEncoding1Through9': [hex(x) for x in switch],
             'uploadRva': '0x3be32c', 'propertyIdStorageRva': '0x2156d50',
             'cacheBoundary': 'LightmapSettings singleton [0x21f3bc8] -> +0x20 -> vector +0x10',
             'scope': 'baked lightmap only; not unity_DynamicLightmap_HDR or reflection probes'},
        'fogProfiles': profiles, 'fogSelection': 'UNPROVEN: no automatic current-state profile; parent must choose authored profile or supply confirmed state',
        'fogPacking': {'formula': '[density*sqrt(log2(e)), density*log2(e), -1/(end-start), end/(end-start)]',
                       'nativeRva': '0x317e60', 'packedBufferOffset': '0x594', 'rangeEpsilon': 9.999999747378752e-05,
                       'coefficientsFloat32': [1.2011224031448364, 1.4426950216293335],
                       'zeroRangePolicy': 'reciprocal zero when abs(range)<=native epsilon',
                       'color': 'Gamma project passes authored RGB unchanged; Linear branch invokes original GammaToLinear helper 0x53d40'},
        'internalCalls': icalls, 'nativeNumericalChecks': native_results,
        'unknowns': ['EnvironmentComponent invocation/override precedence and live fog/keyword selection',
                     'active render target/HDR/tone mapping/output-transfer configuration; project Gamma does not alone prove swapchain format',
                     'runtime shader-global mutations after native setup; no live process or account requests performed',
                     'all unsupported shaders/particles/dynamic room content remain b904 limitations']}
    output(OUT / 'catalogue.json', catalogue)
    write(WORK / 'native-numerical-checks.json', (json.dumps(native_results, indent=2) + '\n').encode())
    print(json.dumps({'catalogue': 'assets/cantina-modern-engine-globals/catalogue.json', 'decode': catalogue['bakedLightmapHDR']['value'], 'fogProfiles': list(profiles), 'nativeChecks': 10}))


if __name__ == '__main__':
    main()
