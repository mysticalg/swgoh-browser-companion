"""Read-only native D3D11 shader recovery using Windows D3DDisassemble.

Unity's current player stores stage programs in m_PlayerSubPrograms; older
ShaderLab exporters omit them. Extract valid DXBC containers directly from
decompressed platform blobs, and retain the native named parameter bindings.
"""
import argparse,ctypes,hashlib,json,re,struct
from pathlib import Path
from UnityPy.helpers.CompressionHelper import decompress_lz4
from extract_cantina_assets import load_bundle,DEFAULT_CACHE

def disassemble(code):
    library=ctypes.WinDLL('d3dcompiler_47.dll');function=library.D3DDisassemble
    function.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_uint,ctypes.c_char_p,ctypes.POINTER(ctypes.c_void_p)];function.restype=ctypes.c_long
    blob=ctypes.c_void_p();buffer=ctypes.create_string_buffer(code)
    status=function(buffer,len(code),0,None,ctypes.byref(blob))
    if status:raise ValueError(f'D3DDisassemble failed: {status}')
    table=ctypes.cast(blob,ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    try:
        pointer=ctypes.WINFUNCTYPE(ctypes.c_void_p,ctypes.c_void_p)(table[3])(blob)
        length=ctypes.WINFUNCTYPE(ctypes.c_size_t,ctypes.c_void_p)(table[4])(blob)
        return ctypes.string_at(pointer,length).decode('utf-8').rstrip('\0')
    finally:ctypes.WINFUNCTYPE(ctypes.c_ulong,ctypes.c_void_p)(table[2])(blob)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--shader',default='Custom/Holo/Holo Unlit(No Lightmap)');parser.add_argument('--max-programs',type=int,default=12);args=parser.parse_args()
    output=Path('work/native-shaders');output.mkdir(parents=True,exist_ok=True)
    environment,_,_=load_bundle(DEFAULT_CACHE,'env_home_screen_cantina_01_pre',include_animation=False)
    for obj in environment.objects:
        if obj.type.name!='Shader':continue
        shader=obj.read();name=getattr(getattr(shader,'m_ParsedForm',None),'m_Name','')
        if name!=args.shader:continue
        slug=re.sub('[^a-z0-9]+','-',name.lower()).strip('-');tree=obj.read_typetree();programs=[];seen=set()
        for platform_index,platform in enumerate(shader.platforms):
            offsets=shader.offsets[platform_index];lengths=shader.compressedLengths[platform_index];sizes=shader.decompressedLengths[platform_index]
            if not isinstance(offsets,list):offsets=[offsets];lengths=[lengths];sizes=[sizes]
            for segment,(offset,length,size) in enumerate(zip(offsets,lengths,sizes)):
                raw=decompress_lz4(bytes(shader.compressedBlob[offset:offset+length]),size)
                for match in re.finditer(b'DXBC',raw):
                    at=match.start()
                    if at+32>len(raw):continue
                    size=struct.unpack_from('<I',raw,at+24)[0]
                    if size<32 or at+size>len(raw):continue
                    code=raw[at:at+size];digest=hashlib.sha256(code).hexdigest()
                    if digest in seen:continue
                    seen.add(digest);text=disassemble(code);file=f'{slug}-{len(programs)}.asm';(output/file).write_text(text,encoding='utf-8')
                    programs.append(dict(file=file,platform=platform,segment=segment,offset=at,bytes=size,sha256=digest,stage='vertex' if '\nvs_' in text else 'pixel' if '\nps_' in text else 'other'))
                    if len(programs)>=args.max_programs:break
        passes=[]
        for subshader in tree['m_ParsedForm']['m_SubShaders']:
            for row in subshader['m_Passes']:
                passes.append(dict(names=row['m_NameIndices'],state=row['m_State'],vertex=row['progVertex'],fragment=row['progFragment']))
        (output/(slug+'.json')).write_text(json.dumps(dict(shader=name,assetFile=obj.assets_file.name,objectId=obj.path_id,sourceBundle='env_home_screen_cantina_01_pre',programs=programs,passes=passes),indent=2),encoding='utf-8')
        print(json.dumps(dict(shader=name,programs=len(programs))),flush=True)

if __name__=='__main__':main()
