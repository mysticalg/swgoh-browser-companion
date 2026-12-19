"""Exact material135 selection metadata only; immutable037b programs are reused."""
import sys,json,hashlib,struct
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'work/python'))
import UnityPy
GAME=Path('C:/Program Files/EA Games/SWGoH');OUT=ROOT/'assets/cantina-modern-matcap-tint';OUT.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
def dump(name,obj): (OUT/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
def main():
 parent=ROOT/'assets/cantina-modern-matcap';raw=(parent/'source.json').read_bytes();source=json.loads(raw)
 shader=next(o for o in UnityPy.load(str(GAME/'SWGoH_Data/resources.assets')).objects if o.path_id==712);material=next(o for o in UnityPy.load(str(GAME/'SWGoH_Data/sharedassets2.assets')).objects if o.path_id==135)
 st=shader.read_typetree()['m_ParsedForm'];mt=material.read_typetree();sm=next(m for m in source['materials'] if m['id']=='sharedassets2.assets:135');assert sha(shader.get_raw_data())==source['shader']['serializedSha256'];assert sha(material.get_raw_data())==sm['nativeSerializedSha256']
 p=st['m_SubShaders'][0]['m_Passes'][0];names=st['m_KeywordNames'];stages={}
 for key,kind in [('progVertex',15),('progFragment',17)]:
  groups=[g for g in p[key]['m_PlayerSubPrograms'] if g and all(s['m_GpuProgramType']==kind for s in g)];assert len(groups)==1;group=groups[0]
  stages[key]=dict(gpuProgramType=kind,serializedKeywordStateMask=p[key]['m_SerializedKeywordStateMask'],variants=[dict(ordinal=i,blobIndex=v['m_BlobIndex'],keywordIndices=v['m_KeywordIndices'],shaderRequirements=v['m_ShaderRequirements']) for i,v in enumerate(group)])
 metadataPath=GAME/'SWGoH_Data/il2cpp_data/Metadata/global-metadata.dat';metadata=metadataPath.read_bytes();header=struct.unpack_from('<8I',metadata);assert header[:2]==(0xfab11baf,39)
 literals=[]
 for value in ['_GREENCHANNEL_NOTINT','_GREENCHANNEL_TINT','_GREENCHANNEL2_NOTINT','_GREENCHANNEL2_TINT','_GreenChannel','_GreenChannel2']:
  hits=[]
  for index in range(header[4]-1):
   a,b=struct.unpack_from('<II',metadata,header[2]+index*4)
   if metadata[header[5]+a:header[5]+b]==value.encode():hits.append(index)
  literals.append(dict(value=value,indices=hits,meaning='Literal presence/absence only, not proof of call execution or absence of dynamic keyword writes.'))
 dump('selection-source.json',dict(schema='cantina-modern-matcap-tint-source/1',base='037b9ab7368ef622edc504db9c6d9ab3208663a5',parent=dict(sourceSha256=sha(raw),programsSha256=sha((parent/'programs.json').read_bytes()),adapterSha256=sha((parent/'adapter.mjs').read_bytes())),renderer=next(r for r in source['renderers'] if r['id']=='4481'),material=dict(id=sm['id'],serializedSha256=sm['nativeSerializedSha256'],name=mt['m_Name'],validKeywords=mt['m_ValidKeywords'],invalidKeywords=mt['m_InvalidKeywords'],editorFloats=mt['m_SavedProperties']['m_Floats']),shader=dict(id='resources.assets:712',serializedSha256=source['shader']['serializedSha256'],keywordNames=names,keywordFlags=st['m_KeywordFlags']),stages=stages,metadata=dict(sha256=sha(metadata),literals=literals),limits=['Saved keyword state is not current post-global/remap draw state.','Serialized variant order is pinned. Its identity to a particular live runtime vector and exclusion cache is not asserted.','No saved editor float is evaluated as a keyword selector.']))
 print(json.dumps(dict(material=sm['id'],stages={k:len(v['variants']) for k,v in stages.items()},literals=literals)))
if __name__=='__main__':main()
