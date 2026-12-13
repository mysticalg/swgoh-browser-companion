"""Own-controller source pose inputs and original-skin metadata, read only."""
import sys,os,json,hashlib,struct,math,gc,re
from pathlib import Path
sys.dont_write_bytecode=True
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/roster-room-source-evidence'
sys.path.insert(0,str(ROOT/'work/python'))
import numpy as np
from extract_cantina_assets import load_bundle,DEFAULT_CACHE,transform_maps,matrix4,mesh_arrays,bundle_data
from export_native_idles import select_clip
from export_roster_room_source_evidence import glb,sha,mat,write
def f(x):return struct.unpack('<f',struct.pack('<f',x))[0]
def zero_channels(clip):
    data=clip['m_MuscleClip']['m_Clip']['data'];s=data['m_StreamedClip'];count=s['curveCount']+s.get('discreteCurveCount',0);values=[None]*count;blob=struct.pack('<'+'I'*len(s['data']),*s['data']);offset=0
    while offset<len(blob):
        t,n=struct.unpack_from('<fi',blob,offset);offset+=8
        for _ in range(n):
            i,a,b,c,d=struct.unpack_from('<i4f',blob,offset);offset+=20
            if math.isfinite(t) and t<=0:
                if t==0 or a==b==c==0:values[i]=d
                else:raise ValueError('Streamed pose zero is not an exact authored key/constant; sampler proof required')
    if any(v is None for v in values):raise ValueError('No exact original streamed key at time zero')
    d=data['m_DenseClip'];x=f(f(-d['m_BeginTime'])*d['m_SampleRate']);i=math.trunc(x);a=f(x-i);n=d['m_FrameCount'];w=d['m_CurveCount'];arr=d['m_SampleArray'];first=max(0,min(n-1,i));second=max(0,min(n-1,i+1))
    for k in range(w):values.append(f(arr[first*w+k]+f(f(arr[second*w+k]-arr[first*w+k])*a)))
    return values+data['m_ConstantClip']['data']
def one(slug,names,cpu):
    env,bundle,file=load_bundle(DEFAULT_CACHE,'char_'+slug+'_pre');objects=[o for o in env.objects if o.assets_file.name==file];a=next(o.read() for o in objects if o.type.name=='Animator' and o.read().m_GameObject.read().m_Name.lower()=='unit.char_'+slug.lower()+'_pre' and o.read().m_Avatar.m_PathID and o.read().m_Controller.m_PathID);avatar=a.m_Avatar.read_typetree();data=json.loads((ROOT/'assets/cantina/animations'/f'{slug}.json').read_text());basis_path=WORK/'verified'/f'{slug}.json';basis=json.loads(basis_path.read_text()) if basis_path.exists() else json.loads((ROOT/'assets/roster-room-source-evidence/catalogue.json').read_text())['models'][slug];tos=dict(avatar['m_TOS'])
    controller=a.m_Controller.read();override={}
    if type(controller).__name__=='AnimatorOverrideController':
        for pair in controller.m_Clips:
            x,y=(pair.first,pair.second) if hasattr(pair,'first') else pair
            if y.m_PathID:override[x.m_PathID]=y
        controller=controller.m_Controller.read()
    effective=[override.get(p.m_PathID,p) for p in controller.m_AnimationClips];matches={p.m_PathID:p for p in effective if p.m_PathID and p.read().m_Name==data['name']}
    if not matches:raise ValueError('Pinned idle absent from exact own controller')
    ptr=next(iter(matches.values()));clip=ptr.read_typetree();indices=[i for i,p in enumerate(effective) if p.m_PathID==ptr.m_PathID];ct=controller.object_reader.read_typetree();labels=dict(ct['m_TOS']);states=[]
    for machine in ct['m_Controller']['m_StateMachineArray']:
        for state in machine['data']['m_StateConstantArray']:
            s=state['data'];used=[n['data']['m_ClipID'] for tree in s['m_BlendTreeConstantArray'] for n in tree['data']['m_NodeArray']]
            if set(used)&set(indices):states.append(dict(name=labels.get(s['m_NameID']),feetIK=s['m_IKOnFeet'],speed=s['m_Speed']))
    row=dict(modelKey=slug,modelSha256=basis['modelSha256'],poseSha256=sha((ROOT/'assets/cantina/animations'/f'{slug}.json').read_bytes()),ownAnimatorVerified=True,animator=a.m_GameObject.read().m_Name,avatarPathId=str(a.m_Avatar.m_PathID),avatarTreeSha256=sha(json.dumps(avatar,sort_keys=True).encode()),controllerPathId=str(a.m_Controller.m_PathID),controllerTreeSha256=sha(json.dumps(a.m_Controller.read_typetree(),sort_keys=True).encode()),clipPathId=str(ptr.m_PathID),clipAssetsFile=ptr.read().object_reader.assets_file.name,clipName=clip['m_Name'],clipTreeSha256=sha(json.dumps(clip,sort_keys=True).encode()),legacyHumanoid=bool(data['humanoid']),states=states,sourceTime=0,sourceZero=None,nativeEvaluation=None)
    row['clipCandidates']=[dict(pathId=str(p.m_PathID),treeSha256=sha(json.dumps(p.read_typetree(),sort_keys=True).encode())) for p in matches.values()]
    ambiguous=len({p['treeSha256'] for p in row['clipCandidates']})>1
    if ambiguous:row['clipPathId']=None;row['clipTreeSha256']=None
    try:
        if ambiguous:raise ValueError('Multiple distinct own-controller clips share the pinned idle name; exact original selection pending')
        raw=zero_channels(clip);slot=0;scalars={};direct=[];unresolved=[];muscles=[0.]*95
        for b in clip['m_ClipBindingConstant']['genericBindings']:
            width=(4 if b['attribute']==2 else 3) if b['typeID']==4 else 1;v=raw[slot:slot+width];slot+=width
            if b['typeID']==95 and b['customType']==8:
                info=names[str(b['attribute'])];scalars[info['name']]=v[0]
                if info['muscleIndex']>=0:muscles[info['muscleIndex']]=v[0]
            elif b['typeID']==4:
                path=tos.get(b['path']);
                if path is None:
                    unresolved.append(dict(pathCrc=b['path'],attribute=b['attribute'],value=v));continue
                direct.append(dict(path=path,bone=path.split('/')[-1] if path else row['animator'],property={1:'position',2:'quaternion',3:'scale',4:'euler'}[b['attribute']],value=v))
        if slot!=len(raw):raise ValueError('Exact scalar binding coverage mismatch')
        vector=lambda n,w=3:{c:scalars.get(n+'.'+c,1 if c=='w' else 0) for c in 'xyzw'[:w]}
        row['sourceZero']=dict(method='Original streamed keys exactly at zero/held constants; native-proved float32 dense branch; no interpolation reconstruction',body=dict(t=vector('RootT'),q=vector('RootQ',4),s=dict(x=1,y=1,z=1)),muscles=muscles,goals=[dict(t=vector(n+'T'),q=vector(n+'Q',4),s=dict(x=1,y=1,z=1)) for n in ['LeftFoot','RightFoot','LeftHand','RightHand']],direct=direct,unresolvedDirect=unresolved)
        if data['humanoid']:
            preferred=[s for s in states if re.search('home|detail',s['name'],re.I)] or [s for s in states if s['name'].lower()=='idle'] or states
            flags={s['feetIK'] for s in preferred}
            if len(flags)!=1:raise ValueError('Original selected-clip state feet-IK policy ambiguous')
            cpu.bytes(cpu.ram+0x1000,bytes(0x2ff000));cpu.next=cpu.ram+0x1000;cpu.goal_audits=[];cpu.blocks.clear();cpu.context(avatar['m_Avatar']);pose=cpu.frame(dict(time=0,**{k:v for k,v in row['sourceZero'].items() if k in ['body','muscles','goals']}),feet_ik=next(iter(flags)))
            out=[]
            for i,p in enumerate(pose['avatar']):
                if not i:continue
                path=tos.get(avatar['m_Avatar']['m_AvatarSkeleton']['data']['m_ID'][i]);out.append(dict(path=path,bone=path.split('/')[-1],position=list(p['t'].values()),quaternion=list(p['q'].values()),scale=list(p['s'].values())))
            row['nativeEvaluation']=dict(method='Installed original default single-state human preparation/IK/full Avatar remap at exact source zero; no live graph/loop parity',bones=out,feetIK=next(iter(flags)),sourceStates=preferred,completeDirectBindings=not unresolved)
        else:row['nativeEvaluation']=dict(method='Original direct-bone source local TRS at exact zero; root normalization must be preserved separately',bones=direct,completeDirectBindings=not unresolved)
    except Exception as e:row['poseEvaluationPending']=str(e)
    # Original bind metadata permits a mathematically defined inverse of the
    # legacy vertex rebake, without copying every model's positions/textures.
    gos,trs,by_go,world,active=transform_maps(objects,activate_roots=True);M=np.array(basis['nativeRootWorldMatrix']).reshape(4,4,order='F');skins=[];N=np.array(basis['exportNormalizationMatrix']).reshape(4,4,order='F');_,doc,access=glb(ROOT/'assets/cantina/avatars'/f'{slug}.glb')
    for o in objects:
        if o.type.name!='SkinnedMeshRenderer':continue
        r=o.read();name=r.m_GameObject.read().m_Name
        if name not in {p['name'] for p in basis['renderers']}:continue
        mesh=r.m_Mesh.read();positions,normals,_,_,handler=mesh_arrays(mesh)
        native_bones=[dict(name=p.read().m_GameObject.read().m_Name,referenceActorMatrix=mat(np.linalg.inv(M)@world(p.m_PathID)),originalBindMatrix=mat(matrix4(bp))) for p,bp in zip(r.m_Bones,mesh.m_BindPose)]
        node=next(n for n in doc['nodes'] if n.get('name')==name and 'mesh' in n)
        if 'skin' not in node:
            skins.append(dict(renderer=name,meshPathId=str(r.m_Mesh.m_PathID),sourcePositionRecoveryMaxError=None,bones=native_bones,status='Exported static renderer; no GPU skin palette'))
            continue
        prim=doc['meshes'][node['mesh']]['primitives'][0];sk=doc['skins'][node['skin']];gnames=[doc['nodes'][i]['extras']['nativeBoneName'] for i in sk['joints']];source_names=[b['name'] for b in native_bones];matrices=np.array([(np.array(native_bones[source_names.index(n)]['referenceActorMatrix']).reshape(4,4,order='F')@np.array(native_bones[source_names.index(n)]['originalBindMatrix']).reshape(4,4,order='F')) for n in gnames]);j=access(prim['attributes']['JOINTS_0']).astype(int);w=access(prim['attributes']['WEIGHTS_0']);K=(matrices[j]*w[:,:,None,None]).sum(1);pg=access(prim['attributes']['POSITION']);actor=(np.linalg.inv(N)@np.column_stack([pg,np.ones(len(pg))]).T).T[:,:3]
        try:recovered=np.linalg.solve(K[:,:3,:3],(actor-K[:,:3,3])[:,:,None])[:,:,0];error=float(np.abs(recovered-positions).max())
        except np.linalg.LinAlgError:error=None
        skins.append(dict(renderer=name,meshPathId=str(r.m_Mesh.m_PathID),originalPositionsSha256=sha(positions.astype('<f4').tobytes()),originalNormalsSha256=sha(normals.astype('<f4').tobytes()),sourcePositionRecoveryMaxError=error,bones=native_bones))
    row['originalSkinInputs']=skins
    row['skinLimit']='Current GLB uses baked vertices/inverse-reference matrices. Native dynamic deformation is not certified until original skin is restored; source inputs above support per-vertex weighted-matrix unbake.'
    row['legacyFirstKeySnapshot']=[dict(bone=t['bone'],property=t['property'],value=t['values'][:4 if t['property']=='quaternion' else 3]) for t in data['tracks']]
    return row
def main():
    from export_cantina_mandalorian_locomotion import AnimatorCPU
    names=json.loads((WORK/'binding-names.json').read_text());cpu=AnimatorCPU();proof=json.loads((WORK/'local-proof.json').read_text());result={};pending={}
    for slug in proof['models']:
        try:
            row=one(slug,names,cpu);result[slug]=row;write(WORK/'poses'/f'{slug}.json',row);print(slug,'native' if row['nativeEvaluation'] else row.get('poseEvaluationPending'),flush=True)
        except Exception as e:pending[slug]=str(e);print('PENDING',slug,str(e),flush=True)
        gc.collect()
    write(WORK/'pose-proof.json',dict(models=result,pending=pending))
if __name__=='__main__':main()
