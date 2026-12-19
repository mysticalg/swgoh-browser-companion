"""Serial, read-only native source evidence; never exports/publishes models."""
from pathlib import Path
import os,sys,json,hashlib,struct,argparse,gc,re,time,inspect
sys.dont_write_bytecode=True
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','UV_THREADPOOL_SIZE','GOMAXPROCS','RAYON_NUM_THREADS']:os.environ[k]='1'
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT/'work/roster-room-source-evidence';OUT=ROOT/'assets/roster-room-source-evidence'
sys.path.insert(0,str(ROOT/'work/python'))
import numpy as np
from extract_cantina_assets import load_bundle,DEFAULT_CACHE,transform_maps,renderer_parts,Glb,mesh_arrays,matrix4,local_matrix
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)
def write(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
def mat(m):return np.asarray(m).reshape(16,order='F').tolist()
F=np.diag([1.,1.,-1.,1.])
class GeometryOnly(Glb):
    def material(self,m):return 0
def glb(p):
    b=p.read_bytes()
    if struct.unpack_from('<4sII',b)!=(b'glTF',2,len(b)):raise ValueError('Invalid exact GLB')
    size,kind=struct.unpack_from('<I4s',b,12)
    if kind!=b'JSON':raise ValueError('Missing GLB JSON')
    d=json.loads(b[20:20+size]);start=28+size
    def values(i):
        a=d['accessors'][i];v=d['bufferViews'][a['bufferView']]
        if v.get('byteStride'):raise ValueError('Interleaved asset needs a separate recipe')
        n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
        return np.frombuffer(b,dtype={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']],count=a['count']*n,offset=start+v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,n)
    return b,d,values
def node_worlds(d):
    parents={c:i for i,n in enumerate(d['nodes']) for c in n.get('children',[])};worlds={}
    def world(i):
        if i in worlds:return worlds[i]
        n=d['nodes'][i]
        if 'matrix' not in n:raise ValueError('Native exporter matrix recipe required')
        m=np.array(n['matrix']).reshape(4,4,order='F');worlds[i]=world(parents[i])@m if i in parents else m;return worlds[i]
    return parents,world
def source_rows(slug):
    env,path,file=load_bundle(DEFAULT_CACHE,'char_'+slug+'_pre',include_animation=False);objects=[o for o in env.objects if o.assets_file.name==file]
    gos,trs,by_go,world,active=transform_maps(objects,activate_roots=True);root=None;root_id=None
    for o in objects:
        if o.type.name!='GameObject':continue
        for ptr in gos[o.path_id].m_Components:
            c=ptr.read()
            if type(c).__name__=='SkinnedMeshRenderer' and c.m_RootBone.m_PathID:
                t=trs.get(c.m_RootBone.m_PathID)
                while t and t.m_Father.m_PathID in trs:t=trs[t.m_Father.m_PathID]
                root_id=t.object_reader.path_id if t else None;root=world(root_id) if t else np.eye(4);break
        if root is not None:break
    if root is None:
        t=next((t for t in trs.values() if not t.m_Father.m_PathID),None);root_id=t.object_reader.path_id if t else None;root=world(root_id) if t else np.eye(4)
    parts=renderer_parts(env,file,gos,by_go,world,active,GeometryOnly(),character_root=root)
    return env,path,file,objects,gos,trs,by_go,world,root,root_id,parts
def role(name):
    s=name.lower()
    if re.search(r'(^|[_.])(fx|vfx|shadow|spark|glow|beam|effect|saberblade|sbrblade)([_.0-9]|$)',s):return 'effect'
    if re.search(r'(^|[_.])(wpn|rfl|pst|swd|sbr|stf|weapon|blaster|lightsaber|saber|staff|gun)([_.0-9]|$)',s):return 'weapon-or-prop'
    if 'cape' in s:return 'costume-cape'
    return 'body-candidate'
def verify_one(slug,path):
    b,d,values=glb(path);extra=d.get('asset',{}).get('extras',{})
    if extra.get('sourceBundle','').lower()!='char_'+slug.lower()+'_pre':raise ValueError('Source bundle identity mismatch')
    env,bundle,file,objects,gos,trs,by_go,world,M,root_id,parts=source_rows(slug)
    if not parts:raise ValueError('No original visible geometry')
    allp=np.concatenate([p[0] for p in parts]).astype(np.float64);lo=allp.min(0);hi=allp.max(0);height=max(.1,float(hi[1]-lo[1]));s=1.75/height;center=np.array([(lo[0]+hi[0])/2,lo[1],(lo[2]+hi[2])/2]);N=np.diag([s,s,-s,1.]);N[:3,3]=[-center[0]*s,-center[1]*s,center[2]*s];to_native=F@M@np.linalg.inv(N)
    needed=set()
    for p in parts:
        for bone in (p[5] or {}).get('bones',[]):
            while bone in trs and bone not in needed:needed.add(bone);bone=trs[bone].m_Father.m_PathID
    parents,gw=node_worlds(d);bone_error=0;paths={};mapped={}
    def source_path(id):
        t=trs[id];name=gos[t.m_GameObject.m_PathID].m_Name;parent=t.m_Father.m_PathID
        return source_path(parent)+'/'+name if parent in trs else name
    for id in trs:paths.setdefault(source_path(id),[]).append(id)
    def exported_path(i):
        name=d['nodes'][i].get('extras',{}).get('nativeBoneName')
        return exported_path(parents[i])+'/'+name if i in parents else name
    for i,node in enumerate(d['nodes']):
        if 'nativeBoneName' not in node.get('extras',{}):continue
        candidates=paths.get(exported_path(i),[])
        if len(candidates)!=1:raise ValueError('Ambiguous or missing exact native bone path')
        id=candidates[0];mapped[i]=id
        bone_error=max(bone_error,float(np.abs(gw(i)-N@np.linalg.inv(M)@world(id)).max()))
    if not needed.issubset(set(mapped.values())):raise ValueError('Missing positive-weight native bone')
    if bone_error>2e-7:raise ValueError('Native reference bone matrix mismatch')
    source_facts=[];body=[];soles=[];heads=[];max_error=0;skin_error=0
    mesh_nodes=[(i,n) for i,n in enumerate(d['nodes']) if 'mesh' in n]
    if len(mesh_nodes)!=len(parts):raise ValueError('Exact source renderer count mismatch')
    for p,(index,node) in zip(parts,mesh_nodes):
        positions,normals,uvs,submeshes,name,skin=p[:6]
        if node['name']!=name:raise ValueError('Renderer order/source name mismatch')
        mesh=d['meshes'][node['mesh']];primitive=mesh['primitives'][0];actual=values(primitive['attributes']['POSITION']);expected=((positions.astype(np.float64)-center)*s).astype(np.float32);expected[:,2]*=-1
        if actual.shape!=expected.shape or not np.array_equal(actual,expected):raise ValueError('Original source geometry / normalization recipe mismatch: '+name)
        source_native=(F@M@np.column_stack([positions,np.ones(len(positions))]).T).T[:,:3];restored=(to_native@np.column_stack([actual,np.ones(len(actual))]).T).T[:,:3];error=float(np.abs(source_native-restored).max());max_error=max(max_error,error)
        source_skin=[]
        if skin:
            sk=d['skins'][node['skin']];actual_bones=[mapped[i] for i in sk['joints']]
            ib=values(sk['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1);expected_ib=np.array([np.linalg.inv(N@np.linalg.inv(M)@world(id)) for id in actual_bones],dtype=np.float32)
            e=float(np.abs(ib-expected_ib).max());skin_error=max(skin_error,e)
            ai=values(primitive['attributes']['JOINTS_0']);aw=values(primitive['attributes']['WEIGHTS_0'])
            source_weights=np.zeros_like(aw);source_weights[:,:skin['weights'].shape[1]]=skin['weights']
            if e>1e-6 or not np.allclose(aw,source_weights,rtol=0,atol=1e-7):raise ValueError('Original source skin/bind recipe mismatch')
            for k in range(4):
                if k>=skin['indices'].shape[1]:
                    if (aw[:,k]>0).any():raise ValueError('Unproved nonzero extra skin influence')
                    continue
                positive=aw[:,k]>0;actual_ids=np.asarray(actual_bones,dtype=np.int64)[ai[:,k].astype(int)];source_ids=np.asarray(skin['bones'],dtype=np.int64)[skin['indices'][:,k]]
                if not np.array_equal(actual_ids[positive],source_ids[positive]):raise ValueError('Positive-weight original source bone mismatch')
            source_skin=[gos[trs[id].m_GameObject.m_PathID].m_Name for id in skin['bones']]
        r=role(name);mask=np.ones(len(positions),dtype=bool)
        if skin:
            excluded=np.array([role(n) in ['weapon-or-prop','costume-cape','effect'] or 'wpnjnt' in n.lower() or 'cape' in n.lower() for n in source_skin]);mask=(skin['weights']*excluded[skin['indices']]).sum(1)<.5
        if r=='body-candidate':
            body.extend(source_native[mask])
            if skin:
                for target,pattern in [(soles,r'(ankle|ball|foot|toe)'),(heads,r'(head|skull)')]:
                    semantic=np.array([bool(re.search(pattern,n,re.I)) for n in source_skin]);pick=mask&((skin['weights']*semantic[skin['indices']]).sum(1)>.5);target.extend(source_native[pick])
        source_facts.append(dict(name=name,role=r,vertices=len(positions),positionSha256=sha(actual.astype('<f4').tobytes()),sourceBakedPositionSha256=sha(positions.astype('<f4').tobytes()),nativeBounds=dict(min=source_native.min(0).tolist(),max=source_native.max(0).tolist()),skinBones=source_skin))
    if not body:raise ValueError('No defensible body renderer envelope')
    body=np.asarray(body);sole_y=float(np.asarray(soles)[:,1].min()) if len(soles) else float(body[:,1].min());head_y=float(np.asarray(heads)[:,1].max()) if len(heads) else float(body[:,1].max())
    animators=[]
    for o in objects:
        if o.type.name!='Animator':continue
        a=o.read()
        if a.m_GameObject.read().m_Name.lower()!='unit.char_'+slug.lower()+'_pre':continue
        row=dict(name=a.m_GameObject.read().m_Name,pathId=str(o.path_id),avatarPathId=str(a.m_Avatar.m_PathID),controllerPathId=str(a.m_Controller.m_PathID))
        if a.m_Avatar.m_PathID:
            av=a.m_Avatar.read_typetree();row.update(avatarTreeSha256=sha(json.dumps(av,sort_keys=True).encode()),hasHumanoid=any(i>=0 for i in av.get('m_Avatar',{}).get('m_Human',{}).get('data',{}).get('m_HumanBoneIndex',[])),referencePoseSha256=sha(canon(av.get('m_Avatar',{}).get('m_AvatarSkeletonPose',{})).encode()))
        if a.m_Controller.m_PathID:row['controllerTreeSha256']=sha(json.dumps(a.m_Controller.read_typetree(),sort_keys=True).encode())
        animators.append(row)
    rec=dict(version=1,modelKey=slug,modelSha256=sha(b),sourceBundle='char_'+slug+'_pre',sourceBundleSha256=sha(bundle.read_bytes()),sourceAssetsFile=file,sourceRootPathId=str(root_id),nativeBasis='unity-prefab-authoring-units-v1',modelToNativeMatrix=mat(to_native),nativeRootWorldMatrix=mat(M),exportNormalizationMatrix=mat(N),exporterNormalizationScale=s,sourceFullEnvelopeHeight=height,proof=dict(recipe='normalize-visible-envelope-1.75/rebake-inverse-current-v2',positionAccessorsExact=True,referenceBoneMaxError=bone_error,inverseBindMaxError=skin_error,nativeReconstructionMaxError=max_error),body=dict(bounds=dict(min=body.min(0).tolist(),max=body.max(0).tolist()),soleY=sole_y,headY=head_y,height=head_y-sole_y,soleMethod='native ankle/ball/foot/toe-dominant body vertices' if len(soles) else 'native body renderer envelope',headMethod='native head/skull-dominant body vertices' if len(heads) else 'native body renderer envelope'),renderers=source_facts,animators=animators,pose=dict(staticReference='source-proven original prefab reference geometry and hierarchy',naturalIdleVerified=False,dynamicSkin='Legacy rebaked/inverse-current recipe; reference agreement does not certify native deformation at a different pose'),roomConversion='No Modern/Classic room multiplier inferred; parent chooses a common conversion for this native basis')
    return rec
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--only');p.add_argument('--limit',type=int,default=0);args=p.parse_args();os.chdir(ROOT);WORK.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    inventory=json.loads((ROOT/'assets/cantina/avatars.json').read_text());wanted=args.only.split(',') if args.only else inventory['models'];rows={};fail={}
    for slug in wanted[:args.limit or None]:
        try:
            row=verify_one(slug,ROOT/'assets/cantina/avatars'/f'{slug}.glb');rows[slug]=row;write(WORK/'verified'/f'{slug}.json',row);print(slug,round(row['body']['height'],5),row['modelSha256'][:12],flush=True)
        except Exception as e:fail[slug]=str(e);print('PENDING',slug,str(e),flush=True)
        gc.collect()
    write(WORK/'local-proof.json',dict(models=rows,pending=fail,inventorySha256=sha((ROOT/'assets/cantina/avatars.json').read_bytes())))
if __name__=='__main__':main()
