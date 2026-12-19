"""Read-only native hangar/ship discovery; outputs only this package namespace."""
import sys,os,json,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'work/python'))
from extract_cantina_assets import load_bundle,DEFAULT_CACHE,transform_maps
OUT=ROOT/'assets/ship-hangar';WORK=ROOT/'work/ship-hangar'
sha=lambda b:hashlib.sha256(b).hexdigest()
def dump(path,data):
 path=path.resolve()
 if not any(path.is_relative_to(p.resolve()) for p in [OUT,WORK]):raise ValueError('Outside owned outputs')
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(data,indent=2,default=lambda v:dict(bytes=len(v),sha256=sha(v)) if isinstance(v,bytes) else str(v))+'\n',encoding='utf8',newline='\n')
def inspect(bundle):
 env,p,file=load_bundle(DEFAULT_CACHE,bundle);objects=[o for o in env.objects if o.assets_file.name==file];gos,trs,bygo,world,active=transform_maps(objects,activate_roots=True)
 record=dict(bundle=bundle,bundleSha256=sha(p.read_bytes()),assetFile=file,containers=list(env.container),roots=[dict(id=str(t.object_reader.path_id),name=gos[t.m_GameObject.m_PathID].m_Name,world=world(t.object_reader.path_id).reshape(16,order='F').tolist()) for t in trs.values() if not t.m_Father.m_PathID],components=[],renderers=[],shaders={})
 for o in objects:
  if o.type.name in ['Animator','Animation','Camera','Light']:
   record['components'].append(dict(type=o.type.name,id=str(o.path_id),native=o.read_typetree()))
  if o.type.name=='MonoBehaviour':
   c=o.read();name=c.m_Script.read().m_ClassName if c.m_Script.m_PathID else 'unknown';record['components'].append(dict(type=name,id=str(o.path_id),native=o.read_typetree()))
  if o.type.name in ['SkinnedMeshRenderer','MeshRenderer']:
   rr=o.read();mats=[]
   for ptr in rr.m_Materials:
    if not ptr.m_PathID:continue
    m=ptr.read();s=m.m_Shader.read();name=s.m_ParsedForm.m_Name;sid=str(m.m_Shader.m_PathID);record['shaders'][sid]=name;mats.append(dict(name=m.m_Name,id=str(ptr.m_PathID),shader=name))
   record['renderers'].append(dict(type=o.type.name,id=str(o.path_id),name=rr.m_GameObject.read().m_Name,enabled=bool(rr.m_Enabled),materials=mats))
 dump(WORK/'source'/f'{bundle}.json',record)
 print(json.dumps(dict(bundle=bundle,roots=record['roots'],renderers=len(record['renderers']),shaders=record['shaders'],components=[c['type'] for c in record['components']])),flush=True)
if __name__=='__main__':
 for name in sys.argv[1:] or ['env_empire_hangar_pre','env_empire_hangar_02_pre','env_space_deathstar_01_pre','ship_tiefighter_pre','ship_executor_pre']:inspect(name)
