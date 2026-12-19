"""Read-only original standing-pair/table capability provenance."""
from pathlib import Path
import sys,os,json,hashlib,collections
sys.dont_write_bytecode=True
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','UV_THREADPOOL_SIZE']:os.environ[k]='1'
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/cantina-owned-interactions';OUT=ROOT/'assets/cantina-owned-interactions';GAME=Path(r'C:\Program Files\EA Games\SWGoH\SWGoH_Data')
sys.path.insert(0,str(ROOT/'work/python'))
import UnityPy
from export_roster_room_source_evidence import sha,write,canon
def tree_sha(v):return sha(json.dumps(v,sort_keys=True).encode())
def discover():
    p=GAME/'resources.assets';env=UnityPy.load(str(p));clips={};controllers=[];actors=[]
    for o in env.objects:
        if o.assets_file.name!='resources.assets':continue
        if o.type.name=='AnimationClip':
            c=o.read_typetree();name=c['m_Name']
            if any(t in name for t in ['cantina_pairedstanding','cantinapatron_playing_at_table']):
                write(OUT/'source/clips'/f'{name}.json',c);d=c['m_MuscleClip']['m_Clip']['data'];clips[str(o.path_id)]=dict(name=name,pathId=str(o.path_id),treeSha256=tree_sha(c),start=c['m_MuscleClip']['m_StartTime'],stop=c['m_MuscleClip']['m_StopTime'],rate=c['m_SampleRate'],streamed=d['m_StreamedClip']['curveCount']+d['m_StreamedClip'].get('discreteCurveCount',0),dense=d['m_DenseClip']['m_CurveCount'],constant=len(d['m_ConstantClip']['data']),bindings=dict(collections.Counter(str((b['typeID'],b['customType'])) for b in c['m_ClipBindingConstant']['genericBindings'])))
        elif o.type.name=='AnimatorController':
            ct=o.read_typetree()
            if 'cantinapatron' in ct['m_Name'] or 'pairedstanding' in ct['m_Name']:
                write(OUT/'source/controllers'/f'{ct["m_Name"]}.json',ct);controllers.append(dict(name=ct['m_Name'],pathId=str(o.path_id),treeSha256=tree_sha(ct),clips=ct['m_AnimationClips'],tos=ct['m_TOS'],controller=ct['m_Controller']))
        elif o.type.name=='Animator':
            a=o.read();name=a.m_GameObject.read().m_Name
            if a.m_Controller.m_PathID==984:
                av=a.m_Avatar.read_typetree();write(WORK/'donor-avatars'/f'{o.path_id}.json',av);actors.append(dict(name=name,animatorPathId=str(o.path_id),avatarPathId=str(a.m_Avatar.m_PathID),avatarTreeSha256=tree_sha(av),controllerPathId=str(a.m_Controller.m_PathID),animator=o.read_typetree(),human=av['m_Avatar']['m_Human']['data']))
    asset=next(o.assets_file for o in env.objects if o.assets_file.name=='resources.assets');write(OUT/'source/discovery.json',dict(assetFile='resources.assets',assetSha256=sha(p.read_bytes()),assetBytes=p.stat().st_size,unityVersion=str(getattr(asset,'unity_version',None)),clips=clips,controllers=controllers,actors=actors));print(json.dumps(dict(clips=clips,controllers=[(c['name'],c['pathId']) for c in controllers],actors=[(a['name'],a['animatorPathId'],a['avatarPathId']) for a in actors]),indent=2))
if __name__=='__main__':discover()
