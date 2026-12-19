"""Pinned offline output-boundary evidence. Never loads a native DLL or runs a game.
uv run --with UnityPy==1.25.4 --with pefile --with capstone --with unicorn python -B tools/cantina_modern_home_state_output.py
"""
import json,struct
from cantina_modern_home_state_probe import NativePE,Metadata,ROOT,WORK,dump,excerpt,sha

def enum_value(m,field):
    for off in range(m.s[7][0],m.s[7][0]+m.s[7][1],12):
        f,_,d=struct.unpack_from('<3i',m.raw,off)
        if f==field:
            pos=m.s[8][0]+d;v=m.raw[pos]
            if v>=128:raise ValueError('Unsupported enum encoding')
            return {'fieldIndex':field,'metadataByteOffset':pos,'byteHex':f'{v:02x}','value':-(v>>1)-1 if v&1 else v>>1}
    raise ValueError('Missing enum')

def numeric(p):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_64
    from unicorn.x86_const import UC_X86_REG_RCX,UC_X86_REG_RAX,UC_X86_REG_RDX,UC_X86_REG_RBX,UC_X86_REG_R9,UC_X86_REG_RSP
    u=Uc(UC_ARCH_X86,UC_MODE_64);u.mem_map(p.base+0x93c000,0x1000);u.mem_write(p.base+0x93cc50,p.read(0x93cc50,0x8d))
    u.mem_map(p.base+0x21f3000,4096);ram=0x10000000;u.mem_map(ram,0x10000);u.mem_write(p.base+0x21f3b10,struct.pack('<Q',ram+0x1000));rows=[]
    for color in [0,1]:
        u.mem_write(ram+0x11fc,struct.pack('<I',color));u.reg_write(UC_X86_REG_RCX,ram);u.reg_write(UC_X86_REG_RSP,ram+0xf000)
        u.emu_start(p.base+0x93cc50,p.base+0x93ccdd,count=80)
        rows.append({'activeColorSpace':color,'nativeTargetFormatField78':struct.unpack('<I',u.mem_read(ram+0x78,4))[0]})
    return {'method':'Exact original UnityPlayer target initializer prefix in Unicorn; synthetic state, no OS/D3D calls','rva':'0x93cc50..0x93ccdd','cases':rows}

def main():
    import UnityPy
    p=NativePE('UnityPlayer.dll',False);m=Metadata();ggm=p.path.parent/'SWGoH_Data/globalgamemanagers'
    env=UnityPy.load(str(ggm));o=next(o for o in env.objects if o.type.name=='GraphicsSettings');settings=o.read_typetree()
    selected={k:v for k,v in settings.items() if k in ['m_CustomRenderPipeline','m_CurrentRenderPipelineGlobalSettings'] or k.startswith('m_TierSettings_Tier')}
    enums={}
    for fid in [116653,116657]:
        name=m.string(struct.unpack_from('<I',m.raw,m.s[11][0]+fid*12)[0]);enums[name]=enum_value(m,fid)
    if {k:v['value'] for k,v in enums.items()}!={'R8G8B8A8_SRGB':4,'R8G8B8A8_UNorm':8}:raise ValueError('GraphicsFormat changed')
    # Exact original parallel icall-name/function arrays, cross-checked against
    # the already-proved QualitySettings getter and Camera HDR field accessor.
    names,functions,count=0x1d2c470,0x1d24840,3973;icalls=[]
    wanted={'UnityEngine.GL::get_sRGBWrite','UnityEngine.GL::set_sRGBWrite','UnityEngine.Display::RequiresSrgbBlitToBackbufferImpl','UnityEngine.QualitySettings::get_activeColorSpace','UnityEngine.Camera::get_allowHDR_Injected'}
    for i in range(count):
        nr=struct.unpack('<Q',p.read(names+i*8,8))[0]-p.base
        name=p.read(nr,160).split(b'\0')[0].decode('ascii')
        if name not in wanted:continue
        fr=struct.unpack('<Q',p.read(functions+i*8,8))[0]-p.base
        icalls.append({'name':name,'index':i,'namePointerRva':hex(names+i*8),'functionPointerRva':hex(functions+i*8),'nameRva':hex(nr),'functionRva':hex(fr)})
    expected={'UnityEngine.GL::get_sRGBWrite':'0x82bb0','UnityEngine.GL::set_sRGBWrite':'0x82bd0','UnityEngine.Display::RequiresSrgbBlitToBackbufferImpl':'0x60de0','UnityEngine.QualitySettings::get_activeColorSpace':'0x88db0','UnityEngine.Camera::get_allowHDR_Injected':'0x74f80'}
    if {x['name']:x['functionRva'] for x in icalls}!=expected:raise ValueError('Icall mapping changed')
    spans=[(0x82bb0,0x82bca),(0x82bd0,0x82bf5),(0x60de0,0x60de3),(0x74f80,0x74f88),(0x88db0,0x88dc0),(0x93cc50,0x93d045),(0x93d790,0x93de90)]
    for a,b in spans:excerpt(p,a,b)
    formats=[]
    for value in [4,8]:
        rva=0x1e34060+value*16;raw=p.read(rva,16);formats.append({'graphicsFormat':value,'tableRva':hex(rva),'bytesHex':raw.hex(),'dxgiFields':list(struct.unpack('<4I',raw))})
    s=json.loads((ROOT/'assets/cantina-modern/scene-spec.json').read_bytes());shaders=[]
    for shader in s['shaders']:
        if shader['id'] in ['resources.assets:796','resources.assets:808']:
            shaders.append({'id':shader['id'],'serializedSha256':shader['sha256'],'keywords':shader['parsedForm']['m_KeywordNames'],'claim':'Recorded original DXBC arithmetic is source-domain and has no final output transfer; not a live program/target observation'})
    result={'schema':1,'source':{'path':str(p.path),'sha256':sha(p.raw)},'metadataSha256':sha(m.raw),
        'graphicsSettings':{'sourcePath':str(ggm),'sourceSha256':sha(ggm.read_bytes()),'pathId':str(o.path_id),'objectByteOffset':o.byte_start,'objectByteLength':o.byte_size,'objectSha256':sha(o.get_raw_data()),'selected':selected,'claim':'Full GraphicsSettings object passes UnityPy read-size check; authored tiers, not an active tier observation'},
        'projectColorSpaceEvidence':'Reuse f712 projectColorSpace: original PlayerSettings m_ActiveColorSpace=0/Gamma; native getter reads +0x1fc. This is not a current engine snapshot.',
        'graphicsFormatEnum':enums,'icallArrays':{'namesRva':hex(names),'functionsRva':hex(functions),'entries':count,'selected':icalls},
        'nativeNumeric':numeric(p),'d3d11FormatTable':formats,'d3d11BackbufferViewCreation':{'rva':'0x93d790','normalViewCall':'0x93db13','secondaryViewCall':'0x93db92','normalFormatSource':'format table +0','secondaryFormatSource':'format table +4','runtimeBackbufferFormatSource':'runtime global +0x3c8; not recovered active value','claim':'Both views are created. This alone does not establish which view a Home draw binds or the final present path.'},
        'srgbWriteBoundary':{'getterRva':'0x82bb0','getterVirtualOffset':'0xe0','setterRva':'0x82bd0','setterVirtualOffset':'0xd8','claim':'Native GL getter/setter delegate to active graphics device. Active device/state and actual Home draw binding are not file-backed values.'},
        'requiresSrgbBlitWindowsImpl':{'rva':'0x60de0','bytesHex':'32c0c3','result':False,'claim':'This registered Windows Display helper returns false; it does not rule out every image-effect/render-texture/custom blit.'},
        'shaderPrograms':shaders,'unsupported':['Original active GraphicsTier/device/API and target descriptor/view/sRGB-write at the Home draw','Runtime replacement camera target or HDR enable, later image effects/blits/compositor/output transfer','PlayerSettings HDR fields beyond the proven prefix: generic UnityPy schema exceeds the 920-byte object and is rejected; no HDR-display field value claimed'],
        'recommendation':'Retain the parent labelled review pipeline by default. If original pass state independently confirms Gamma source arithmetic, non-HDR UNorm target, sRGB-write=false and no later transfer, pass source-domain bytes through unchanged; never apply another linear-to-sRGB encoding to those bytes. Do not globally change unrelated materials/UI based on this conditional result.'}
    dest=ROOT/'assets/cantina-modern-home-state/output-boundary.json';dest.write_bytes((json.dumps(result,indent=2)+'\n').encode());dump(WORK/'output-native-numerical-checks.json',result['nativeNumeric']);print('output-boundary.json SHA256',sha(dest.read_bytes()))

if __name__=='__main__':main()
