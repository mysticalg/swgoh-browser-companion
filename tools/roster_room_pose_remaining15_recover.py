"""Exactly 15 new source-math/path receipts, layered on immutable 4958+bda."""
from pathlib import Path
import sys,os,json,hashlib,struct,gc,collections
sys.dont_write_bytecode=True
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','UV_THREADPOOL_SIZE']:os.environ[k]='1'
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/roster-room-pose-remaining15';OUT=ROOT/'assets/roster-room-pose-remaining15';BASE=ROOT/'assets/roster-room-source-evidence'
INPUT_SHA='adf83f1a6b4a5656756a49ddeb81abed0e775d2bf821317a28dd3fb2a2567a37'
import roster_room_pose_gaps_recover as bda
from export_roster_room_source_evidence import glb,mat,sha,write,canon,node_worlds
from roster_room_pose_remaining15_native import NativePipeline,bits
import numpy as np
def read(p):return json.loads(p.read_text())
def scope():
    p=WORK/'source-pose-gaps-actual58.json'
    if len(p.read_bytes())!=230745 or sha(p.read_bytes())!=INPUT_SHA:raise ValueError('Current actual58 input fingerprint differs')
    data=read(p);wanted=[r for r in data['records'] if r['reason'] in ['native-source-quaternion-matrix-proof-unavailable','native-source-euler-order-proof-unavailable','native-source-pose-node-ambiguous']]
    if len(wanted)!=15:raise ValueError('Exact new 15 scope differs')
    return wanted
def traversal_proof(s,tid):
    rows=[]
    while tid!=s['root']:
        node=s['ids'][tid];parent=int(node['parentTransformPathId']);children=[p.m_PathID for p in s['trs'][parent].m_Children];matches=[i for i in children if s['ids'][i]['bone']==node['bone']]
        if matches!=[tid]:raise ValueError('Actual source hierarchy has ambiguous named traversal')
        rows.append(dict(parentTransformPathId=str(parent),orderedChildTransformPathIds=[str(i) for i in children],exactChildName=node['bone'],uniqueMatchedTransformPathId=str(tid)));tid=parent
    return list(reversed(rows))
def alias_proofs(s,doc,access,bindings):
    result=[];by_node={b['nodeIndex']:b for b in bindings};groups=collections.defaultdict(list)
    for i,n in enumerate(doc['nodes']):groups[n.get('name')].append(i)
    for name,nodes in groups.items():
        if len(nodes)<2:continue
        bone=[i for i in nodes if i in by_node];mesh=[i for i in nodes if 'mesh' in doc['nodes'][i]]
        if not bone:raise ValueError('Duplicate render aliases require their exact source bone identity')
        candidates=[]
        for node_index in bone:
            target=by_node[node_index];tid=int(target['transformPathId']);components=[];go=s['gos'][s['trs'][tid].m_GameObject.m_PathID]
            for p in go.m_Components:components.append(dict(type=type(p.read()).__name__,pathId=str(p.m_PathID)))
            consumers=[]
            for mi,n in enumerate(doc['nodes']):
                if 'skin' not in n:continue
                skin=doc['skins'][n['skin']];slots=[i for i,b in enumerate(skin['joints']) if b==node_index]
                if not slots:continue
                primitive=doc['meshes'][n['mesh']]['primitives'][0];j=access(primitive['attributes']['JOINTS_0']).astype(int);w=access(primitive['attributes']['WEIGHTS_0']);influence=int(np.count_nonzero(np.isin(j,slots)&(w>0)));consumers.append(dict(renderMeshNodeIndex=mi,skinIndex=n['skin'],positiveInfluences=influence))
            candidates.append(dict(sourcePath=target['sourcePath'],sourceTransformPathId=str(tid),sourceGameObjectPathId=str(go.object_reader.path_id),sourceComponents=components,nativeBoneNodeIndex=node_index,skinConsumers=consumers,sourcePathTraversal=traversal_proof(s,tid)))
        result.append(dict(sharedExportLabel=name,candidates=candidates,renderOnlyNodeIndices=mesh,resolution='Full original path/Transform ID and skin-joint role, not leaf-name order. Distinct weighted branches stay distinct; actor-space render meshes are not extra source bones.'))
    return result
def node_bindings(s,doc,basis):
    _,world=node_worlds(doc);N=np.array(basis['exportNormalizationMatrix']).reshape(4,4,order='F');M=np.array(basis['nativeRootWorldMatrix']).reshape(4,4,order='F');rows=[];parents={c:i for i,n in enumerate(doc['nodes']) for c in n.get('children',[])}
    def path(i):return (path(parents[i])+'/' if i in parents else '')+doc['nodes'][i]['extras']['nativeBoneName']
    for i,n in enumerate(doc['nodes']):
        if 'nativeBoneName' not in n.get('extras',{}):continue
        candidates=[(tid,v) for tid,v in s['ids'].items() if v['bone']==n['extras']['nativeBoneName'] and np.max(np.abs(N@np.linalg.inv(M)@s['world'](tid)-world(i)))<1e-7]
        if len(candidates)>1:candidates=[(tid,v) for tid,v in candidates if s['ids'][s['root']]['bone']+('/'+v['path'] if v['path'] else '')==path(i)]
        if len(candidates)!=1:raise ValueError('Exact current GLB/source transform binding is ambiguous '+n['name'])
        tid,v=candidates[0];rows.append(dict(nodeIndex=i,transformPathId=str(tid),sourcePath=v['path'],bone=v['bone'],referenceWorldMaxError=float(np.max(np.abs(N@np.linalg.inv(M)@s['world'](tid)-world(i))))))
    return rows
def fresh_source_pose(gap,s,cpu,names,basis,doc,access,bindings):
    from roster_room_source_evidence_pose import zero_channels
    prior=read(BASE/'poses'/f"{gap['modelKey']}.json")
    if sha((BASE/'poses'/f"{gap['modelKey']}.json").read_bytes())!=gap['sourcePoseReceiptSha256']:raise ValueError('Prior source pose receipt differs')
    if bda.tree_sha(s['avatar'])!=gap['avatarTreeSha256'] or bda.tree_sha(s['actor'].m_Controller.read_typetree())!=gap['controllerTreeSha256']:raise ValueError('Own source Avatar/controller differs')
    by_node={v['nodeIndex']:int(v['transformPathId']) for v in bindings};influence=set()
    for n in doc['nodes']:
        if 'skin' not in n:continue
        sk=doc['skins'][n['skin']];primitive=doc['meshes'][n['mesh']]['primitives'][0];j=access(primitive['attributes']['JOINTS_0']).astype(int);w=access(primitive['attributes']['WEIGHTS_0'])
        influence.update(by_node[sk['joints'][int(i)]] for i in np.unique(j[w>0]))
    affecting=set(influence)
    for tid in list(influence):
        while tid!=s['root']:
            tid=s['trs'][tid].m_Father.m_PathID;affecting.add(tid)
    ptr,states=bda.select_clip(s,gap);clip=ptr.read_typetree();values=zero_channels(clip);slot=0;scalars={};direct=[];muscles=[0.]*95;index,avatar_ids=bda.resolution_index(s,influence,affecting)
    for b in clip['m_ClipBindingConstant']['genericBindings']:
        width=(4 if b['attribute']==2 else 3) if b['typeID']==4 else 1;v=values[slot:slot+width];slot+=width
        if b['typeID']==95 and b['customType']==8:
            info=names[str(b['attribute'])];scalars[info['name']]=v[0]
            if info['muscleIndex']>=0:muscles[info['muscleIndex']]=v[0]
        elif b['typeID']==4:direct.append(bda.resolve_binding(b,v,s,index,avatar_ids,influence,affecting))
    vector=lambda name,width=3:{c:scalars.get(name+'.'+c,1 if c=='w' else 0) for c in 'xyzw'[:width]}
    sample=dict(body=dict(t=vector('RootT'),q=vector('RootQ',4),s=dict(x=1,y=1,z=1)),muscles=muscles,goals=[dict(t=vector(n+'T'),q=vector(n+'Q',4),s=dict(x=1,y=1,z=1)) for n in ['LeftFoot','RightFoot','LeftHand','RightHand']],direct=[b for b in direct if b['status']=='bound'],unboundDirect=[b for b in direct if b['status']!='bound'],unresolvedDirect=[])
    for k in ['body','muscles','goals']:
        if sample[k]!=prior['sourceZero'][k]:raise ValueError('Exact source zero '+k+' differs')
    for b in prior['sourceZero']['direct']:
        matches=[v for v in direct if v['bone']==b['bone'] and v['property']==b['property'] and v['value']==b['value']]
        if len(matches)!=1:raise ValueError('Exact original direct channel differs')
    if prior['legacyHumanoid']:
        cpu.bytes(cpu.ram+0x1000,bytes(0x2ff000));cpu.next=cpu.ram+0x1000;cpu.blocks.clear();cpu.goal_audits=[];cpu.context(s['avatar']['m_Avatar']);pose=cpu.frame(dict(time=0,**{k:sample[k] for k in ['body','muscles','goals']}),feet_ik=states[0]['feetIK']);tos=dict(s['avatar']['m_TOS']);bones=[]
        for i,p in enumerate(pose['avatar']):
            if not i:continue
            crc=s['avatar']['m_Avatar']['m_AvatarSkeleton']['data']['m_ID'][i];path=tos[crc];matches=list(index.get(crc,{}).values());bones.append(dict(path=path,bone=path.split('/')[-1],transformPathId=matches[0][0]['transformPathId'] if len(matches)==1 else None,position=list(p['t'].values()),quaternion=list(p['q'].values()),scale=list(p['s'].values())))
        for a,b in zip(bones,prior['nativeEvaluation']['bones']):
            if any(a[k]!=b[k] for k in ['path','bone','position','quaternion','scale']):raise ValueError('Original native body output changed')
    else:bones=sample['direct']
    rigid=[];renderer_rows=[];static=[]
    for ni,n in enumerate(doc['nodes']):
        if 'mesh' not in n:continue
        kind='original-skinned' if n['name'] in {p['renderer'] for p in prior['originalSkinInputs']} else 'original-rigid-attachment'
        if 'skin' not in n:
            kind='static-pinned-export';static.append(dict(gltfNodeIndex=ni,renderer=n['name'],limitation='Pinned GLB has no GPU skin for this part; source decoded mesh indices exist but weights are absent. Native local-pose math is proved; dynamic restoration of this part is not certified here.'))
        renderer_rows.append(dict(renderer=n['name'],gltfNodeIndex=ni,kind=kind))
    for o in s['objects']:
        if o.type.name!='MeshRenderer':continue
        rr=o.read();name=rr.m_GameObject.read().m_Name
        if name not in {r['name'] for r in basis['renderers']}:continue
        tid=next(tid for tid,v in s['ids'].items() if v['gameObjectPathId']==str(rr.m_GameObject.m_PathID));rigid.append(dict(renderer=name,rendererPathId=str(o.path_id),sourcePath=s['ids'][tid]['path'],transformPathId=str(tid),referenceActorMatrix=mat(np.linalg.inv(np.array(basis['nativeRootWorldMatrix']).reshape(4,4,order='F'))@s['world'](tid))))
    return dict(avatarTreeSha256=gap['avatarTreeSha256'],controllerTreeSha256=gap['controllerTreeSha256'],clipPathId=gap['clipPathId'],clipTreeSha256=gap['clipTreeSha256'],clipName=clip['m_Name'],sourceTime=0,states=[{k:v for k,v in st.items() if k!='raw'} for st in states],stateConstants=[st['raw'] for st in states],nativeEvaluation=dict(humanoid=prior['legacyHumanoid'],bones=bones,feetIK=states[0]['feetIK'],fullAnimatorParity=False,clipDrivenFingersVerified=False if prior['legacyHumanoid'] else None),sourceSample=sample,hierarchy=list(s['ids'].values()),rigidAttachments=rigid,rendererRows=renderer_rows,staticLimitations=static)
def recover_one(gap,cpu,math_cpu,names):
    # Pure existing recovery is reused only for these 15 new identities, never
    # its main/output loop or the completed 43 source search.
    s=bda.source(gap);basis=read(BASE/'catalogue.json')['models'][gap['modelKey']];_,doc,access=glb(ROOT/'assets/cantina/avatars'/f"{gap['modelKey']}.glb");bindings=node_bindings(s,doc,basis);raw=fresh_source_pose(gap,s,cpu,names,basis,doc,access,bindings)
    props={tid:dict(position=[getattr(t.m_LocalPosition,k) for k in 'xyz'],quaternion=[getattr(t.m_LocalRotation,k) for k in 'xyzw'],scale=[getattr(t.m_LocalScale,k) for k in 'xyz']) for tid,t in s['trs'].items() if tid in s['ids']};changed=set();source_euler={};native_unexported=[]
    if raw['nativeEvaluation']['humanoid']:
        for b in raw['nativeEvaluation']['bones']:
            if b['transformPathId'] is not None:
                tid=int(b['transformPathId']);props[tid]={k:b[k] for k in ['position','quaternion','scale']};changed.add(tid)
            else:native_unexported.append(b)
    for b in raw['sourceSample']['direct']:
        tid=int(b['transformPathId']);changed.add(tid)
        if b['property']=='euler':
            e=math_cpu.euler(b['value'])
            if not e['bdaIcallAgreementBitExact']:raise ValueError('bda Euler proof does not agree at this exact source sample')
            source_euler[tid]=e;props[tid]['quaternion']=e['quaternion']
        else:props[tid][b['property']]=b['value']
    matrices=[]
    for tid in sorted(changed):
        p=props[tid];v=math_cpu.trs(p['position'],p['quaternion'],p['scale']);v.update(transformPathId=str(tid),sourcePath=s['ids'][tid]['path'],bone=s['ids'][tid]['bone'],sourceEuler=source_euler.get(tid),rawTrsFloat32Hex=bits(p['position']+p['quaternion']+p['scale']));matrices.append(v)
    validation=[]
    for ch in gap['validationChannels']:
        if ch['property']=='quaternion':
            candidates=[v for v in matrices if v['bone']==ch['bone'] and bits(v['rawQuaternion'])==bits(ch['value'])]
        else:candidates=[v for v in matrices if v['bone']==ch['bone'] and v['sourceEuler'] and bits(v['sourceEuler']['degrees'])==bits(ch['value'])]
        if len(candidates)!=1:raise ValueError('Authoritative exact validation channel does not match source output')
        validation.append(dict(channel=ch,transformPathId=candidates[0]['transformPathId']))
    aliases=alias_proofs(s,doc,access,bindings)
    return dict(schema='roster-room-pose-math/v1',definition=gap['definition'],modelKey=gap['modelKey'],modelSha256=gap['modelSha256'],legacyPoseSha256=gap['legacyPoseSha256'],sourcePoseReceiptSha256=gap['sourcePoseReceiptSha256'],sourceBundleSha256=gap['sourceBundleSha256'],avatarTreeSha256=raw['avatarTreeSha256'],controllerTreeSha256=raw['controllerTreeSha256'],clipPathId=raw['clipPathId'],clipTreeSha256=raw['clipTreeSha256'],clipName=raw['clipName'],sourceTime=raw['sourceTime'],presentationHoldTime=0,states=raw['states'],stateConstants=raw['stateConstants'],reason=gap['reason'],baseBasisReceiptSha256=basis['receiptSha256'],priorSourcePoseFile=f"assets/roster-room-source-evidence/poses/{gap['modelKey']}.json",nativeBodyPolicy=raw['nativeEvaluation'],sourceSample=raw['sourceSample'],hierarchy=raw['hierarchy'],exportNodeBindings=bindings,rigidAttachments=raw['rigidAttachments'],rendererBindings=raw['rendererRows'],staticRendererLimitations=raw['staticLimitations'],localMatrices=matrices,validationChannels=validation,pathAliases=aliases,unexportedNativeOutputs=native_unexported,originalSkinInputsReference='Use immutable priorSourcePoseFile originalSkinInputs; exact model/source/skin hashes remain required',matrixSpace='Unity source-local bone matrices; exporter normalization/reflection remains inside original rig. Root placement and native species-unit basis unchanged.',nativeLimits='Original body/default-finger evaluation; exact hierarchy local-rotation normalization and local SIMD matrix consumer proven. Not complete Animator graph, clip-finger, world-matrix chain or live room parity.',status='native-local-matrices-ready')
def main():
    from export_cantina_mandalorian_slow_walk import SlowWalkCPU
    cpu=SlowWalkCPU();math_cpu=NativePipeline();names=read(ROOT/'work/roster-room-source-evidence/binding-names.json');records={};pending={}
    for gap in scope():
        try:
            row=recover_one(gap,cpu,math_cpu,names);path=OUT/'poses'/f"{gap['modelKey']}.json";write(path,row);records[gap['definition']]=dict(modelKey=gap['modelKey'],modelSha256=gap['modelSha256'],legacyPoseSha256=gap['legacyPoseSha256'],sourcePoseReceiptSha256=gap['sourcePoseReceiptSha256'],sourceBundleSha256=gap['sourceBundleSha256'],avatarTreeSha256=row['avatarTreeSha256'],controllerTreeSha256=row['controllerTreeSha256'],clipTreeSha256=row['clipTreeSha256'],sourceTime=row['sourceTime'],file=f"poses/{gap['modelKey']}.json",sha256=sha(path.read_bytes()));print(gap['definition'],len(row['localMatrices']),'native matrices; aliases',len(row['pathAliases']),flush=True)
        except Exception as e:pending[gap['definition']]=str(e);print('PENDING',gap['definition'],str(e),flush=True)
        gc.collect()
    write(OUT/'catalogue.json',dict(schema='roster-room-pose-remaining15/v1',baseCommit='bda206e09a719e06a0c7862db4a7d8f491b67d82',inputSha256=INPUT_SHA,baseCatalogueSha256=sha((BASE/'catalogue.json').read_bytes()),records=records,pending=pending,coverage=dict(requested=15,quaternionCases=12,eulerCases=2,pathCases=1,ready=len(records),pending=len(pending)),scopeMeaning='Only the 15 new reason records in immutable actual58. Total room 214/770/8 and final admission remain primary-measured.'))
if __name__=='__main__':main()
