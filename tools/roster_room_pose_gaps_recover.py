"""Exact scoped source-pose recovery. All original sources are read only."""
from pathlib import Path
import sys,os,json,hashlib,zlib,struct,math,gc,argparse
sys.dont_write_bytecode=True
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','UV_THREADPOOL_SIZE']:os.environ[key]='1'
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/roster-room-pose-gaps';OUT=ROOT/'assets/roster-room-pose-gaps'
sys.path.insert(0,str(ROOT/'work/python'))
import numpy as np
from extract_cantina_assets import load_bundle,DEFAULT_CACHE,transform_maps,local_matrix,matrix4,mesh_arrays
from export_roster_room_source_evidence import glb,sha,mat,write,canon
INPUT_SHA='91b6df75937cbdd6d13ea4e54c719fd7de65ddba9f6c85e8555aa7a66b17b9da'
BASE=ROOT/'assets/roster-room-source-evidence'
def read(path):return json.loads(path.read_text())
def tree_sha(tree):return sha(json.dumps(tree,sort_keys=True).encode())
def inputs():
    p=WORK/'source-pose-gaps.json'
    if sha(p.read_bytes())!=INPUT_SHA:raise ValueError('Authoritative 43-gap input fingerprint differs')
    data=read(p)
    if len(data['records'])!=43 or sha((BASE/'catalogue.json').read_bytes())!=data['sourceCatalogueSha256']:raise ValueError('Scope/base differs')
    return data
def source(gap):
    key=gap['modelKey'];env,bundle,file=load_bundle(DEFAULT_CACHE,'char_'+key+'_pre');objects=[o for o in env.objects if o.assets_file.name==file]
    if sha(bundle.read_bytes())!=gap['sourceBundleSha256']:raise ValueError('Source bundle differs')
    if sha((ROOT/'assets/cantina/avatars'/f'{key}.glb').read_bytes())!=gap['modelSha256']:raise ValueError('Model differs')
    actor=next(o.read() for o in objects if o.type.name=='Animator' and o.read().m_GameObject.read().m_Name.lower()=='unit.char_'+key.lower()+'_pre')
    avatar=actor.m_Avatar.read_typetree();gos,trs,by_go,world,active=transform_maps(objects,activate_roots=True);root=by_go[actor.m_GameObject.m_PathID].object_reader.path_id
    paths={};ids={}
    def visit(tid,path):
        t=trs[tid];name=gos[t.m_GameObject.m_PathID].m_Name;crc=zlib.crc32(path.encode())&0xffffffff
        row=dict(path=path,pathCrc=crc,transformPathId=str(tid),gameObjectPathId=str(t.m_GameObject.m_PathID),bone=name,parentTransformPathId=str(t.m_Father.m_PathID),localMatrix=mat(local_matrix(t)),referenceActorMatrix=mat(np.linalg.inv(world(root))@world(tid)),active=bool(active(t.m_GameObject.m_PathID)))
        paths.setdefault(crc,[]).append(row);ids[tid]=row
        for child in t.m_Children:
            if child.m_PathID not in trs:raise ValueError('External child transform requires explicit source recovery')
            child_name=gos[trs[child.m_PathID].m_GameObject.m_PathID].m_Name;visit(child.m_PathID,path+'/'+child_name if path else child_name)
    visit(root,'')
    controller=actor.m_Controller.read();overrides={};override_rows=[]
    if type(controller).__name__=='AnimatorOverrideController':
        for pair in controller.m_Clips:
            x,y=(pair.first,pair.second) if hasattr(pair,'first') else pair
            override_rows.append(dict(originalPathId=str(x.m_PathID),replacementPathId=str(y.m_PathID)))
            if y.m_PathID:overrides[x.m_PathID]=y
        controller=controller.m_Controller.read()
    clips=[overrides.get(p.m_PathID,p) for p in controller.m_AnimationClips];ct=controller.object_reader.read_typetree();tos=dict(ct['m_TOS']);states=[]
    for mi,machine in enumerate(ct['m_Controller']['m_StateMachineArray']):
        for si,s in enumerate(machine['data']['m_StateConstantArray']):
            row=s['data'];used=[n['data']['m_ClipID'] for tree in row['m_BlendTreeConstantArray'] for n in tree['data']['m_NodeArray'] if n['data']['m_ClipID']<len(clips)]
            states.append(dict(machine=mi,index=si,default=si==machine['data']['m_DefaultState'],name=tos.get(row['m_NameID']),speed=row['m_Speed'],feetIK=row['m_IKOnFeet'],cycleOffset=row.get('m_CycleOffset'),clipIndices=used,raw=row))
    return dict(env=env,bundle=bundle,file=file,objects=objects,actor=actor,avatar=avatar,paths=paths,ids=ids,root=root,clips=clips,states=states,controller=controller,overrideRows=override_rows,world=world,trs=trs,gos=gos)
def inspect():
    result={}
    for gap in inputs()['records']:
        try:
            s=source(gap);missing=[u for u in gap.get('unresolvedDirect',[]) if len(s['paths'].get(u['pathCrc'],[]))!=1]
            result[gap['modelKey']]=dict(unresolved=len(gap.get('unresolvedDirect',[])),missing=missing,resolved=[dict(channel=u,targets=s['paths'].get(u['pathCrc'],[])) for u in gap.get('unresolvedDirect',[])],hierarchy=list(s['ids'].values()),avatarTreeSha256=tree_sha(s['avatar']),controllerTreeSha256=tree_sha(s['actor'].m_Controller.read_typetree()),clips=[dict(index=i,name=p.read().m_Name,pathId=str(p.m_PathID),treeSha256=tree_sha(p.read_typetree())) for i,p in enumerate(s['clips']) if p.m_PathID],states=s['states'],overrides=s['overrideRows'])
            print(gap['modelKey'],'missing',len(missing),flush=True)
        except Exception as e:result[gap['modelKey']]=dict(error=str(e));print(gap['modelKey'],'ERROR',str(e),flush=True)
        gc.collect()
    write(WORK/'inspection.json',result)
def streamed(clip):
    s=clip['m_MuscleClip']['m_Clip']['data']['m_StreamedClip'];blob=struct.pack('<'+'I'*len(s['data']),*s['data']);at=0;frames=[]
    while at<len(blob):
        time,count=struct.unpack_from('<fi',blob,at);at+=8;keys=[]
        for _ in range(count):
            index,*coeff=struct.unpack_from('<i4f',blob,at);at+=20;keys.append(dict(index=index,coeff=coeff))
        frames.append(dict(time=time,keys=keys))
    return frames
def exact_stream_values(clip,time):
    s=clip['m_MuscleClip']['m_Clip']['data']['m_StreamedClip'];count=s['curveCount']+s.get('discreteCurveCount',0);last={}
    for frame in streamed(clip):
        if frame['time']<=time:
            for key in frame['keys']:last[key['index']]=(frame['time'],key['coeff'])
    values=[];proof=[]
    for i in range(count):
        if i not in last:raise ValueError('No source key for streamed scalar '+str(i))
        t,c=last[i]
        if t!=time and not all(v==0 for v in c[:3]):raise ValueError('Stream scalar '+str(i)+' requires native polynomial interpolation')
        if not math.isfinite(c[3]):raise ValueError('Nonfinite original scalar')
        values.append(c[3]);proof.append(dict(index=i,keyTime=t if math.isfinite(t) else str(t),keyValue=c[3],coefficients=c,policy='exact-authored-key' if t==time else 'original-zero-polynomial-held-value'))
    return values,proof
def select_clip(s,gap):
    if gap['clipPathId']:
        matches=[p for p in s['clips'] if str(p.m_PathID)==gap['clipPathId'] and tree_sha(p.read_typetree())==gap['clipTreeSha256']]
        if not matches:raise ValueError('Pinned clip no longer in own effective controller')
        ptr=matches[0];indices=[i for i,p in enumerate(s['clips']) if p.m_PathID==ptr.m_PathID];states=[st for st in s['states'] if set(st['clipIndices'])&set(indices)]
    else:
        # Exact original Homescreen state has one leaf; avoids damaged/combat
        # blend-tree defaults and makes the new-vs-legacy relation explicit.
        states=[st for st in s['states'] if st['name']=='Homescreen Idle' and len(set(st['clipIndices']))==1]
        if len(states)!=1:raise ValueError('No unique own Homescreen Idle single-clip state')
        ptr=s['clips'][states[0]['clipIndices'][0]]
    preferred=[st for st in states if 'home' in st['name'].lower() or 'detail' in st['name'].lower()] or [st for st in states if st['name'].lower()=='idle'] or states
    if len({st['feetIK'] for st in preferred})!=1:raise ValueError('Selected state IK policy is ambiguous')
    return ptr,preferred
def sample_inspect():
    result={}
    for gap in inputs()['records']:
        s=source(gap);ptr,states=select_clip(s,gap);clip=ptr.read_typetree();mc=clip['m_MuscleClip'];start=mc['m_StartTime'];end=mc['m_StopTime'];times=sorted(set([start,end,0]+[f['time'] for f in streamed(clip) if math.isfinite(f['time']) and start<=f['time']<=end]));valid=[]
        for t in times:
            try:v,proof=exact_stream_values(clip,t);valid.append(t)
            except ValueError:pass
        own=set(h for h,p in s['avatar']['m_TOS'])|set(s['avatar']['m_Avatar']['m_AvatarSkeleton']['data']['m_ID'])|set(s['paths'])
        unknown=sorted(set(u['pathCrc'] for u in gap.get('unresolvedDirect',[]))-own);lookup={}
        for o in s['env'].objects:
            if o.type.name!='Avatar':continue
            a=o.read_typetree()
            for crc,path in a['m_TOS']:
                if crc in unknown:lookup.setdefault(crc,[]).append(dict(path=path,avatar=a['m_Name'],avatarTreeSha256=tree_sha(a)))
        result[gap['modelKey']]=dict(clip=clip['m_Name'],duration=[start,end],validTimes=valid,states=[{k:v for k,v in st.items() if k!='raw'} for st in states],unboundCrcs=unknown,dependencyAvatarMatches=lookup)
        print(gap['modelKey'],'valid',valid[:3],valid[-1:] if len(valid)>3 else [],'absent',len(unknown),'dependency',len(lookup),flush=True);gc.collect()
    write(WORK/'sample-inspection.json',result)
def source_skins(s,basis):
    M=np.array(basis['nativeRootWorldMatrix']).reshape(4,4,order='F');rows=[];influence=set();rigid=[]
    for o in s['objects']:
        if o.type.name=='MeshRenderer':
            renderer=o.read();name=renderer.m_GameObject.read().m_Name
            if name in {r['name'] for r in basis['renderers']}:
                tid=next(i for i,t in s['trs'].items() if t.m_GameObject.m_PathID==renderer.m_GameObject.m_PathID);influence.add(tid)
                rigid.append(dict(renderer=name,rendererPathId=str(o.path_id),sourcePath=s['ids'][tid]['path'],transformPathId=str(tid),referenceActorMatrix=mat(np.linalg.inv(M)@s['world'](tid)),role='Original rigid MeshRenderer; exported one-bone synthetic skin follows this exact source attachment; keep original GLB inverse-reference bind'))
        if o.type.name!='SkinnedMeshRenderer':continue
        renderer=o.read();name=renderer.m_GameObject.read().m_Name
        if name not in {r['name'] for r in basis['renderers']}:continue
        mesh=renderer.m_Mesh.read();pos,norm,_,_,handler=mesh_arrays(mesh);j=np.asarray(handler.m_BoneIndices,dtype=int).reshape(len(pos),-1);w=np.asarray(handler.m_BoneWeights,dtype=float).reshape(len(pos),-1)
        bones=[]
        for i,(p,bp) in enumerate(zip(renderer.m_Bones,mesh.m_BindPose)):
            tid=p.m_PathID
            if tid not in s['ids']:raise ValueError('Weighted source bone outside own Animator hierarchy')
            used=int(np.count_nonzero((j==i)&(w>0)))
            if used:influence.add(tid)
            bones.append(dict(name=p.read().m_GameObject.read().m_Name,sourcePath=s['ids'][tid]['path'],transformPathId=str(tid),referenceActorMatrix=mat(np.linalg.inv(M)@s['world'](tid)),originalBindMatrix=mat(matrix4(bp)),positiveInfluences=used))
        rows.append(dict(renderer=name,rendererPathId=str(o.path_id),meshPathId=str(renderer.m_Mesh.m_PathID),originalPositionsSha256=sha(pos.astype('<f4').tobytes()),originalNormalsSha256=sha(norm.astype('<f4').tobytes()),bones=bones))
    affecting=set(influence)
    for tid in list(influence):
        while tid!=s['root']:
            tid=s['trs'][tid].m_Father.m_PathID
            if tid not in s['ids']:raise ValueError('Missing source parent')
            affecting.add(tid)
    return rows,influence,affecting,rigid
def resolution_index(s,influence,affecting):
    index={}
    def add(crc,target,evidence):
        index.setdefault(crc,{})[target['transformPathId']]=(target,evidence)
    for crc,rows in s['paths'].items():
        for row in rows:add(crc,row,'exact-own-Animator-relative-hierarchy-CRC32')
    avatar_ids=set(s['avatar']['m_Avatar']['m_AvatarSkeleton']['data']['m_ID'])
    for crc,path in s['avatar']['m_TOS']:
        if zlib.crc32(path.encode())!=crc:raise ValueError('Original Avatar CRC table corrupt')
        candidates=[row for row in s['ids'].values() if row['path']==path or (path and row['path'].endswith('/'+path))]
        if len(candidates)==1:add(crc,candidates[0],'exact-own-Avatar-path-and-unique-source-ancestor-chain')
    return index,avatar_ids
def resolve_binding(binding,value,s,index,avatar_ids,influence,affecting):
    crc=binding['path'];attribute=binding['attribute'];matches=list(index.get(crc,{}).values());row=dict(pathCrc=crc,attribute=attribute,property={1:'position',2:'quaternion',3:'scale',4:'euler'}[attribute],value=value)
    if len(matches)>1:raise ValueError('CRC collision maps multiple own source targets')
    if matches:
        target,proof=matches[0];tid=int(target['transformPathId']);role='weighted-skin-bone' if tid in influence else 'weighted-skin-ancestor' if tid in affecting else 'unweighted-helper-or-prop'
        row.update(status='bound',path=target['path'],bone=target['bone'],transformPathId=target['transformPathId'],role=role,proof=proof,affectsExportedSkin=tid in affecting)
    else:
        if crc in avatar_ids:raise ValueError('Native Avatar skeleton ID has no proven source target '+str(crc))
        row.update(status='unbound-original-channel',path=None,bone=None,transformPathId=None,role='no-own-runtime-transform-slot',affectsExportedSkin=False,proof='Absent from complete own Animator hierarchy CRCs, exact own Avatar TOS target map, and native Avatar skeleton IDs; no target or weighted descendant exists',authoringPath='Stripped/unavailable unless dependency-path evidence supplies it; never guessed')
    return row
def recover_one(gap,cpu,names):
    basis=read(BASE/'catalogue.json')['models'][gap['modelKey']];old=read(BASE/'poses'/f"{gap['modelKey']}.json")
    if sha((BASE/'poses'/f"{gap['modelKey']}.json").read_bytes())!=gap['sourcePoseReceiptSha256']:raise ValueError('Prior source receipt mismatch')
    if sha((ROOT/'assets/cantina/animations'/f"{gap['modelKey']}.json").read_bytes())!=gap['legacyPoseSha256']:raise ValueError('Legacy sidecar mismatch')
    s=source(gap);avatar_sha=tree_sha(s['avatar']);controller_sha=tree_sha(s['actor'].m_Controller.read_typetree())
    for field,actual in [('avatarTreeSha256',avatar_sha),('controllerTreeSha256',controller_sha)]:
        if gap[field] and gap[field]!=actual:raise ValueError(field+' changed')
    ptr,states=select_clip(s,gap);clip=ptr.read_typetree();mc=clip['m_MuscleClip'];time=0.;selection='exact original source zero'
    try:stream_values,stream_proof=exact_stream_values(clip,time)
    except ValueError:
        time=mc['m_StopTime'];stream_values,stream_proof=exact_stream_values(clip,time);selection='Original idle authored end sample: exact last authored keys/held constants; held statically, no Animator loop-wrap claim'
    data=mc['m_Clip']['data'];dense_only=dict(m_MuscleClip=dict(m_Clip=dict(data={**data,'m_StreamedClip':dict(curveCount=0,discreteCurveCount=0,data=[])})))
    cpu.bytes(cpu.ram+0x1000,bytes(0x2ff000));cpu.next=cpu.ram+0x1000;cpu.blocks.clear();cpu.goal_audits=[]
    cpu.dense_context(dense_only);dense_values=cpu.dense_sample(time);raw=stream_values+dense_values
    from roster_room_source_evidence_pose import f
    d=data['m_DenseClip'];x=f(f(time-d['m_BeginTime'])*d['m_SampleRate']);i=math.trunc(x);a=f(x-i);n=d['m_FrameCount'];width=d['m_CurveCount'];arr=d['m_SampleArray'];first=max(0,min(n-1,i));second=max(0,min(n-1,i+1));ported=[f(arr[first*width+k]+f(f(arr[second*width+k]-arr[first*width+k])*a)) for k in range(width)]+data['m_ConstantClip']['data']
    if struct.pack('<'+'f'*len(ported),*ported)!=struct.pack('<'+'f'*len(dense_values),*dense_values):raise ValueError('Original native dense/constant comparison differs')
    skins,influence,affecting,rigid=source_skins(s,basis);index,avatar_ids=resolution_index(s,influence,affecting);scalars={};direct=[];muscles=[0.]*95;slot=0;other=[]
    for binding in clip['m_ClipBindingConstant']['genericBindings']:
        width=(4 if binding['attribute']==2 else 3) if binding['typeID']==4 else 1;v=raw[slot:slot+width];slot+=width
        if binding['typeID']==95 and binding['customType']==8:
            name=names[str(binding['attribute'])];scalars[name['name']]=v[0]
            if name['muscleIndex']>=0:muscles[name['muscleIndex']]=v[0]
        elif binding['typeID']==4:
            resolved=resolve_binding(binding,v,s,index,avatar_ids,influence,affecting)
            if resolved['property']=='euler' and resolved['status']=='bound':
                from roster_room_pose_gaps_native import euler_original
                resolved['nativeEulerConversion']=euler_original(v)
            direct.append(resolved)
        else:
            target=list(index.get(binding['path'],{}).values());other.append(dict(binding=binding,value=v,property='m_Enabled' if binding['attribute']==zlib.crc32(b'm_Enabled') else None,status='bound-component' if len(target)==1 else 'unbound-original-component',sourcePath=target[0][0]['path'] if len(target)==1 else None,affectsExportedSkin=False,proof='Original component path membership checked against exact own hierarchy and Avatar; no source target when unbound'))
    if slot!=len(raw):raise ValueError('Scalar binding coverage differs')
    # Input is authoritative: every previously unresolved channel must exist
    # unchanged in this exact clip. New own-idles have separate clip identity.
    if gap['clipPathId']:
        for u in gap.get('unresolvedDirect',[]):
            match=[v for v in direct if v['pathCrc']==u['pathCrc'] and v['attribute']==u['attribute']]
            if len(match)!=1 or match[0]['value']!=u['value']:raise ValueError('Pinned unresolved channel substitution')
    vector=lambda name,width=3:{c:scalars.get(name+'.'+c,1 if c=='w' else 0) for c in 'xyzw'[:width]}
    sample=dict(body=dict(t=vector('RootT'),q=vector('RootQ',4),s=dict(x=1,y=1,z=1)),muscles=muscles,goals=[dict(t=vector(n+'T'),q=vector(n+'Q',4),s=dict(x=1,y=1,z=1)) for n in ['LeftFoot','RightFoot','LeftHand','RightHand']],direct=[v for v in direct if v['status']=='bound'],unboundDirect=[v for v in direct if v['status']!='bound'],unresolvedDirect=[],otherBindings=other)
    human=any(v>=0 for v in s['avatar']['m_Avatar']['m_Human']['data']['m_HumanBoneIndex']) and any(b['typeID']==95 and b['customType']==8 and b['attribute']>=7 for b in clip['m_ClipBindingConstant']['genericBindings'])
    bones=[]
    if human:
        cpu.bytes(cpu.ram+0x1000,bytes(0x2ff000));cpu.next=cpu.ram+0x1000;cpu.blocks.clear();cpu.goal_audits=[];cpu.context(s['avatar']['m_Avatar']);pose=cpu.frame(dict(time=time,**{k:v for k,v in sample.items() if k in ['body','muscles','goals']}),feet_ik=states[0]['feetIK']);tos=dict(s['avatar']['m_TOS'])
        for i,p in enumerate(pose['avatar']):
            if not i:continue
            crc=s['avatar']['m_Avatar']['m_AvatarSkeleton']['data']['m_ID'][i];path=tos.get(crc)
            if path is None:raise ValueError('Native output Avatar path absent')
            target=list(index.get(crc,{}).values())
            bones.append(dict(path=path,bone=path.split('/')[-1],transformPathId=target[0][0]['transformPathId'] if len(target)==1 else None,position=list(p['t'].values()),quaternion=list(p['q'].values()),scale=list(p['s'].values())))
    else:bones=sample['direct']
    channels=[dict(pathCrc=u['pathCrc'],attribute=u['attribute'],resolution=next(v for v in direct if v['pathCrc']==u['pathCrc'] and v['attribute']==u['attribute'])) for u in gap.get('unresolvedDirect',[])]
    return dict(schema='roster-room-pose-overlay/v1',definition=gap['definition'],modelKey=gap['modelKey'],modelSha256=gap['modelSha256'],legacyPoseSha256=gap['legacyPoseSha256'],priorSourceReceiptSha256=gap['sourcePoseReceiptSha256'],sourceBundleSha256=gap['sourceBundleSha256'],avatarPathId=str(s['actor'].m_Avatar.m_PathID),avatarTreeSha256=avatar_sha,controllerPathId=str(s['actor'].m_Controller.m_PathID),controllerTreeSha256=controller_sha,overrideRows=s['overrideRows'],clipPathId=str(ptr.m_PathID),clipTreeSha256=tree_sha(clip),clipName=clip['m_Name'],clipAssetsFile=ptr.read().object_reader.assets_file.name,clipSelection='same exact pinned original own clip' if gap['clipPathId'] else 'new exact own Homescreen Idle state leaf; legacy sidecar is superseded only for this source pose',sourceTime=time,presentationTime=0,sourceSampleSelection=selection,clipStart=mc['m_StartTime'],clipStop=mc['m_StopTime'],states=[{k:v for k,v in st.items() if k!='raw'} for st in states],stateConstants=[st['raw'] for st in states],clipSettings={k:v for k,v in mc.items() if k not in ['m_Clip','m_IndexArray','m_ValueArrayDelta','m_ValueArrayReferencePose'] and not isinstance(v,(dict,list))},sampling=dict(streamed=stream_proof,denseConstantMethod='Original installed BB75F0/BB78F0 offline native arithmetic, exact original dense/constant data; zero ULP vs float32 source port',denseSourceSha256=sha(canon(data['m_DenseClip']).encode()),constantSourceSha256=sha(canon(data['m_ConstantClip']).encode()),nativeDenseConstantValues=dense_values,rawScalarValues=raw),sourceSample=sample,nativeEvaluation=dict(humanoid=human,method='Original default single-state body/default-finger native prepare/IK/full Avatar remap' if human else 'Original direct local TRS',bones=bones,feetIK=states[0]['feetIK'],completeDirectBindings=True,completenessMeaning='Every exact own-target channel resolved, other generic channels proven to have no own target slot; stripped foreign authoring path strings are not reconstructed',clipDrivenFingersVerified=False if human else None,fullAnimatorParity=False),gapResolutions=channels,hierarchy=list(s['ids'].values()),hierarchySha256=sha(canon(list(s['ids'].values())).encode()),avatarSkeletonIds=sorted(avatar_ids),weightedBoneTransformIds=sorted(str(i) for i in influence),weightedAncestorTransformIds=sorted(str(i) for i in affecting),originalSkinInputs=skins,rigidAttachments=rigid,baseBasisReceiptSha256=basis['receiptSha256'],status='source-inputs-ready',remaining='Legacy skin restoration and scene/static-pose admission remain primary-owned; no full graph/loop/finger parity claim')
def recover():
    from export_cantina_mandalorian_slow_walk import SlowWalkCPU
    names=read(ROOT/'work/roster-room-source-evidence/binding-names.json');cpu=SlowWalkCPU();records={};pending={}
    for gap in inputs()['records']:
        try:
            row=recover_one(gap,cpu,names);write(OUT/'poses'/f"{gap['modelKey']}.json",row);records[gap['definition']]=dict(modelKey=gap['modelKey'],modelSha256=gap['modelSha256'],legacyPoseSha256=gap['legacyPoseSha256'],file=f"poses/{gap['modelKey']}.json",sha256=sha((OUT/'poses'/f"{gap['modelKey']}.json").read_bytes()),clipTreeSha256=row['clipTreeSha256'],avatarTreeSha256=row['avatarTreeSha256'],controllerTreeSha256=row['controllerTreeSha256'],sourceTime=row['sourceTime'],status=row['status']);print(gap['definition'],row['clipName'],row['sourceTime'],'bound',len(row['sourceSample']['direct']),'unbound',len(row['sourceSample']['unboundDirect']),flush=True)
        except Exception as e:pending[gap['definition']]=dict(modelKey=gap['modelKey'],reason=str(e));print('PENDING',gap['definition'],str(e),flush=True)
        gc.collect()
    write(OUT/'catalogue.json',dict(schema='roster-room-pose-gaps/v1',baseCommit='4958ec83079fcf0995979e5b15b799c4ec595301',inputSha256=INPUT_SHA,baseCatalogueSha256=inputs()['sourceCatalogueSha256'],records=records,pending=pending,coverage=dict(requested=43,sourceInputsReady=len(records),pending=len(pending))))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--samples',action='store_true');p.add_argument('--recover',action='store_true');args=p.parse_args()
    recover() if args.recover else sample_inspect() if args.samples else inspect()
