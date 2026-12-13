"""Exact HMP shader-stage selection and original-program comparison. Read-only source."""
import sys,struct,json,hashlib,re
sys.dont_write_bytecode=True
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'));sys.path.insert(0,str(ROOT/'work/python'))
from extract_cantina_assets import load_bundle,DEFAULT_CACHE,as_vec
from UnityPy.helpers.CompressionHelper import decompress_lz4
from UnityPy.export.ShaderConverter import ShaderSubProgram
from UnityPy.streams import EndianBinaryReader
from disassemble_cantina_shaders import disassemble
OUT=ROOT/'assets/ship-hangar-hmp-shader';WORK=ROOT/'work/ship-hangar-hmp-shader'
sha=lambda b:hashlib.sha256(b).hexdigest()
def write(path,data):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf8',newline='\n')
def run():
 env,path,file=load_bundle(DEFAULT_CACHE,'ship_hmp_droid_gunship_pre');objects=[o for o in env.objects if o.assets_file.name==file];materials=[];shader=None
 for o in objects:
  if o.type.name!='Material':continue
  m=o.read()
  if m.m_Shader.read().m_ParsedForm.m_Name!='Custom/MatCap/Master Lit':continue
  shader=m.m_Shader.read();materials.append(dict(id=str(o.path_id),name=m.m_Name,sha256=sha(o.get_raw_data()),keywords=o.read_typetree()['m_ValidKeywords'],native=o.read_typetree()))
 if len(materials)!=2:raise ValueError('Expected exact two original HMP materials')
 keywords=set(materials[0]['keywords']);assert all(set(m['keywords'])==keywords for m in materials)
 selected=[];counts={};seenCodes={};shaderTree=shader.object_reader.read_typetree()
 ship=json.loads((ROOT/'assets/ship-hangar/shader-source/catalogue.json').read_text())['Custom/MatCap/Master Lit Ship'];old={p['dxbcSha256']:p for p in ship['programs']}
 for pi in range(len(shader.platforms)):
  for seg,(off,length,size) in enumerate(zip(shader.offsets[pi],shader.compressedLengths[pi],shader.decompressedLengths[pi])):
   data=decompress_lz4(bytes(shader.compressedBlob[off:off+length]),size);count=struct.unpack_from('<I',data)[0]
   for n in range(count):
    start,size,_=struct.unpack_from('<III',data,4+12*n);raw=data[start:start+size]
    if len(raw)<8:continue
    stage=struct.unpack_from('<I',raw,4)[0]
    if stage not in [15,17]:continue
    reader=EndianBinaryReader(raw,endian='<');sub=ShaderSubProgram(reader);counts[stage]=counts.get(stage,0)+1
    if not set(sub.m_Keywords)<=keywords|{'_GREENCHANNEL2_NOTINT','_GREENCHANNEL2_TINT'}:continue
    at=sub.m_ProgramCode.find(b'DXBC')
    if at<0:raise ValueError('Original D3D stage absent')
    dxbc=sub.m_ProgramCode[at:];dxbc=dxbc[:struct.unpack_from('<I',dxbc,24)[0]];digest=sha(dxbc);name=seenCodes.get(digest)
    if name is None:
     text='\n'.join(s.rstrip() for s in disassemble(dxbc).splitlines())+'\n';name=f'{n}-{stage}.asm';OUT.mkdir(parents=True,exist_ok=True);(OUT/name).write_text(text,encoding='utf8',newline='\n');(OUT/(name+'.dxbc')).write_bytes(dxbc);seenCodes[digest]=name
    selected.append(dict(index=n,stage='vertex' if stage==15 else 'fragment',keywords=sub.m_Keywords,entrySha256=sha(raw),dxbcSha256=digest,file=name,binaryFile=name+'.dxbc',identicalOldShipProgram=old.get(digest),bindingTailHex=raw[reader.Position:].hex()))
 glbPath=ROOT/'assets/ship-hangar/models/hmp_droid_gunship.glb';glb=glbPath.read_bytes();n=struct.unpack_from('<I',glb,12)[0];doc=json.loads(glb[20:20+n]);receipt=json.loads((ROOT/'assets/ship-hangar/models/hmp_droid_gunship.json').read_text());assert sha(glb)==receipt['sha256']
 result=dict(schema='ship-hangar-hmp-shader/v1',baseCommit='adcaf3c673f56ac047020f88fc5e54858db5c182',bundle='ship_hmp_droid_gunship_pre',bundleSha256=sha(path.read_bytes()),model=receipt,glbMetadata=doc,shader=dict(id=str(shader.object_reader.path_id),name=shader.m_ParsedForm.m_Name,sha256=sha(shader.object_reader.get_raw_data()),parsedForm=shaderTree['m_ParsedForm']),materials=materials,selectedPrograms=selected,stageCounts=counts,keywordSelection='Exact saved HMP keywords plus BOTH original GREENCHANNEL2 alternatives; absent secondary keyword selection not invented. Neutral Tint2 equivalence must be proved separately.',dependencies=dict(oldShipShaderCatalogueSha256=sha((ROOT/'assets/ship-hangar/shader-source/catalogue.json').read_bytes()),oldMaterialFactoryTextSha256=sha((ROOT/'ship-hangar/materials.mjs').read_bytes().replace(b'\r\n',b'\n'))))
 write(OUT/'source.json',result);print(json.dumps(dict(shader=result['shader']['id'],counts=counts,selected=[{k:p[k] for k in ['index','stage','keywords','identicalOldShipProgram']} for p in selected])))
if __name__=='__main__':run()
