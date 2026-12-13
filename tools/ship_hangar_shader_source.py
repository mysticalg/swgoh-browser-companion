"""Pinned native ship/hangar shader programs and variant parameter provenance."""
import sys,os,json,struct,re
sys.dont_write_bytecode=True
from ship_hangar_source import ROOT,OUT,WORK,sha,dump,load_bundle,DEFAULT_CACHE
from disassemble_cantina_shaders import disassemble
from UnityPy.helpers.CompressionHelper import decompress_lz4
def run():
 result={}
 for bundle in ['ship_tiefighter_pre','env_empire_hangar_pre']:
  env,_,file=load_bundle(DEFAULT_CACHE,bundle)
  mats=[]
  for o in env.objects:
   if o.assets_file.name!=file or o.type.name not in ['MeshRenderer','SkinnedMeshRenderer']:continue
   for ptr in o.read().m_Materials:
    if not ptr.m_PathID:continue
    m=ptr.read();s=m.m_Shader.read();name=s.m_ParsedForm.m_Name
    if name not in ['Custom/MatCap/Master Lit Ship','Custom/Unlit/Texture (Lightmap, Tile, Tint, Emissive)','Custom/Unlit/Texture (Lightmap)','Custom/Unlit/Texture (Additive)','Custom/Unlit/Haze Skybox','Unlit/Transparent Tint','Custom/Unlit/Texture (No Fog)','Legacy Shaders/Particles/Additive']:continue
    mt=ptr.read_typetree() if hasattr(ptr,'read_typetree') else ptr.get_obj().read_typetree()
    mats.append(dict(name=m.m_Name,shader=name,keywords=mt.get('m_ValidKeywords',mt.get('m_ShaderKeywords')),properties=mt['m_SavedProperties']))
    if name in result:continue
    tree=s.object_reader.read_typetree();sid=str(s.object_reader.path_id);programs=[]
    for pi,platform in enumerate(s.platforms):
     for segment,(offset,length,size) in enumerate(zip(s.offsets[pi],s.compressedLengths[pi],s.decompressedLengths[pi])):
      raw=decompress_lz4(bytes(s.compressedBlob[offset:offset+length]),size);n=struct.unpack_from('<I',raw)[0];entries=[struct.unpack_from('<III',raw,4+i*12) for i in range(n)]
      for match in re.finditer(b'DXBC',raw):
       at=match.start();size=struct.unpack_from('<I',raw,at+24)[0];index=next(i for i,(off,l,_) in enumerate(entries) if off<=at<off+l);code=raw[at:at+size];text='\n'.join(line.rstrip() for line in disassemble(code).splitlines())+'\n';filename=f'{sid}-{index}.asm';p=OUT/'shader-source'/filename;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text,encoding='utf8',newline='\n');programs.append(dict(index=index,dxbcSha256=sha(code),file=filename,stage='vertex' if '\nvs_' in text else 'fragment'))
    result[name]=dict(shaderId=sid,serializedSha256=sha(s.object_reader.get_raw_data()),parsedForm=tree['m_ParsedForm'],programs=programs)
  dump(WORK/f'{bundle}-materials.json',mats)
 dump(OUT/'shader-source/catalogue.json',result);print(json.dumps({k:len(v['programs']) for k,v in result.items()}))
if __name__=='__main__':run()
