"""Serial original idle-cycle export. Imported actor entrypoints are never run."""
from roster_room_animated_idles_source import *
import gzip,gc,time,argparse,copy,traceback
from roster_room_pose_remaining15_native import NativePipeline

def mapping(s,basis,doc):
    parents,world=node_worlds(doc);N=np.array(basis['exportNormalizationMatrix']).reshape(4,4,order='F');M=np.array(basis['nativeRootWorldMatrix']).reshape(4,4,order='F');rows=[]
    def path(i):
        n=doc['nodes'][i];name=n.get('extras',{}).get('nativeBoneName',n['name']);return path(parents[i])+'/'+name if i in parents else name
    for i,n in enumerate(doc['nodes']):
        if 'nativeBoneName' not in n.get('extras',{}):continue
        matches=[(tid,r) for tid,r in s['ids'].items() if r['bone']==n['extras']['nativeBoneName'] and np.max(np.abs(N@np.linalg.inv(M)@s['world'](tid)-world(i)))<1e-7]
        if len(matches)>1:matches=[(tid,r) for tid,r in matches if s['ids'][s['root']]['bone']+('/'+r['path'] if r['path'] else '')==path(i)]
        if len(matches)!=1:raise ValueError('Ambiguous original export node '+str(i)+' '+n['name'])
        tid,r=matches[0];rows.append(dict(nodeIndex=i,transformPathId=str(tid),sourcePath=r['path'],bone=r['bone']))
    return rows

def skin_fixture(s,basis,doc,access,bindings,skins,rigid):
    """Independent source vertices and actual weighted-unbaked exported vertices."""
    N=np.array(basis['exportNormalizationMatrix']).reshape(4,4,order='F');M=np.array(basis['nativeRootWorldMatrix']).reshape(4,4,order='F');C=np.diag([1,1,-1,1])@M@np.linalg.inv(N);by_node={x['nodeIndex']:int(x['transformPathId']) for x in bindings};parts=[];restoration=[]
    skinmap={r['renderer']:r for r in skins};renderers={str(o.path_id):o.read() for o in s['objects'] if o.type.name=='SkinnedMeshRenderer'}
    for i,node in enumerate(doc['nodes']):
        if 'mesh' not in node:continue
        if 'skin' not in node:raise ValueError('Unproven non-skinned attachment '+node['name'])
        skin=doc['skins'][node['skin']];p=doc['meshes'][node['mesh']]['primitives'][0];pg=access(p['attributes']['POSITION']);j=access(p['attributes']['JOINTS_0']).astype(int);w=access(p['attributes']['WEIGHTS_0']);ids=[by_node[n] for n in skin['joints']];meta=skinmap.get(node['name'])
        if meta:
            byid={int(b['transformPathId']):b for b in meta['bones']};B=np.array([np.array(byid[t]['originalBindMatrix']).reshape(4,4,order='F') for t in ids]);R=np.array([np.array(byid[t]['referenceActorMatrix']).reshape(4,4,order='F') for t in ids]);K=((R@B)[j]*w[:,:,None,None]).sum(1);baked=(np.linalg.inv(N)@np.column_stack([pg,np.ones(len(pg))]).T).T;raw=np.linalg.solve(K[:,:3,:3],(baked[:,:3]-K[:,:3,3])[:,:,None])[:,:,0]
            sr=renderers[meta['rendererPathId']];mesh=sr.m_Mesh.read();original,_,_,_,handler=source.mesh_arrays(mesh);sj=np.asarray(handler.m_BoneIndices,dtype=int).reshape(len(original),-1);sw=np.asarray(handler.m_BoneWeights,dtype=float).reshape(len(original),-1);sid=[p.m_PathID for p in sr.m_Bones];SB=np.array([source.matrix4(x) for x in mesh.m_BindPose]);raw_error=float(np.max(np.abs(raw-original)))
            if raw_error>3e-5:raise ValueError('Weighted source unbake differs '+node['name']+' '+str(raw_error))
            parts.append(dict(name=node['name'],ids=ids,j=j,w=w,vertices=np.column_stack([raw,np.ones(len(raw))]),B=B,sid=sid,sj=sj,sw=sw,original=np.column_stack([original,np.ones(len(original))]),SB=SB))
            restoration.append(dict(nodeIndex=i,renderer=node['name'],kind='weighted-original',rawPositionMaxError=raw_error,originalPositionsSha256=meta['originalPositionsSha256']))
        else:
            match=[x for x in rigid if x['renderer']==node['name'] and len(ids)==1 and int(x['transformPathId'])==ids[0]]
            if len(match)!=1:raise ValueError('Unproved rigid attachment '+node['name'])
            tid=ids[0];native=(C@np.column_stack([pg,np.ones(len(pg))]).T).T;local=(np.linalg.inv(np.diag([1,1,-1,1])@s['world'](tid))@native.T).T
            parts.append(dict(name=node['name'],rigid=tid,local=local));restoration.append(dict(nodeIndex=i,renderer=node['name'],kind='original-rigid',transformPathId=str(tid)))
    def evaluate(locals):
        worlds={}
        def world(tid):
            if tid not in worlds:
                pid=s['trs'][tid].m_Father.m_PathID;worlds[tid]=(world(pid) if pid in locals else np.eye(4))@locals[tid]
            return worlds[tid]
        allv=[];error=0
        for p in parts:
            if 'rigid' in p:v=(world(p['rigid'])@p['local'].T).T[:,:3]
            else:
                G=np.array([world(t) for t in p['ids']]);S=np.array([world(t) for t in p['sid']]);v=np.einsum('nwij,nj,nw->ni',(G@p['B'])[p['j']],p['vertices'],p['w'])[:,:3];expected=np.einsum('nwij,nj,nw->ni',(S@p['SB'])[p['sj']],p['original'],p['sw'])[:,:3];error=max(error,float(np.max(np.abs(v-expected))))
            allv.append(v)
        v=np.concatenate(allv);return v,error
    return evaluate,restoration

def export_one(key,basis,prior,scalar_cpu,body_cpu,pipeline,names):
    gap={**prior,'modelKey':key,'modelSha256':basis['modelSha256'],'sourceBundleSha256':basis['sourceBundleSha256']};gap.setdefault('clipPathId',None);gap.setdefault('clipTreeSha256',None)
    s=source.source(gap);ptr,states=source.select_clip(s,gap);clip=ptr.read_typetree();mc=clip['m_MuscleClip'];start,stop=mc['m_StartTime'],mc['m_StopTime'];rate=clip['m_SampleRate']
    if not 0<stop-start<=60 or not 1<=rate<=120:raise ValueError('Unsupported source duration/rate')
    if key=='captainrex':raise ValueError('CAPTAINREX helmet original GPU weights/attachment dynamic restoration not proven')
    for o in s['objects']:
        if o.type.name!='SkinnedMeshRenderer':continue
        rr=o.read();name=rr.m_GameObject.read().m_Name
        if name not in {r['name'] for r in basis['renderers']}:continue
        mesh=rr.m_Mesh.read();pos,_,_,_,handler=source.mesh_arrays(mesh)
        if handler.m_BoneWeights is None:raise ValueError(f'Original GPU weights unavailable: renderer={name}, rendererPathId={o.path_id}, meshPathId={rr.m_Mesh.m_PathID}, vertices={len(pos)}; no dynamic attachment restoration admitted')
    skins,influence,affecting,rigid=source.source_skins(s,basis);index,avatar_ids=source.resolution_index(s,influence,affecting);streams=stream_channels(clip);bindings=clip['m_ClipBindingConstant']['genericBindings'];resolved=[];slot=0;human=False;component_channels=[]
    for b in bindings:
        width=(4 if b['attribute']==2 else 3) if b['typeID']==4 else 1
        if b['typeID']==4:
            row=source.resolve_binding(b,[],s,index,avatar_ids,influence,affecting);resolved.append(dict(binding=b,slot=slot,width=width,**row))
        elif b['typeID']==95 and b['customType']==8:
            if str(b['attribute']) not in names:raise ValueError('Unknown own Human binding '+str(b['attribute']))
            human=human or names[str(b['attribute'])]['muscleIndex']>=0
        else:
            if b['path'] in index:
                matches=list(index[b['path']].values())
                if len(matches)!=1 or b['typeID']!=25 or b['attribute']!=source.zlib.crc32(b'm_Enabled'):raise ValueError('Own component curve unsupported '+str(b))
                tid=int(matches[0][0]['transformPathId']);go=s['trs'][tid].m_GameObject.m_PathID;targets=[o for o in s['objects'] if o.type.name in ['SkinnedMeshRenderer','MeshRenderer'] and o.read().m_GameObject.m_PathID==go]
                if len(targets)!=1:raise ValueError('Renderer enabled curve source instance ambiguous')
                rr=targets[0];component_channels.append(dict(slot=slot,sourceTransformId=str(tid),sourceRendererId=str(rr.path_id),renderer=rr.read().m_GameObject.read().m_Name,sourceClass=rr.type.name,property='m_Enabled',pathCrc=b['path'],attributeCrc=b['attribute']));slot+=width;continue
            resolved.append(dict(binding=b,slot=slot,width=width,status='unbound-original-component',transformPathId=None))
        slot+=width
    raw=scalar_sample(clip,streams,start)
    if len(raw)!=slot:raise ValueError('Incomplete scalar coverage')
    scalar_cpu.reset_context();scalar_cpu.scalar_context(clip);scalar_proof=[]
    for t in [start,start+(stop-start)*.137,start+(stop-start)*.511,stop]:
        native=scalar_cpu.dense_sample(f(t));ported=scalar_sample(clip,streams,f(t))
        if struct.pack('<'+'f'*len(native),*native)!=struct.pack('<'+'f'*len(ported),*ported):raise ValueError('Original full scalar sampler differs at '+str(t))
        scalar_proof.append(dict(sourceTime=f(t),sha256=sha(struct.pack('<'+'f'*len(native),*native)),scalars=len(native)))
    if human:
        body_cpu.reset_context();body_cpu.context(s['avatar']['m_Avatar'])
    rawglb,doc,access=glb(ACTOR/'assets/cantina/avatars'/f'{key}.glb');exportbindings=mapping(s,basis,doc);evaluate,restoration=skin_fixture(s,basis,doc,access,exportbindings,skins,rigid)
    rest={tid:dict(position=[getattr(t.m_LocalPosition,k) for k in 'xyz'],quaternion=[getattr(t.m_LocalRotation,k) for k in 'xyzw'],scale=[getattr(t.m_LocalScale,k) for k in 'xyz']) for tid,t in s['trs'].items() if tid in s['ids']};restmat={tid:np.array(r['localMatrix']).reshape(4,4,order='F') for tid,r in s['ids'].items()};tos=dict(s['avatar']['m_TOS']);aids=s['avatar']['m_Avatar']['m_AvatarSkeleton']['data']['m_ID'];frame_count=math.ceil((stop-start)*rate)+1;times=[f(min(stop,start+i/rate)) for i in range(frame_count)];matrix_frames=[];goldens=[];first_vertices=None;maxmotion=0;maxerror=0;bounds_min=np.full(3,np.inf);bounds_max=-bounds_min;unexported=set();probe_indices=None
    component_frames=[]
    for fi,t in enumerate(times):
        values=scalar_sample(clip,streams,t);props=copy.deepcopy(rest);scalars={};muscles=[0.]*95;at=0
        for b in bindings:
            width=(4 if b['attribute']==2 else 3) if b['typeID']==4 else 1;v=values[at:at+width];at+=width
            if b['typeID']==95 and b['customType']==8:
                n=names[str(b['attribute'])];scalars[n['name']]=v[0]
                if n['muscleIndex']>=0:muscles[n['muscleIndex']]=v[0]
        def vec(n,width=3):return {c:scalars.get(n+'.'+c,1 if c=='w' else 0) for c in 'xyzw'[:width]}
        changed=set()
        if human:
            pose=body_cpu.frame(dict(time=t,body=dict(t=vec('RootT'),q=vec('RootQ',4),s=dict(x=1,y=1,z=1)),muscles=muscles,goals=[dict(t=vec(n+'T'),q=vec(n+'Q',4),s=dict(x=1,y=1,z=1)) for n in ['LeftFoot','RightFoot','LeftHand','RightHand']]),feet_ik=states[0]['feetIK'],dt=1/rate)
            for i,p in enumerate(pose['avatar']):
                if i==0:continue
                target=list(index.get(aids[i],{}).values())
                if len(target)!=1:
                    if target:raise ValueError('Ambiguous own Avatar output')
                    unexported.add(str(aids[i]));continue
                tid=int(target[0][0]['transformPathId']);props[tid]=dict(position=list(p['t'].values()),quaternion=list(p['q'].values()),scale=list(p['s'].values()));changed.add(tid)
        for r in resolved:
            if r['status']!='bound':continue
            tid=int(r['transformPathId']);v=values[r['slot']:r['slot']+r['width']]
            if r['property']=='euler':props[tid]['quaternion']=pipeline.euler(v)['quaternion']
            else:props[tid][r['property']]=v
            changed.add(tid)
        matrices={tid:matrix_port(props[tid]['position'],normalization_port(props[tid]['quaternion'],pipeline.epsilon),props[tid]['scale'],pipeline.constants) for tid in changed}
        values_enabled=[values[c['slot']] for c in component_channels]
        if any(v not in [0.,1.] for v in values_enabled):raise ValueError('Nonboolean original renderer enabled sample')
        component_frames.append([bool(v) for v in values_enabled])
        # Save raw native columns; never decompose, slerp, or blend these matrices.
        matrix_frames.append(matrices)
        if fi in {0,frame_count//4,frame_count//2,3*frame_count//4,frame_count-1}:
            local={**restmat,**{tid:np.array(m).reshape(4,4,order='F') for tid,m in matrices.items()}};v,e=evaluate(local);maxerror=max(maxerror,e);bounds_min=np.minimum(bounds_min,v.min(0));bounds_max=np.maximum(bounds_max,v.max(0))
            if first_vertices is None:first_vertices=v;probe_indices=np.unique(np.linspace(0,len(v)-1,64,dtype=int))
            motion=float(np.max(np.linalg.norm(v-first_vertices,axis=1)));maxmotion=max(maxmotion,motion);goldens.append(dict(frame=fi,time=t,maxWeightedReplayError=e,maxVertexDisplacementFromStart=motion,probeVertices=v[probe_indices].tolist(),bounds=dict(min=v.min(0).tolist(),max=v.max(0).tolist())))
    if component_channels:
        for c in component_channels:
            matches=[r for r in restoration if r['renderer']==c['renderer']]
            if len(matches)!=1:raise ValueError('Renderer enabled target has no unique exported renderer')
            c['exportNodeIndex']=matches[0]['nodeIndex']
        dump(OUT/'renderer-states'/f'{key}.json',dict(channels=component_channels,frames=component_frames,source='Original Renderer.m_Enabled class25 CRC-bound to own source GameObject and unique actual renderer; exact boolean sampled scalar, no visibility guessed'))
    if maxerror>5e-5:raise ValueError('Source weighted replay differs '+str(maxerror))
    if maxmotion<1e-6:raise ValueError('Full own clip has no proven weighted vertex movement')
    ids=sorted(matrix_frames[0]);array=np.array([[frame[tid] for tid in ids] for frame in matrix_frames],dtype='<f4');flat=array.reshape(frame_count,-1);constant=np.all(flat==flat[0],axis=0);variable=np.where(~constant)[0];data=flat[:,variable].astype('<f4').tobytes();compressed=gzip.compress(data,compresslevel=9,mtime=0);file=OUT/'cycles'/f'{key}.f32.gz';file.parent.mkdir(parents=True,exist_ok=True);file.write_bytes(compressed)
    prior_path=ACTOR/'assets/roster-room-source-evidence/poses'/f'{key}.json';variant=dict(modelSha256=basis['modelSha256'],skinMode='parent-weighted-original-restored',receiptSha256=basis['receiptSha256'],priorSourcePoseSha256=sha(prior_path.read_bytes()))
    return dict(schema='roster-native-idle-cycle/1',modelKey=key,definitions=basis['definitions'],status='source-cycle-ready',variants=[variant],modelSha256=basis['modelSha256'],sourceBundleSha256=basis['sourceBundleSha256'],sourceAssetsFile=s['file'],avatarPathId=str(s['actor'].m_Avatar.m_PathID),avatarTreeSha256=tree_sha(s['avatar']),controllerPathId=str(s['actor'].m_Controller.m_PathID),controllerTreeSha256=tree_sha(s['actor'].m_Controller.read_typetree()),clipPathId=str(ptr.m_PathID),clipTreeSha256=tree_sha(clip),clipName=clip['m_Name'],states=[{k:v for k,v in st.items() if k!='raw'} for st in states],overrideRows=s['overrideRows'],clipSettings={k:v for k,v in mc.items() if not isinstance(v,(dict,list))},sourceTime=dict(start=start,stop=stop,duration=stop-start,rate=rate,frames=frame_count,loop=bool(mc.get('m_LoopTime')),evaluation='left sample hold at original sample grid; app playback policy, no interpolated matrices',loopBlendApplied=False),humanoid=human,sourceTransformIds=[str(tid) for tid in ids],restLocalMatrices={str(tid):r['localMatrix'] for tid,r in s['ids'].items()},hierarchy=list(s['ids'].values()),exportNodeBindings=exportbindings,originalSkinInputs=skins,rigidAttachments=rigid,skinRestorationProof=restoration,nativeScalarProof=scalar_proof,unboundChannels=[r for r in resolved if r['status']!='bound'],unexportedAvatarOutputIds=sorted(unexported),basis=dict(rootTransformId=str(s['root']),nativeRootWorldMatrix=basis['nativeRootWorldMatrix'],exportNormalizationMatrix=basis['exportNormalizationMatrix'],prefix='Parent N * inverse(M), single reflection; extension never applies either',nativeActorScale=basis['nativeActorScale']),matrices=dict(file=f'cycles/{key}.f32.gz',sha256=sha(compressed),rawSha256=sha(data),compressedBytes=len(compressed),rawBytes=len(data),columns=len(ids)*16,constantValues=flat[0].tolist(),variableColumns=variable.tolist(),order='frame-major variable-column little-endian float32; native column-major matrices'),proof=dict(maxWeightedReplayError=maxerror,maxVertexDisplacement=maxmotion,probeVertexIndices=probe_indices.tolist(),samples=goldens,bounds=dict(min=bounds_min.tolist(),max=bounds_max.tolist())),limitations=['Single own source idle cycle, not full Animator FSM/transitions','Original full 95 input muscles retained in source; native body/default-finger subset only; clip-driven finger pack not certified' if human else 'Direct Generic channels only; no Humanoid retarget','Native loop-pose correction/blend and dynamic IK globals not reproduced; wrap is parent/application policy','Bounds are five sampled source poses, not swept collision bounds'])

def main():
    p=argparse.ArgumentParser();p.add_argument('--keys',nargs='*');p.add_argument('--resume',action='store_true');p.add_argument('--retry-pending',action='store_true');args=p.parse_args();base=read(ACTOR/'assets/roster-room-source-evidence/catalogue.json');over=read(ACTOR/'assets/roster-room-pose-gaps/catalogue.json');oldrows={}
    for relative,expected in [('assets/roster-room-source-evidence/catalogue.json','c7f9ea4ed5ed319060a8465d3cfd3eb75f8dea3f84382470d545c448a99e87d0'),('assets/roster-room-pose-gaps/catalogue.json','5cbef08c8aff04a27dc0fa26e238010d0f203a38dd09669a47c860e999f99a2d'),('assets/roster-room-pose-remaining15/catalogue.json','946754a178ed34582faa8a950379877c7ff8f086fbfcbc07955f574f7d33b60a')]:
        if sha((ACTOR/relative).read_bytes())!=expected:raise ValueError('Pinned input catalogue differs '+relative)
    for row in over['records'].values():oldrows[row['modelKey']]=read(ACTOR/'assets/roster-room-pose-gaps'/row['file'])
    names=read(ACTOR/'work/roster-room-source-evidence/binding-names.json');cpu=FullSourceCPU();body=FullSourceCPU();pipeline=NativePipeline();records={};begin=time.perf_counter()
    for key,basis in sorted(base['models'].items()):
        if args.keys and key not in args.keys:continue
        path=OUT/'models'/f'{key}.json'
        reuse=args.resume and path.exists() and not (args.retry_pending and read(path)['status']=='pending')
        if reuse:row=read(path)
        else:
            try:row=export_one(key,basis,oldrows.get(key) or read(ACTOR/'assets/roster-room-source-evidence/poses'/f'{key}.json'),cpu,body,pipeline,names)
            except Exception as e:
                previous=oldrows.get(key) or read(ACTOR/'assets/roster-room-source-evidence/poses'/f'{key}.json');row=dict(modelKey=key,definitions=basis['definitions'],modelSha256=basis['modelSha256'],sourceBundleSha256=basis['sourceBundleSha256'],status='pending',reason=type(e).__name__+': '+str(e),priorSourceIdentities={k:previous.get(k) for k in ['avatarPathId','avatarTreeSha256','controllerPathId','controllerTreeSha256','clipPathId','clipTreeSha256','clipName']},priorSourceFile=f'assets/roster-room-source-evidence/poses/{key}.json',priorSourceSha256=sha((ACTOR/'assets/roster-room-source-evidence/poses'/f'{key}.json').read_bytes()));traceback.print_exc(limit=3)
            dump(path,row)
        records[key]=dict(status=row['status'],file=f'models/{key}.json',sha256=sha(path.read_bytes()),modelSha256=basis['modelSha256'],definitions=basis['definitions'],**({'reason':row['reason']} if 'reason' in row else {}));print(key,row['status'],row.get('reason',row.get('clipName')),flush=True);gc.collect()
    dump(OUT/'catalogue.json',dict(schema='roster-native-idles/1',baseCommit=BASE,sourceCommit=PIN,sourceCatalogueSha256=sha((ACTOR/'assets/roster-room-source-evidence/catalogue.json').read_bytes()),importPins=IMPORT_PINS,models=records,coverage=dict(requested=len(records),ready=sum(r['status']=='source-cycle-ready' for r in records.values()),pending=sum(r['status']=='pending' for r in records.values())),seconds=time.perf_counter()-begin))
if __name__=='__main__':main()
