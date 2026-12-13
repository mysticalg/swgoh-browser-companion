"""Compare authored donor skin contact with target retarget, no floor fitting."""
import sys,json,math,zlib,struct
sys.dont_write_bytecode=True
from cantina_owned_interactions_export import ROOT,OUT,WORK,read,SocialCPU,port_sample,pose_input,NativePipeline,normalization_port,matrix_port,bda,mat,write,sha
from extract_cantina_assets import transform_maps,mesh_arrays,matrix4,local_matrix
import UnityPy,numpy as np

def run():
    path=__import__('pathlib').Path(r'C:\Program Files\EA Games\SWGoH\SWGoH_Data\resources.assets')
    discovery=read(OUT/'source/discovery.json')
    if sha(path.read_bytes())!=discovery['assetSha256']:raise ValueError('Donor source file drift')
    env=UnityPy.load(str(path));objects=[o for o in env.objects if o.assets_file.name=='resources.assets'];gos={o.path_id:o.read() for o in objects if o.type.name=='GameObject'};trs={o.path_id:o.read() for o in objects if o.type.name in ['Transform','RectTransform']};bygo={v.m_GameObject.m_PathID:v for v in trs.values()};result=[];mathcpu=NativePipeline()
    for actorid,clipid in [(19816,914),(19829,918)]:
        actor=next(o.read() for o in objects if o.path_id==actorid);avatar=actor.m_Avatar.read_typetree();root=bygo[actor.m_GameObject.m_PathID].object_reader.path_id;nodes={}
        def visit(tid,p):
            nodes[tid]=dict(path=p,crc=zlib.crc32(p.encode()),parent=trs[tid].m_Father.m_PathID)
            for c in trs[tid].m_Children:
                name=gos[trs[c.m_PathID].m_GameObject.m_PathID].m_Name;visit(c.m_PathID,p+'/'+name if p else name)
        visit(root,'');tos=dict(avatar['m_TOS']);mapped={}
        for i,crc in enumerate(avatar['m_Avatar']['m_AvatarSkeleton']['data']['m_ID']):
            if i==0:continue
            p=tos.get(crc);matches=[t for t,n in nodes.items() if n['path']==p or (p and n['path'].endswith('/'+p))]
            if len(matches)!=1:raise ValueError('Donor Avatar/source path mismatch')
            mapped[i]=matches[0]
        parts=[]
        for o in objects:
            if o.type.name!='SkinnedMeshRenderer':continue
            rr=o.read();tid=bygo[rr.m_GameObject.m_PathID].object_reader.path_id
            if tid not in nodes or not rr.m_Mesh.m_PathID:continue
            mesh=rr.m_Mesh.read();p,_,_,_,handler=mesh_arrays(mesh);j=np.array(handler.m_BoneIndices,dtype=int).reshape(len(p),-1);w=np.array(handler.m_BoneWeights).reshape(len(p),-1);bones=[v.m_PathID for v in rr.m_Bones];names=[gos[trs[t].m_GameObject.m_PathID].m_Name.lower() for t in bones];mask=np.array([any(w[v,k]>.1 and any(s in names[j[v,k]] for s in ['ankle','ball','foot','toe']) for k in range(4)) for v in range(len(p))]);parts.append(dict(name=rr.m_GameObject.read().m_Name,p=np.c_[p,np.ones(len(p))],j=j,w=w,bones=bones,bp=np.array([matrix4(v) for v in mesh.m_BindPose]),foot=mask))
        cpu=SocialCPU();cpu.context(avatar['m_Avatar']);clip=read(OUT/'source/clips'/f"{discovery['clips'][str(clipid)]['name']}.json");cpu.sample_context(clip);times=[i/120 for i in range(math.ceil(clip['m_MuscleClip']['m_StopTime']*120))]+[clip['m_MuscleClip']['m_StopTime']];samples=[]
        for time in times:
            sample=pose_input(clip,cpu.dense_sample(time),time);pose=cpu.frame(sample,feet_ik=False);props={tid:dict(t=[getattr(trs[tid].m_LocalPosition,k) for k in 'xyz'],q=[getattr(trs[tid].m_LocalRotation,k) for k in 'xyzw'],s=[getattr(trs[tid].m_LocalScale,k) for k in 'xyz']) for tid in nodes}
            for i,tid in mapped.items():props[tid]={k:[pose['avatar'][i][k][c] for c in 'xyzw'[:4 if k=='q' else 3]] for k in ['t','q','s']}
            for d in sample['direct']:
                crc=d['binding']['path'];p=tos.get(crc);matches=[t for t,n in nodes.items() if n['crc']==crc or (p and (n['path']==p or n['path'].endswith('/'+p)))]
                if len(matches)!=1:raise ValueError('Original donor generic path mismatch')
                props[matches[0]][{1:'t',2:'q',3:'s'}[d['binding']['attribute']]]=d['value']
            worlds={}
            for tid,n in nodes.items():
                p=props[tid];m=np.array(matrix_port(p['t'],normalization_port(p['q'],mathcpu.epsilon),p['s'],mathcpu.constants)).reshape(4,4,order='F');worlds[tid]=worlds[n['parent']]@m if n['parent'] in worlds else m
            sole=math.inf
            for part in parts:
                if not part['foot'].any():continue
                matrices=np.array([worlds[t] for t in part['bones']])@part['bp'];skin=np.sum(matrices[part['j']]*part['w'][:,:,None,None],axis=1);points=np.einsum('vij,vj->vi',skin,part['p']);sole=min(sole,float(points[part['foot'],1].min()))
            samples.append(dict(time=time,lowestFootVertexY=sole))
        row=dict(actorPathId=str(actorid),actor=actor.m_GameObject.read().m_Name,avatarPathId=str(actor.m_Avatar.m_PathID),avatarTreeSha256=bda.tree_sha(avatar),clipPathId=str(clipid),clipTreeSha256=bda.tree_sha(clip),nativeFeetIK=False,stage='Original source donor root-local units, no floor shift; original skin/bind matrices and source local transforms',parts=[p['name'] for p in parts],soleRange=[min(s['lowestFootVertexY'] for s in samples),max(s['lowestFootVertexY'] for s in samples)],samples=samples)
        result.append(row);print(row['actor'],row['soleRange'],flush=True)
    write(OUT/'source/donor-contact.json',dict(assetSha256=discovery['assetSha256'],records=result,meaning='Authored native donor skinned foot extrema, not a zero-penetration or contact solver policy. Target differences retained separately.'))
if __name__=='__main__':run()
