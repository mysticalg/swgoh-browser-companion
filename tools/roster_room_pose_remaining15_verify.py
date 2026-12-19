"""Original mesh/bind geometry replay for the exact native local matrices."""
import sys,os,gc
sys.dont_write_bytecode=True
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
import roster_room_pose_remaining15_recover as r
import numpy as np
def matrix(a):return np.array(a).reshape(4,4,order='F')
def verify_one(gap,row):
    s=r.bda.source(gap);basis=r.read(r.BASE/'catalogue.json')['models'][gap['modelKey']];prior=r.read(r.ROOT/row['priorSourcePoseFile']);_,doc,access=r.glb(r.ROOT/'assets/cantina/avatars'/f"{gap['modelKey']}.glb");N=matrix(basis['exportNormalizationMatrix']);M=matrix(basis['nativeRootWorldMatrix']);F=np.diag([1.,1.,-1.,1.]);C=F@M@np.linalg.inv(N)
    local={int(n['transformPathId']):matrix(n['localMatrix']) for n in row['hierarchy']};before=dict(local)
    for n in row['localMatrices']:local[int(n['transformPathId'])]=matrix(n['nativeLocalMatrix']);before[int(n['transformPathId'])]=matrix(n['rawTrsConstructorMatrix'])
    source_world={};before_world={}
    def world(tid,old=False):
        cache=before_world if old else source_world;values=before if old else local
        if tid not in cache:
            parent=s['trs'][tid].m_Father.m_PathID;cache[tid]=(world(parent,old) if parent in values else np.eye(4))@values[tid]
        return cache[tid]
    by_node={n['nodeIndex']:int(n['transformPathId']) for n in row['exportNodeBindings']};parents={c:i for i,n in enumerate(doc['nodes']) for c in n.get('children',[])};gworld={}
    def exported(i):
        if i not in gworld:
            value=matrix(doc['nodes'][i].get('matrix',np.eye(4).reshape(16,order='F')))
            if i in by_node:
                value=local[by_node[i]]
                if i not in parents:value=N@np.linalg.inv(M)@value
            gworld[i]=(exported(parents[i]) if i in parents else np.eye(4))@value
        return gworld[i]
    raw_skin={p['renderer']:p for p in prior['originalSkinInputs']};source_meshes={str(o.path_id):o.read() for o in s['objects'] if o.type.name=='Mesh'};parts=[];sole=[];head=[];all_positions=[]
    for i,node in enumerate(doc['nodes']):
        if 'mesh' not in node:continue
        primitive=doc['meshes'][node['mesh']]['primitives'][0];pg=access(primitive['attributes']['POSITION']);v=np.column_stack([pg,np.ones(len(pg))]);original=None;old_expected=None
        if 'skin' not in node:
            meta=raw_skin[node['name']];original,_,_,_,_=r.bda.mesh_arrays(source_meshes[meta['meshPathId']]);expected=(F@np.column_stack([original,np.ones(len(original))]).T).T[:,:3];actual=(C@v.T).T[:,:3];kind='static-reference-only; no skin/weights certified'
        else:
            skin=doc['skins'][node['skin']];j=access(primitive['attributes']['JOINTS_0']).astype(int);w=access(primitive['attributes']['WEIGHTS_0']);names=[doc['nodes'][n]['extras']['nativeBoneName'] for n in skin['joints']]
            if node['name'] in raw_skin:
                meta=raw_skin[node['name']];by_name={b['name']:b for b in meta['bones']};B=np.array([matrix(by_name[n]['originalBindMatrix']) for n in names]);R=np.array([matrix(by_name[n]['referenceActorMatrix']) for n in names]);K=((R@B)[j]*w[:,:,None,None]).sum(1);baked=(np.linalg.inv(N)@v.T).T;raw=np.linalg.solve(K[:,:3,:3],(baked[:,:3]-K[:,:3,3])[:,:,None])[:,:,0];vertices=(N@np.column_stack([raw,np.ones(len(raw))]).T).T;inverses=B@np.linalg.inv(N)
                original,_,_,_,_=r.bda.mesh_arrays(source_meshes[meta['meshPathId']]);original4=np.column_stack([original,np.ones(len(original))]);W=np.array([world(by_node[n])@b for n,b in zip(skin['joints'],B)]);Wold=np.array([world(by_node[n],True)@b for n,b in zip(skin['joints'],B)]);expected=np.einsum('nwij,nj,nw->ni',W[j],original4,w)[:,:3];old_expected=np.einsum('nwij,nj,nw->ni',Wold[j],original4,w)[:,:3];expected=(F@np.column_stack([expected,np.ones(len(expected))]).T).T[:,:3];old_expected=(F@np.column_stack([old_expected,np.ones(len(old_expected))]).T).T[:,:3];kind='original-weighted-source-bind'
            else:
                candidates=[p for p in row['rigidAttachments'] if p['renderer']==node['name'] and len(skin['joints'])==1 and int(p['transformPathId'])==by_node[skin['joints'][0]]]
                if len(candidates)!=1:raise ValueError('Exact rigid attachment unresolved')
                tid=int(candidates[0]['transformPathId']);vertices=v;inverses=access(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1);reference=(C@v.T).T;expected=(F@world(tid)@np.linalg.inv(s['world'](tid))@F@reference.T).T[:,:3];old_expected=(F@world(tid,True)@np.linalg.inv(s['world'](tid))@F@reference.T).T[:,:3];kind='original-rigid-attachment'
            G=np.array([exported(n) for n in skin['joints']]);restored=np.einsum('nwij,nj,nw->ni',(G@inverses)[j],vertices,w);actual=(C@restored.T).T[:,:3]
        if not np.isfinite(actual).all():raise ValueError('Nonfinite exact-pose geometry')
        semantics=next(p for p in basis['semanticRenderers'] if p['signature']['count']==len(pg) and np.array_equal(pg[p['signature']['indices']].reshape(-1),p['signature']['values']))
        if semantics['soleVertices']:sole.extend(actual[semantics['soleVertices']])
        if semantics['headVertices']:head.extend(actual[semantics['headVertices']])
        parts.append(dict(gltfNodeIndex=i,renderer=node['name'],kind=kind,vertices=len(actual),maxOriginalSourceReplayError=float(np.abs(actual-expected).max()),maxDisplacementFromRawTrsMatrix=float(np.linalg.norm(expected-old_expected,axis=1).max()) if old_expected is not None else None,bounds=dict(min=actual.min(0).tolist(),max=actual.max(0).tolist())))
        all_positions.extend(actual)
    p=np.asarray(all_positions);return dict(method='Native-local matrix columns applied unchanged; exact exported skeleton and original mesh/binds independently replayed in source coordinates. Actor/world composition is verification math, not a full native world-chain claim.',renderers=parts,maxOriginalSourceReplayError=max(x['maxOriginalSourceReplayError'] for x in parts),maxDisplacementFromRawTrsMatrix=max(x['maxDisplacementFromRawTrsMatrix'] or 0 for x in parts),soleY=float(np.asarray(sole)[:,1].min()),headY=float(np.asarray(head)[:,1].max()),bounds=dict(min=p.min(0).tolist(),max=p.max(0).tolist()),staticReferenceOnlyParts=[x['renderer'] for x in parts if x['kind'].startswith('static-reference')])
def main():
    catalogue=r.read(r.OUT/'catalogue.json');results={}
    for gap in r.scope():
        if gap['definition'] not in catalogue['records']:continue
        descriptor=catalogue['records'][gap['definition']];path=r.OUT/descriptor['file'];row=r.read(path)
        try:
            proof=verify_one(gap,row);row['geometryProof']=proof;r.write(path,row);descriptor['sha256']=r.sha(path.read_bytes());results[gap['definition']]=proof;print(gap['definition'],proof['maxOriginalSourceReplayError'],'raw-matrix displacement',proof['maxDisplacementFromRawTrsMatrix'],proof['staticReferenceOnlyParts'],flush=True)
        except Exception as e:results[gap['definition']]=dict(error=str(e));print('GEOMETRY PENDING',gap['definition'],str(e),flush=True)
        gc.collect()
    catalogue['coverage']['geometryChecks']=sum('error' not in v for v in results.values());r.write(r.OUT/'geometry-verification.json',results);r.write(r.OUT/'catalogue.json',catalogue)
if __name__=='__main__':main()
