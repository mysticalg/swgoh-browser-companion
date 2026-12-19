"""Two exact source enrichments; no existing source or other checkout writes."""
from roster_room_owned_idle_bindings_source import *
import inspect,zlib,struct,gzip,traceback
from roster_room_pose_remaining15_native import NativePipeline
ORIGINAL_SOURCE=source.source;ORIGINAL_RESOLVE=source.resolve_binding;ORIGINAL_SKINS=source.source_skins
CONTEXT={}
def enriched_source(gap):
 s=ORIGINAL_SOURCE(gap)
 if gap['modelKey']=='leia_princess':
  root=5219189901674145982
  def visit(tid,path):
   t=s['trs'][tid];go=s['gos'][t.m_GameObject.m_PathID];s['ids'][tid]=dict(path=path,pathCrc=zlib.crc32(path.encode()),transformPathId=str(tid),gameObjectPathId=str(t.m_GameObject.m_PathID),bone=go.m_Name,parentTransformPathId=str(t.m_Father.m_PathID),localMatrix=source.mat(source.local_matrix(t)),referenceActorMatrix=source.mat(np.linalg.inv(s['world'](s['root']))@s['world'](tid)),active=bool(go.m_IsActive),bindingScope='original-detached-prefab-forest; NOT own Animator-relative lookup')
   for child in t.m_Children:visit(child.m_PathID,path+'/'+s['gos'][s['trs'][child.m_PathID].m_GameObject.m_PathID].m_Name)
  if s['trs'][root].m_Father.m_PathID!=0:raise ValueError('Original detached root parent differs')
  visit(root,s['trs'][root].m_GameObject.read().m_Name)
 return s
def certificate(s,basis,prior):
 ptr,states=source.select_clip(s,prior);clip=ptr.read_typetree();index,aids=source.resolution_index(s,set(),set());slots=[];unbound=[];tos=dict(s['avatar']['m_TOS']);weighted=[]
 for o in s['objects']:
  if o.type.name!='SkinnedMeshRenderer':continue
  r=o.read();mesh=r.m_Mesh.read();_,_,_,_,h=skin.recovered_arrays(mesh)
  j=np.asarray(h.m_BoneIndices);w=np.asarray(h.m_BoneWeights)
  for i,hsh in enumerate(mesh.m_BoneNameHashes):
   hits=list(index.get(hsh,{}).values())
   if len(hits)!=1 or hits[0][0]['transformPathId']!=str(r.m_Bones[i].m_PathID):raise ValueError('Original Mesh path hash and renderer bone PPtr disagree')
  weighted.append(dict(rendererId=str(o.path_id),name=r.m_GameObject.read().m_Name,meshId=str(r.m_Mesh.m_PathID),meshSha256=sha(mesh.object_reader.get_raw_data()),boneIds=[str(p.m_PathID) for p in r.m_Bones],bonePathHashes=mesh.m_BoneNameHashes,positiveBoneIds=[str(p.m_PathID) for i,p in enumerate(r.m_Bones) if np.any((j==i)&(w>0))],bindMatrices=[source.mat(source.matrix4(p)) for p in mesh.m_BindPose]))
 for i,crc in enumerate(s['avatar']['m_Avatar']['m_AvatarSkeleton']['data']['m_ID']):
  hits=list(index.get(crc,{}).values());r=dict(slot=i,pathCrc=crc,avatarPath=tos[crc],parentSlot=s['avatar']['m_Avatar']['m_AvatarSkeleton']['data']['m_Node'][i]['m_ParentId'])
  if len(hits)==1:r['target']=hits[0][0]
  elif not hits:
   leaf=tos[crc].split('/')[-1];full=[t for t in s['trs'].values() if t.m_GameObject.read().m_Name==leaf]
   if full:raise ValueError('Absent Avatar leaf actually exists in original source file '+leaf)
   r.update(status='no-original-prefab-transform-target',fullSourceTransformCount=len(s['trs']),matchingLeafCount=0,weightedBoneReferenceCount=0);unbound.append(r)
  else:raise ValueError('Ambiguous exact source Avatar binding')
  slots.append(r)
 bypath={r['path']:r for r in s['ids'].values()};sk=s['avatar']['m_Avatar']['m_AvatarSkeleton']['data'];absent={r['pathCrc'] for r in unbound};anchors=[]
 for anchor in s['ids'].values():
  matched={};failed=False
  for i,crc in enumerate(sk['m_ID']):
   if crc in absent:continue
   path=anchor['path']+('/'+tos[crc] if anchor['path'] and tos[crc] else tos[crc]);target=bypath.get(path)
   if target is None or i and zlib.crc32(target['bone'].encode())!=s['avatar']['m_Avatar']['m_SkeletonNameIDArray'][i]:failed=True;break
   parent=sk['m_Node'][i]['m_ParentId']
   if parent>=0 and (parent not in matched or target['parentTransformPathId']!=matched[parent]['transformPathId']):failed=True;break
   matched[i]=target
  if not failed:anchors.append(dict(root=anchor['path'],rootTransformId=anchor['transformPathId'],matchedSlots=[dict(slot=i,transformPathId=r['transformPathId'],parentTransformId=r['parentTransformPathId']) for i,r in matched.items()]))
 if len(anchors)!=1:raise ValueError('Exact surviving Avatar parent/name/path graph lacks unique anchor')
 key=basis['modelKey'];result=dict(schema='roster-owned-idle-binding-proof/1',modelKey=key,definitions=basis['definitions'],modelSha256=basis['modelSha256'],sourceBundleSha256=basis['sourceBundleSha256'],sourceAssetsFile=s['file'],sourceRootId=str(s['root']),avatarPathId=str(s['actor'].m_Avatar.m_PathID),avatarTreeSha256=tree_sha(s['avatar']),controllerPathId=str(s['actor'].m_Controller.m_PathID),controllerTreeSha256=tree_sha(s['actor'].m_Controller.read_typetree()),clipPathId=str(ptr.m_PathID),clipTreeSha256=tree_sha(clip),clipName=clip['m_Name'],avatarSlots=slots,avatarGraph=anchors[0],unboundAvatarSlots=unbound,sourceSkins=weighted,nativeLiveBindingCapture=False)
 if key=='anakinknight':
  if set(r['pathCrc'] for r in unbound)!={765197939,893113583,583154277,1010801010,2465038716,669755265,3893354327,3985022369,687386828}:raise ValueError('Exact nine absent Anakin source slots changed')
  boundids={r['target']['transformPathId'] for r in slots if 'target' in r}
  for row in weighted:
   if not set(row['positiveBoneIds'])<=set(str(v) for v in s['ids']):raise ValueError('Unknown weighted bone')
  result['reason']='Original Avatar has nine absent cape/sleeve targets. No same-leaf Transform exists anywhere in exact source file, and no renderer bone PPtr can target a nonexistent transform. Preserve all scalar channels as no-source-target records; no synthetic replacement bone or pose.'
  result['absentChannelBindings']=[b for b in clip['m_ClipBindingConstant']['genericBindings'] if b['typeID']==4 and b['path'] in absent]
 else:
  result['detachedSourceTransforms']=[r for r in s['ids'].values() if r.get('bindingScope')];result['reason']='Original standalone blaster root is present in pinned GLB but absent from Animator-descendant-only source registry. Keep its original parent0 forest; no hand reparenting and no synthetic weighted bone.'
  result['detachedRendererInputs']=[]
  for o in s['objects']:
   if o.type.name not in ['MeshRenderer','MeshFilter']:continue
   component=o.read();tid=next(i for i,t in s['trs'].items() if t.m_GameObject.m_PathID==component.m_GameObject.m_PathID)
   if not s['ids'].get(tid,{}).get('bindingScope'):continue
   item=dict(type=o.type.name,pathId=str(o.path_id),transformId=str(tid),serializedSha256=sha(o.get_raw_data()),sourceGameObjectId=str(component.m_GameObject.m_PathID))
   if o.type.name=='MeshFilter':item.update(meshPathId=str(component.m_Mesh.m_PathID),meshSha256=sha(component.m_Mesh.read().object_reader.get_raw_data()))
   else:item.update(enabled=bool(component.m_Enabled),materials=[dict(fileId=p.m_FileID,pathId=str(p.m_PathID),sha256=sha(p.read().object_reader.get_raw_data())) for p in component.m_Materials if p.m_PathID],kind='Original rigid MeshRenderer; no original skin or invented weights')
   result['detachedRendererInputs'].append(item)
  _,doc,_=glb(ROOT/'assets/cantina/avatars/leia_princess.glb');result['exportNodeBindings']=old.mapping(s,basis,doc)
  # Retain the pre-existing unbound component channel honestly. Its exact
  # constant value equals the original hand renderer's authored enabled state;
  # this does not invent a native short-path renderer alias.
  data=clip['m_MuscleClip']['m_Clip']['data'];offset=data['m_StreamedClip']['curveCount']+data['m_StreamedClip'].get('discreteCurveCount',0)+data['m_DenseClip']['m_CurveCount'];constantIndex=443-offset;value=data['m_ConstantClip']['data'][constantIndex];hand=next(o.read() for o in s['objects'] if o.path_id==-1501532814700461180)
  if value!=1. or not hand.m_Enabled:raise ValueError('Original constant hand enabled equivalence changed')
  result['nonDrivingComponentObservation']=dict(pathCrc=3031358357,attributeCrc=3305885265,classId=25,scalarSlot=443,constantIndex=constantIndex,value=value,sourceConstantSha256=sha(struct.pack('<'+'f'*len(data['m_ConstantClip']['data']),*data['m_ConstantClip']['data'])),sourceRendererId='-1501532814700461180',sourceTransformId='-5465548568086377054',sourcePath=s['ids'][-5465548568086377054]['path'],authoredEnabled=True,nativeShortPathAliasProven=False,policy='Retain original unbound component record. Exact own clip value is constant1 and matches original renderer enabled state; no dynamic visibility change is lost. No guessed alias or forced activation.')
 return result
def safe_resolve(b,v,s,index,aids,influence,affecting):
 if s['ids'][s['root']]['bone']=='unit.char_anakinknight_pre' and b['typeID']==4 and b['attribute'] in [1,2] and b['path'] in CONTEXT['anakinknight']['absent']:
  if index.get(b['path']):raise ValueError('Unexpected real target for certified absent source slot')
  return dict(status='unbound-original-avatar-no-source-target',pathCrc=b['path'],attribute=b['attribute'],value=v,transformPathId=None,reason='Exact immutable nine-slot original source absence certificate; no source transform/bone to animate')
 return ORIGINAL_RESOLVE(b,v,s,index,aids,influence,affecting)
def configure():
 source.source=enriched_source;source.resolve_binding=safe_resolve;source.mesh_arrays=skin.recovered_arrays
 # The original rigid root genuinely has parent0: stop ancestor closure there,
 # rather than inventing an edge into Leia's Animator root.
 forestText=inspect.getsource(ORIGINAL_SKINS).replace("while tid!=s['root']:","while tid!=s['root'] and s['trs'][tid].m_Father.m_PathID:");forestNS=dict(source.__dict__);exec(compile(forestText,'original-source-skin-closure-with-detached-root','exec'),forestNS)
 source.source_skins=lambda s,b:forestNS['source_skins'](s,b) if s['ids'][s['root']]['bone']=='unit.char_leia_princess_pre' else ORIGINAL_SKINS(s,b)
 text=inspect.getsource(old.export_one).replace('constant=np.all(flat==flat[0],axis=0)',"constant=np.all(flat.view('<u4')==flat[0].view('<u4'),axis=0)").replace("matches=[r for r in restoration if r['renderer']==c['renderer']]","matches=[r for r in restoration if r.get('rendererPathId')==c['sourceRendererId']]")
 old.OUT=OUT;old.dump=dump;old.skin_fixture=skin.fixture
 # Existing 6c fixture numerical logic is unchanged; collect every renderer probe.
 fixtureText=inspect.getsource(skin.fixture).replace("if p['recovered']:details.append","if True:details.append");exec(compile(fixtureText,'6c-fixture-all-source-probes','exec'),skin.__dict__);old.skin_fixture=skin.fixture
 exec(compile(text,'5a-sampler-owned-two-binding-enrichment','exec'),old.__dict__)
def main():
 configure()
 scalar=FullSourceCPU();body=FullSourceCPU();pipeline=NativePipeline();names=read(ROOT/'work/roster-room-source-evidence/binding-names.json');records={}
 for key in ['anakinknight','leia_princess']:
  s,basis,prior=own_source(key);basis=dict(basis,modelKey=key);proof=certificate(s,basis,prior);CONTEXT[key]=dict(absent={r['pathCrc'] for r in proof['unboundAvatarSlots']});old._basis=basis
  dump(OUT/'proofs'/f'{key}.json',proof)
  try:
   row=old.export_one(key,basis,prior,scalar,body,pipeline,names);grid=copy.deepcopy(old._recovery_evaluations);held=[];ptr,states=source.select_clip(s,prior);clip=ptr.read_typetree()
   for phase in [.113,.357,.719]:
    t=clip['m_MuscleClip']['m_StartTime']+(clip['m_MuscleClip']['m_StopTime']-clip['m_MuscleClip']['m_StartTime'])*phase;local=skin.source_locals(s,clip,states,t,body,pipeline,names);_,error=old._recovery_evaluate(local)
    if error>5e-5:raise ValueError('Native weighted held-out mismatch')
    held.append(dict(sourceTime=t,maxError=error,renderers=copy.deepcopy(old._recovery_evaluations[-1]),sourceTransformIds=[str(i) for i in sorted(local)],matrices=[x for i in sorted(local) for x in local[i].reshape(16,order='F').tolist()]))
   dump(OUT/'models'/f'{key}.json',row);dump(WORK/'review-inputs'/f'{key}.json',dict(frames=held));dump(OUT/'proofs'/f'{key}-evaluation.json',dict(grid=grid,heldOut=[{k:v for k,v in r.items() if k not in ['matrices','sourceTransformIds']} for r in held]))
   records[key]=dict(status=row['status'],modelSha256=row['modelSha256'],definitions=row['definitions'],sourceBundleSha256=row['sourceBundleSha256'],file=f'models/{key}.json',sha256=sha((OUT/'models'/f'{key}.json').read_bytes()),proofFile=f'proofs/{key}.json',proofSha256=sha((OUT/'proofs'/f'{key}.json').read_bytes()))
  except Exception as e:traceback.print_exc();records[key]=dict(status='pending',reason=repr(e))
  print(key,records[key]['status'],records[key].get('reason',''),flush=True)
 dump(OUT/'catalogue.json',dict(schema='roster-owned-idle-bindings/1',baseCommit='c3b8b0e6962dae6e836c8281b92e4b8475ec7fc9',models=records,importPins=PINS,coverage=dict(requested=2,ready=sum(r['status']=='source-cycle-ready' for r in records.values()))))
if __name__=='__main__':main()
