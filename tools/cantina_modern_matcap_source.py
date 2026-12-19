"""Exact fifteen original Modern shader712 bindings; read-only sources."""
import sys,os,json,struct,hashlib,re
from pathlib import Path
sys.dont_write_bytecode=True
for n in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS']:os.environ[n]='1'
ROOT=Path(__file__).resolve().parents[1];OTHER=ROOT.parent/'swgoh-quest-overlay';OUT=ROOT/'assets/cantina-modern-matcap';WORK=ROOT/'work/cantina-modern-matcap';GAME=Path('C:/Program Files/EA Games/SWGoH/SWGoH_Data')
sys.path[:0]=[str(ROOT/'work/python'),str(ROOT/'tools')]
import UnityPy
from UnityPy.helpers.CompressionHelper import decompress_lz4
from UnityPy.export.ShaderConverter import ShaderSubProgram
from UnityPy.streams import EndianBinaryReader
from disassemble_cantina_shaders import disassemble
IDS=['3523','3578','3633','3662','3696','3834','4477','4478','4479','4480','4481','4482','4483','4484','4485']
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
def run():
 scenePath=OTHER/'assets/cantina-modern/scene-spec.json';scene=json.loads(scenePath.read_bytes());renderers=[r for r in scene['renderers'] if r['id'] in IDS];mids={m for r in renderers for m in r['materials']};mats=[m for m in scene['materials'] if m['id'] in mids];assert len(renderers)==15 and all(m['shader']=='resources.assets:712' for m in mats)
 env=UnityPy.load(str(GAME/'resources.assets'));env.load_file(str(GAME/'sharedassets2.assets'));env.load_file(str(GAME/'level2'));objects={(o.assets_file.name,o.path_id):o for o in env.objects};reader=objects['resources.assets',712];shader=reader.read();tree=reader.read_typetree();selected=[];seen={};profiles={tuple(m['native']['m_ValidKeywords']) for m in mats};pass0=tree['m_ParsedForm']['m_SubShaders'][0]['m_Passes'][0]
 for material in mats:
  file,id=material['id'].split(':');assert sha(objects[file,int(id)].get_raw_data())==material['nativeSerializedSha256']
 for pi in range(len(shader.platforms)):
  for off,length,size in zip(shader.offsets[pi],shader.compressedLengths[pi],shader.decompressedLengths[pi]):
   data=decompress_lz4(bytes(shader.compressedBlob[off:off+length]),size);count=struct.unpack_from('<I',data)[0]
   for n in range(count):
    start,size,_=struct.unpack_from('<III',data,4+12*n);raw=data[start:start+size]
    if len(raw)<8 or struct.unpack_from('<I',raw,4)[0] not in [15,17]:continue
    sub=ShaderSubProgram(EndianBinaryReader(raw,endian='<'));kw=set(sub.m_Keywords);matches=[list(p) for p in profiles if kw<=set(p)|{'_GREENCHANNEL_NOTINT','_GREENCHANNEL_TINT','_GREENCHANNEL2_NOTINT','_GREENCHANNEL2_TINT'} and all(k in set(p) for k in kw if not k.startswith('_GREENCHANNEL')) and all(k in kw for k in p if not k.startswith('_GREENCHANNEL'))]
    if not matches:continue
    # Do not admit alternative explicit tint keywords when a material saved one.
    matches=[p for p in matches if all(not any(x.startswith(prefix) for x in p) or any(x.startswith(prefix) and x in kw for x in p) for prefix in ['_GREENCHANNEL_','_GREENCHANNEL2_'])]
    if not matches:continue
    at=sub.m_ProgramCode.find(b'DXBC')
    if at<0:continue
    code=sub.m_ProgramCode[at:];code=code[:struct.unpack_from('<I',code,24)[0]];h=sha(code);stage=struct.unpack_from('<I',raw,4)[0];name=seen.get(h)
    if name is None:
     name=f'{n}-{stage}';p=OUT/'programs';p.mkdir(parents=True,exist_ok=True);(p/(name+'.asm')).write_text('\n'.join(x.rstrip() for x in disassemble(code).splitlines())+'\n',encoding='utf8',newline='\n');(p/(name+'.dxbc')).write_bytes(code);seen[h]=name
    stageKey='progVertex' if stage==15 else 'progFragment';pg=pass0[stageKey];platformSubs=pg['m_PlayerSubPrograms'][pi+3] if len(pg['m_PlayerSubPrograms'])>pi+3 else []
    slot=next(i for i,v in enumerate(platformSubs) if v['m_BlobIndex']==n);paramIndex=pg['m_ParameterBlobIndices'][pi+3][slot];ps,pl,_=struct.unpack_from('<III',data,4+12*paramIndex);paramRaw=data[ps:ps+pl];records=[];buffer=None
    for at in range(24,len(paramRaw)-28,4):
     ln=struct.unpack_from('<I',paramRaw,at)[0]
     if 3<=ln<=64 and re.fullmatch(rb'[_A-Za-z$][_A-Za-z0-9$]*',paramRaw[at+4:at+4+ln]):
      text=paramRaw[at+4:at+4+ln].decode();end=(at+4+ln+3)&~3
      if end+24>len(paramRaw):continue
      ints=list(struct.unpack_from('<6i',paramRaw,end))
      if text in ['$Globals','UnityPerCamera','UnityLighting','UnityPerDraw','UnityPerFrame']:buffer=text
      records.append(dict(name=text,buffer=buffer,recordByteOffset=at,followingInt32=ints))
    (OUT/'programs'/f'parameters-{paramIndex}.bin').write_bytes(paramRaw)
    selected.append(dict(index=n,stage=stage,keywords=sub.m_Keywords,file='programs/'+name+'.asm',dxbcSha256=h,matches=matches,parameters=dict(index=paramIndex,file=f'programs/parameters-{paramIndex}.bin',sha256=sha(paramRaw),records=records)))
 usedTextures={s['texture'] for m in mats for s in m['textures'] if s['texture']};textures=[t for t in scene['textures'] if t['id'] in usedTextures]
 result=dict(schema='cantina-modern-matcap-source/1',base='7a56f999f725f155e8eb9150d66595cd2c704750',sceneSpecSha256=sha(scenePath.read_bytes()),sourceFiles={n:sha((GAME/n).read_bytes()) for n in ['level2','sharedassets2.assets','resources.assets']},shader=dict(id='resources.assets:712',name=tree['m_ParsedForm']['m_Name'],serializedSha256=sha(reader.get_raw_data()),properties=tree['m_ParsedForm']['m_PropInfo'],state=pass0['m_State'],nameIndices=pass0['m_NameIndices'],commonParameters={k:pass0[k]['m_CommonParameters'] for k in ['progVertex','progFragment']}),coordinateContract=scene['coordinateContract'],renderers=renderers,materials=mats,textures=textures,meshes=[m for m in scene['meshes'] if m['id'] in {r['mesh'] for r in renderers}],programs=selected)
 dump(OUT/'source.json',result);dump(WORK/'program-bindings.json',{k:dict(common=pass0[k]['m_CommonParameters'],subprograms=[p for p in pass0[k]['m_SubPrograms'] if p['m_BlobIndex'] in {v['index'] for v in selected}]) for k in ['progVertex','progFragment']});print(json.dumps(dict(renderers=len(renderers),materials=len(mats),programs=[dict(index=p['index'],stage=p['stage'],keywords=p['keywords']) for p in selected],unique=len(seen))))
if __name__=='__main__':run()
