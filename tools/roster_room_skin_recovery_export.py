"""Recover all exact 35 index-only cases, native receipts and own idle cycles."""
from roster_room_skin_recovery_native import *
import inspect,gzip,gc,copy,traceback,subprocess
import roster_room_animated_idles_export as old
from roster_room_pose_remaining15_native import NativePipeline

ORIGINAL_ARRAYS=source.mesh_arrays
def recovered_arrays(mesh):
 result=ORIGINAL_ARRAYS(mesh);h=result[-1]
 if h.m_BoneWeights is None:
  j,w,_,_=decode_single_index(mesh.object_reader.read_typetree());h.m_BoneIndices=j.tolist();h.m_BoneWeights=w.tolist()
 return result

def fixture(s,basis,doc,access,bindings,skins,rigid):
 """Actual parent-restored weighted body + newly installed original index-only skins."""
 N=np.array(basis['exportNormalizationMatrix']).reshape(4,4,order='F');M=np.array(basis['nativeRootWorldMatrix']).reshape(4,4,order='F');F=np.diag([1.,1.,-1.,1.]);C=F@M@np.linalg.inv(N);by_node={x['nodeIndex']:int(x['transformPathId']) for x in bindings};parts=[];restoration=[];source_renderers={o.read().m_GameObject.read().m_Name:o for o in s['objects'] if o.type.name=='SkinnedMeshRenderer'}
 for ni,node in enumerate(doc['nodes']):
  if 'mesh' not in node:continue
  p=doc['meshes'][node['mesh']]['primitives'][0];pg=access(p['attributes']['POSITION']);src=source_renderers.get(node['name']);original=None
  if src is not None:
   rr=src.read();mesh=rr.m_Mesh.read();original,_,_,_,h=recovered_arrays(mesh);sj=np.asarray(h.m_BoneIndices,dtype=int);sw=np.asarray(h.m_BoneWeights,dtype=float);sid=[p.m_PathID for p in rr.m_Bones];SB=np.array([source.matrix4(b) for b in mesh.m_BindPose]);missing=ORIGINAL_ARRAYS(mesh)[-1].m_BoneWeights is None
   if missing:
    raw=original.astype(float);ids=sid;j=sj;w=sw;B=SB;raw_error=0.
   else:
    skin=doc['skins'][node['skin']];j=access(p['attributes']['JOINTS_0']).astype(int);w=access(p['attributes']['WEIGHTS_0']);ids=[by_node[n] for n in skin['joints']];byid={tid:i for i,tid in enumerate(sid)};B=np.array([SB[byid[t]] for t in ids]);R=np.array([np.linalg.inv(M)@s['world'](t) for t in ids]);K=((R@B)[j]*w[:,:,None,None]).sum(1);baked=(np.linalg.inv(N)@np.column_stack([pg,np.ones(len(pg))]).T).T;raw=np.linalg.solve(K[:,:3,:3],(baked[:,:3]-K[:,:3,3])[:,:,None])[:,:,0];raw_error=float(np.max(np.abs(raw-original)))
    if raw_error>3e-5:raise ValueError('Original weighted body restoration differs '+node['name'])
   parts.append(dict(name=node['name'],ids=ids,j=j,w=w,raw=np.column_stack([raw,np.ones(len(raw))]),B=B,sid=sid,sj=sj,sw=sw,original=np.column_stack([original,np.ones(len(original))]),SB=SB,recovered=missing,pinnedStatic=(np.linalg.inv(F)@C@np.column_stack([pg,np.ones(len(pg))]).T).T[:,:3]))
   restoration.append(dict(nodeIndex=ni,renderer=node['name'],rendererPathId=str(src.path_id),kind='recovered-original-single-index' if missing else 'weighted-original',rawPositionMaxError=raw_error))
  else:
   jointids=[by_node[n] for n in doc['skins'][node['skin']]['joints']] if 'skin' in node else []
   match=[r for r in rigid if r['renderer']==node['name'] and jointids==[int(r['transformPathId'])]]
   if len(match)!=1:raise ValueError('Original rigid attachment missing '+node['name'])
   tid=int(match[0]['transformPathId']);native=(C@np.column_stack([pg,np.ones(len(pg))]).T).T;local=(np.linalg.inv(F@s['world'](tid))@native.T).T
   go=s['trs'][tid].m_GameObject.read();filters=[p.read() for p in go.m_Components if type(p.read()).__name__=='MeshFilter']
   if len(filters)!=1:raise ValueError('Exact native rigid MeshFilter missing')
   raw=ORIGINAL_ARRAYS(filters[0].m_Mesh.read())[0]
   if raw.shape!=local[:,:3].shape or np.max(np.abs(raw-local[:,:3]))>3e-5:raise ValueError('Rigid native MeshFilter geometry does not match pinned mesh')
   parts.append(dict(name=node['name'],rigid=tid,local=np.column_stack([raw,np.ones(len(raw))])));restoration.append(dict(nodeIndex=ni,renderer=node['name'],kind='original-rigid',transformPathId=str(tid),rendererPathId=match[0]['rendererPathId'],meshPathId=str(filters[0].m_Mesh.m_PathID),rawSourcePositionSha256=sha(raw.astype('<f4').tobytes())))
 evaluations=[]
 def evaluate(locals):
  worlds={}
  def world(tid):
   if tid not in worlds:
    pid=s['trs'][tid].m_Father.m_PathID;worlds[tid]=(world(pid) if pid in locals else np.eye(4))@locals[tid]
   return worlds[tid]
  allv=[];error=0;details=[]
  for p in parts:
   if 'rigid' in p:v=(world(p['rigid'])@p['local'].T).T[:,:3]
   else:
    G=np.array([world(t) for t in p['ids']]);S=np.array([world(t) for t in p['sid']]);expected=np.einsum('nwij,nj,nw->ni',(S@p['SB'])[p['sj']],p['original'],p['sw'])[:,:3]
    # Independently simulate parent prefix + restored source N vertices / B*inverse(N).
    vertices=(N@p['raw'].T).T.astype('<f4');prefix=N@np.linalg.inv(M);gltf=np.array([prefix@world(t) for t in p['ids']]);inverses=p['B']@np.linalg.inv(N);installed=np.einsum('nwij,nj,nw->ni',(gltf@inverses)[p['j']],vertices,p['w']);v=(np.linalg.inv(F)@C@installed.T).T[:,:3];e=float(np.max(np.abs(v-expected)));error=max(error,e)
    if p['recovered']:details.append(dict(renderer=p['name'],maxInstalledVsOriginalError=e,maxDeltaFromPinnedStatic=float(np.max(np.linalg.norm(v-p['pinnedStatic'],axis=1))),bounds=dict(min=v.min(0).tolist(),max=v.max(0).tolist()),probeVertices=v[np.unique(np.linspace(0,len(v)-1,16,dtype=int))].tolist(),originalNativeProbeVertices=expected[np.unique(np.linspace(0,len(v)-1,16,dtype=int))].tolist()))
   allv.append(v)
  evaluations.append(details);return np.concatenate(allv),error
 old._recovery_evaluations=evaluations;old._recovery_evaluate=evaluate
 return evaluate,restoration

def source_locals(s,clip,states,time,body,pipeline,names):
 values=scalar_sample(clip,stream_channels(clip),time);skins,influence,affecting,rigid=source.source_skins(s,old._basis);index,aids=source.resolution_index(s,influence,affecting);props={tid:dict(position=[getattr(t.m_LocalPosition,k) for k in 'xyz'],quaternion=[getattr(t.m_LocalRotation,k) for k in 'xyzw'],scale=[getattr(t.m_LocalScale,k) for k in 'xyz']) for tid,t in s['trs'].items() if tid in s['ids']};slot=0;scalars={};muscles=[0.]*95;direct=[];human=False
 changed=set()
 for b in clip['m_ClipBindingConstant']['genericBindings']:
  width=(4 if b['attribute']==2 else 3) if b['typeID']==4 else 1;v=values[slot:slot+width];slot+=width
  if b['typeID']==95 and b['customType']==8:
   info=names[str(b['attribute'])];scalars[info['name']]=v[0]
   if info['muscleIndex']>=0:muscles[info['muscleIndex']]=v[0];human=True
  elif b['typeID']==4:direct.append(source.resolve_binding(b,v,s,index,aids,influence,affecting))
 def vec(n,width=3):return {c:scalars.get(n+'.'+c,1 if c=='w' else 0) for c in 'xyzw'[:width]}
 if human:
  body.reset_context();body.context(s['avatar']['m_Avatar']);pose=body.frame(dict(time=time,body=dict(t=vec('RootT'),q=vec('RootQ',4),s=dict(x=1,y=1,z=1)),muscles=muscles,goals=[dict(t=vec(n+'T'),q=vec(n+'Q',4),s=dict(x=1,y=1,z=1)) for n in ['LeftFoot','RightFoot','LeftHand','RightHand']]),feet_ik=states[0]['feetIK'],dt=1/clip['m_SampleRate']);ids=s['avatar']['m_Avatar']['m_AvatarSkeleton']['data']['m_ID']
  for i,p in enumerate(pose['avatar']):
   matches=list(index.get(ids[i],{}).values())
   if i and len(matches)==1:
    tid=int(matches[0][0]['transformPathId']);props[tid]=dict(position=list(p['t'].values()),quaternion=list(p['q'].values()),scale=list(p['s'].values()));changed.add(tid)
 for r in direct:
  if r['status']=='bound':
   tid=int(r['transformPathId']);props[tid]['quaternion' if r['property']=='euler' else r['property']]=pipeline.euler(r['value'])['quaternion'] if r['property']=='euler' else r['value'];changed.add(tid)
 result={tid:np.array(row['localMatrix']).reshape(4,4,order='F') for tid,row in s['ids'].items()}
 for tid in changed:
  p=props[tid];result[tid]=np.array(matrix_port(p['position'],normalization_port(p['quaternion'],pipeline.epsilon),p['scale'],pipeline.constants)).reshape(4,4,order='F')
 return result

def main():
 # Adapt the explicit skin admission/fixture/source-renderer boundaries in memory.
 text=inspect.getsource(old.export_one);pinned=subprocess.check_output(['git','show',BASE+':tools/roster_room_animated_idles_export.py'])
 if (ROOT/'tools/roster_room_animated_idles_export.py').read_bytes().replace(b'\r\n',b'\n')!=pinned.replace(b'\r\n',b'\n'):raise ValueError('Pinned cycle helper differs')
 reject="    if key=='captainrex':raise ValueError('CAPTAINREX helmet original GPU weights/attachment dynamic restoration not proven')\n"
 if text.count(reject)!=1:raise ValueError('Pinned CAPTAINREX boundary changed')
 renderer_match="matches=[r for r in restoration if r['renderer']==c['renderer']]"
 if text.count(renderer_match)!=1:raise ValueError('Pinned renderer source binding boundary changed')
 text=text.replace(reject,'').replace(renderer_match,"matches=[r for r in restoration if r.get('rendererPathId')==c['sourceRendererId']]");old.OUT=OUT;old.dump=dump;old.skin_fixture=fixture;source.mesh_arrays=recovered_arrays;exec(compile(text,'pinned-5a-export-one-with-proven-skin-overlay','exec'),old.__dict__)
 wanted=set(sys.argv[1:])
 if wanted-set(scope()):raise ValueError('Outside exact 35-case scope')
 cpu=OriginalSingleWeightCPU();scalar=FullSourceCPU();body=FullSourceCPU();pipeline=NativePipeline();names=read(ACTOR/'work/roster-room-source-evidence/binding-names.json');records=read(OUT/'catalogue.json')['models'] if wanted else {};dump(OUT/'source/native-branch.json',proof())
 for key,blocked in scope().items():
  if wanted and key not in wanted:continue
  s,basis,prior=own_source(key);old._basis=basis;_,doc,access=glb(ACTOR/'assets/cantina/avatars'/f'{key}.glb');bindings=old.mapping(s,basis,doc);nodeids={x['transformPathId'] for x in bindings};skins=[];additional={}
  for o in s['objects']:
   if o.type.name!='SkinnedMeshRenderer':continue
   rr=o.read();name=rr.m_GameObject.read().m_Name
   if name not in {r['name'] for r in basis['renderers']}:continue
   mesh=rr.m_Mesh.read();original=ORIGINAL_ARRAYS(mesh)
   if original[-1].m_BoneWeights is not None:continue
   t=rr.m_Mesh.read_typetree();j,w,streams,indexreceipt=decode_single_index(t);native=cpu.decode(t);pos,norm=original[:2];bones=[]
   for i,(p,bp) in enumerate(zip(rr.m_Bones,mesh.m_BindPose)):
    tid=p.m_PathID
    if i in set(j.reshape(-1)):
     while str(tid) not in nodeids:
      if tid not in s['ids']:raise ValueError('Positive original bone outside own proven hierarchy '+key+' '+str(tid))
      additional[str(tid)]=s['ids'][tid];tid=int(s['ids'][tid]['parentTransformPathId'])
    bones.append(dict(index=i,transformPathId=str(p.m_PathID),sourcePath=s['ids'].get(p.m_PathID,{}).get('path'),originalBindMatrix=source.mat(source.matrix4(bp)),positiveVertices=int(np.count_nonzero(j==i))))
   targets=[i for i,n in enumerate(doc['nodes']) if 'mesh' in n and n['name']==name]
   if len(targets)!=1:raise ValueError('Recovered renderer export node ambiguous')
   binary=pos.astype('<f4').tobytes()+norm.astype('<f4').tobytes()+j.astype('<u4').tobytes();packed=gzip.compress(binary,compresslevel=9,mtime=0);relative=f'skins/{key}/{o.path_id}.bin.gz';p=OUT/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(packed)
   skins.append(dict(sourceKind='dynamicWeightedSkin',renderer=name,rendererPathId=str(o.path_id),rendererTreeSha256=tree_sha(o.read_typetree()),meshPathId=str(rr.m_Mesh.m_PathID),meshTreeSha256=tree_sha(t),rawMeshSha256=sha(mesh.object_reader.get_raw_data()),exportNodeIndex=targets[0],vertices=len(pos),bones=bones,channels=t['m_VertexData']['m_Channels'],streams=streams,indexReceipt=indexreceipt,nativeProof=native,file=relative,sha256=sha(packed),rawSha256=sha(binary),layout=dict(positions=dict(offset=0,count=len(pos)*3,type='f32'),normals=dict(offset=len(pos)*12,count=len(pos)*3,type='f32'),boneIndices=dict(offset=len(pos)*24,count=len(pos),type='u32'),weight='native implicit 1.0, one source index per vertex'),originalPositionsSha256=sha(pos.astype('<f4').tobytes()),originalNormalsSha256=sha(norm.astype('<f4').tobytes()),priorExportKind='SkinnedMesh' if 'skin' in doc['nodes'][targets[0]] else 'Mesh without GPU weights',priorExportPositionSha256=sha(access(doc['meshes'][doc['nodes'][targets[0]]['mesh']]['primitives'][0]['attributes']['POSITION']).astype('<f4').tobytes())))
  receipt=dict(schema='roster-native-recovered-skin/1',modelKey=key,modelSha256=basis['modelSha256'],sourceBundleSha256=basis['sourceBundleSha256'],sourceAssetsFile=s['file'],sourceRootPathId=str(s['root']),avatarTreeSha256=tree_sha(s['avatar']),controllerTreeSha256=tree_sha(s['actor'].m_Controller.read_typetree()),priorIdleReceiptSha256=sha((ROOT/'assets/roster-room-animated-idles/models'/f'{key}.json').read_bytes()),baseBasisReceiptSha256=basis['receiptSha256'],exportNodeBindings=bindings,sourceSkinInputs=skins,sourceSpace='Original Unity prefab-local mesh vertices/normals; original bone index table and bind poses, no normalization/reflection baked',basis=dict(N=basis['exportNormalizationMatrix'],M=basis['nativeRootWorldMatrix']),status='original-skin-recovered')
  receipt['additionalSourceTransforms']=list(additional.values());ptr,selected=source.select_clip(s,prior);receipt.update(clipPathId=str(ptr.m_PathID),clipTreeSha256=tree_sha(ptr.read_typetree()),clipName=ptr.read().m_Name,states=[{k:v for k,v in st.items() if k!='raw'} for st in selected])
  try:
   row=old.export_one(key,basis,prior,scalar,body,pipeline,names);cycleproof=copy.deepcopy(old._recovery_evaluations);ptr,states=source.select_clip(s,prior);clip=ptr.read_typetree();held=[]
   rendererstates=OUT/'renderer-states'/f'{key}.json'
   if rendererstates.exists():row['sourceRendererStates']=read(rendererstates)
   identity={tid:np.array(v['localMatrix']).reshape(4,4,order='F') for tid,v in s['ids'].items()};old._recovery_evaluate(identity);identityproof=copy.deepcopy(old._recovery_evaluations[-1])
   for phase in [.113,.357,.719]:
    t=clip['m_MuscleClip']['m_StartTime']+(clip['m_MuscleClip']['m_StopTime']-clip['m_MuscleClip']['m_StartTime'])*phase;locals=source_locals(s,clip,states,t,body,pipeline,names);_,err=old._recovery_evaluate(locals)
    if err>5e-5:raise ValueError('Held-out native installed skin error '+str(err))
    held.append(dict(sourceTime=t,maxError=err,renderers=copy.deepcopy(old._recovery_evaluations[-1])))
   receipt['proof']=dict(identity=identityproof,sourceGridSamples=cycleproof,heldOut=held);receipt['clipPathId']=row['clipPathId'];receipt['clipTreeSha256']=row['clipTreeSha256'];receipt['cycleStatus']='source-cycle-ready';dump(OUT/'models'/f'{key}.json',row)
   cyclefile=f'models/{key}.json';record=dict(status='source-cycle-ready',file=cyclefile,sha256=sha((OUT/cyclefile).read_bytes()),modelSha256=basis['modelSha256'],definitions=basis['definitions'])
  except Exception as e:traceback.print_exc(limit=2);receipt['cycleStatus']='pending';receipt['cycleReason']=type(e).__name__+': '+str(e);record=dict(status='pending',modelSha256=basis['modelSha256'],reason=receipt['cycleReason'],definitions=basis['definitions'])
  receiptfile=f'skin-receipts/{key}.json';dump(OUT/receiptfile,receipt);record.update(skinReceiptFile=receiptfile,skinReceiptSha256=sha((OUT/receiptfile).read_bytes()),sourceBundleSha256=basis['sourceBundleSha256']);records[key]=record;print(key,'skins',len(skins),receipt['cycleStatus'],receipt.get('cycleReason',''),flush=True);gc.collect()
 dump(OUT/'catalogue.json',dict(schema='roster-native-skin-recovery/1',baseCommit=BASE,scope='Only the original 35 missing-original-gpu-weights cases',models=records,coverage=dict(requested=35,originalSkinsRecovered=len(records),meshes=sum(len(read(OUT/r['skinReceiptFile'])['sourceSkinInputs']) for r in records.values()),cyclesReady=sum(r['status']=='source-cycle-ready' for r in records.values()),cyclesPending=sum(r['status']=='pending' for r in records.values())),producer=dict(pinnedCycleToolSha256=sha(pinned),adaptation='Original CAPTAINREX rejection removed only after native weight decoder proof; fixture replaced by native recovered-part/source-weighted parent installation; outputs redirected into owned namespace',importPins=IMPORT_PINS)))
if __name__=='__main__':main()
