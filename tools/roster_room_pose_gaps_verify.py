"""Per-model original-source vs restored exact-GLB skin replay, all 43 cases."""
import sys,os,json,gc
from pathlib import Path
sys.dont_write_bytecode=True
for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[key]='1'
import roster_room_pose_gaps_recover as r
from export_roster_room_source_evidence import node_worlds
import numpy as np
from types import SimpleNamespace as S

def trs(position,quaternion,scale):
    vector=lambda v:S(**dict(zip('xyzw',v)))
    return r.local_matrix(S(m_LocalPosition=vector(position),m_LocalRotation=vector(quaternion),m_LocalScale=vector(scale)))
def verify_one(gap,row):
    s=r.source(gap);basis=r.read(r.BASE/'catalogue.json')['models'][gap['modelKey']];_,doc,access=r.glb(r.ROOT/'assets/cantina/avatars'/f"{gap['modelKey']}.glb");N=np.array(basis['exportNormalizationMatrix']).reshape(4,4,order='F');M=np.array(basis['nativeRootWorldMatrix']).reshape(4,4,order='F');F=np.diag([1.,1.,-1.,1.]);C=F@M@np.linalg.inv(N)
    parents,reference=node_worlds(doc);mapping=[];used=set()
    def exported_path(i):
        node=doc['nodes'][i];name=node.get('extras',{}).get('nativeBoneName')
        return (exported_path(parents[i])+'/' if i in parents else '')+name
    for i,node in enumerate(doc['nodes']):
        if 'nativeBoneName' not in node.get('extras',{}):continue
        candidates=[(tid,v) for tid,v in s['ids'].items() if v['bone']==node['extras']['nativeBoneName'] and np.max(np.abs(N@np.linalg.inv(M)@s['world'](tid)-reference(i)))<1e-7]
        if len(candidates)>1:candidates=[(tid,v) for tid,v in candidates if s['ids'][s['root']]['bone']+('/'+v['path'] if v['path'] else '')==exported_path(i)]
        if len(candidates)!=1:raise ValueError('Exact exported bone/reference identity ambiguous: '+node['name'])
        tid,v=candidates[0];used.add(tid);mapping.append(dict(nodeIndex=i,transformPathId=str(tid),sourcePath=v['path'],bone=v['bone'],referenceWorldMaxError=float(np.max(np.abs(N@np.linalg.inv(M)@s['world'](tid)-reference(i))))))
    source_local={tid:r.local_matrix(t) for tid,t in s['trs'].items() if tid in s['ids']};updates={};unexported=[]
    properties={tid:dict(position=[getattr(t.m_LocalPosition,k) for k in 'xyz'],quaternion=[getattr(t.m_LocalRotation,k) for k in 'xyzw'],scale=[getattr(t.m_LocalScale,k) for k in 'xyz']) for tid,t in s['trs'].items() if tid in s['ids']}
    for bone in row['nativeEvaluation']['bones'] if row['nativeEvaluation']['humanoid'] else []:
        if bone['transformPathId'] is not None:properties[int(bone['transformPathId'])]={k:bone[k] for k in ['position','quaternion','scale']}
        else:unexported.append(dict(bone=bone['bone'],path=bone['path'],reason='Avatar output has no physical own transform; no exported source target'))
    for b in row['sourceSample']['direct']:
        tid=int(b['transformPathId'])
        # Direct generic TRS overrides the corresponding property after the
        # body/default Avatar remap, keeping the other evaluated properties.
        if b['property']=='euler':properties[tid]['quaternion']=b['nativeEulerConversion']['quaternion']
        else:properties[tid][b['property']]=b['value']
    updates={tid:trs(p['position'],p['quaternion'],p['scale']) for tid,p in properties.items()}
    source_local.update(updates);source_world={}
    def world(tid):
        if tid not in source_world:
            pid=s['trs'][tid].m_Father.m_PathID;source_world[tid]=(world(pid) if pid in source_local else np.eye(4))@source_local[tid]
        return source_world[tid]
    by_node={m['nodeIndex']:int(m['transformPathId']) for m in mapping};gworld={}
    def gltf_world(i):
        if i not in gworld:
            local=np.array(doc['nodes'][i].get('matrix',np.eye(4).reshape(16,order='F'))).reshape(4,4,order='F')
            if i in by_node:
                tid=by_node[i];local=source_local[tid]
                if i not in parents:local=N@np.linalg.inv(M)@local
            gworld[i]=(gltf_world(parents[i]) if i in parents else np.eye(4))@local
        return gworld[i]
    parts=[];all_sole=[];all_head=[];all_vertices=[];skinned={x['renderer']:x for x in row['originalSkinInputs']};source_renderers={str(o.path_id):o.read() for o in s['objects'] if o.type.name=='SkinnedMeshRenderer'}
    for i,node in enumerate(doc['nodes']):
        if 'mesh' not in node:continue
        primitive=doc['meshes'][node['mesh']]['primitives'][0];pg=access(primitive['attributes']['POSITION']);skin=doc['skins'][node['skin']] if 'skin' in node else None
        if not skin:raise ValueError('Original exported mesh lacks preserved attachment skin')
        j=access(primitive['attributes']['JOINTS_0']).astype(int);w=access(primitive['attributes']['WEIGHTS_0']);names=[doc['nodes'][n]['extras']['nativeBoneName'] for n in skin['joints']];original=None
        if node['name'] in skinned:
            meta=skinned[node['name']];byname={b['name']:b for b in meta['bones']};B=np.array([np.array(byname[n]['originalBindMatrix']).reshape(4,4,order='F') for n in names]);R=np.array([np.array(byname[n]['referenceActorMatrix']).reshape(4,4,order='F') for n in names]);K=((R@B)[j]*w[:,:,None,None]).sum(1);baked=(np.linalg.inv(N)@np.column_stack([pg,np.ones(len(pg))]).T).T;raw=np.linalg.solve(K[:,:3,:3],(baked[:,:3]-K[:,:3,3])[:,:,None])[:,:,0];vertices=(N@np.column_stack([raw,np.ones(len(raw))]).T).T;inverses=B@np.linalg.inv(N)
            sr=source_renderers[meta['rendererPathId']];mesh=sr.m_Mesh.read();original,_,_,_,handler=r.mesh_arrays(mesh);sj=np.asarray(handler.m_BoneIndices,dtype=int).reshape(len(original),-1);sw=np.asarray(handler.m_BoneWeights,dtype=float).reshape(len(original),-1);W=np.array([world(p.m_PathID)@r.matrix4(bp) for p,bp in zip(sr.m_Bones,mesh.m_BindPose)]);expected=np.einsum('nwij,nj,nw->ni',W[sj],np.column_stack([original,np.ones(len(original))]),sw)[:,:3];expected=(F@np.column_stack([expected,np.ones(len(expected))]).T).T[:,:3]
        elif any(x['renderer']==node['name'] for x in row['rigidAttachments']):
            candidates=[x for x in row['rigidAttachments'] if x['renderer']==node['name'] and len(skin['joints'])==1 and int(x['transformPathId'])==by_node[skin['joints'][0]]]
            if len(candidates)!=1:raise ValueError('Rigid original attachment identity ambiguous')
            vertices=np.column_stack([pg,np.ones(len(pg))]);inverses=access(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1);attachment=candidates[0];tid=int(attachment['transformPathId']);reference_native=(C@vertices.T).T;expected=(F@world(tid)@np.linalg.inv(s['world'](tid))@F@reference_native.T).T[:,:3]
        else:raise ValueError('Source renderer role unresolved: '+node['name'])
        G=np.array([gltf_world(n) for n in skin['joints']]);restored=np.einsum('nwij,nj,nw->ni',(G@inverses)[j],vertices,w);native=(C@restored.T).T[:,:3];error=float(np.max(np.abs(native-expected)))
        if not np.isfinite(native).all():raise ValueError('Nonfinite restored source geometry')
        semantic=next(p for p in basis['semanticRenderers'] if p['signature']['count']==len(pg) and np.array_equal(pg[p['signature']['indices']].reshape(-1),p['signature']['values']));
        if semantic['soleVertices']:all_sole.extend(native[semantic['soleVertices']])
        if semantic['headVertices']:all_head.extend(native[semantic['headVertices']])
        all_vertices.extend(native);parts.append(dict(renderer=node['name'],gltfNodeIndex=i,sourceRendererPathId=meta['rendererPathId'] if original is not None else attachment['rendererPathId'],originalSkinInputIndex=row['originalSkinInputs'].index(meta) if original is not None else None,rigidAttachmentIndex=row['rigidAttachments'].index(attachment) if original is None else None,kind='original-skinned' if original is not None else 'original-rigid-attachment',vertices=len(native),maxSourceReplayError=error,bounds=dict(min=native.min(0).tolist(),max=native.max(0).tolist())))
    p=np.asarray(all_vertices);sole=float(np.asarray(all_sole)[:,1].min());head=float(np.asarray(all_head)[:,1].max());return mapping,dict(method='Every exact exported vertex restored via weighted source bind inverse; actual exported hierarchy replay compared with original native mesh/binds/posed source hierarchy. Native body/default-finger evaluation, exact direct source channels; no floor fitting.',renderers=parts,maxSourceReplayError=max(p['maxSourceReplayError'] for p in parts),vertices=len(p),bounds=dict(min=p.min(0).tolist(),max=p.max(0).tolist()),soleY=sole,headY=head,anatomicalHeight=head-sole,unexportedAvatarOutputs=unexported)
def main():
    catalogue=r.read(r.OUT/'catalogue.json');report={}
    for gap in r.inputs()['records']:
        if gap['definition'] not in catalogue['records']:continue
        path=r.OUT/catalogue['records'][gap['definition']]['file'];row=r.read(path)
        try:
            bindings,proof=verify_one(gap,row);row['exportNodeBindings']=bindings;row['geometryProof']=proof;r.write(path,row);catalogue['records'][gap['definition']]['sha256']=r.sha(path.read_bytes());report[gap['definition']]=proof;print(gap['definition'],proof['maxSourceReplayError'],'sole',proof['soleY'],flush=True)
        except Exception as e:report[gap['definition']]=dict(error=str(e));print('VERIFY PENDING',gap['definition'],str(e),flush=True)
        gc.collect()
    catalogue['coverage']['geometrySourceReplayVerified']=sum('error' not in p for p in report.values())
    catalogue['coverage']['geometryPending']={k:v['error'] for k,v in report.items() if 'error' in v}
    r.write(r.OUT/'catalogue.json',catalogue);r.write(r.OUT/'geometry-verification.json',report)
if __name__=='__main__':main()
