"""Additive source-bound social capability; immutable 246 helpers are read-only."""
from pathlib import Path
import sys,os,json,struct,math,zlib,gc
sys.dont_write_bytecode=True
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','UV_THREADPOOL_SIZE']:os.environ[k]='1'
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'assets/cantina-owned-social-roster';WORK=ROOT/'work/cantina-owned-social-roster'
import cantina_owned_interactions_export as native
from cantina_owned_interactions_native import SocialCPU,port_sample,pose_input,f
from roster_room_pose_remaining15_native import NativePipeline,normalization_port,matrix_port,bits
from roster_room_pose_remaining15_recover import node_bindings
from extract_cantina_assets import load_bundle,DEFAULT_CACHE,transform_maps,local_matrix,mesh_arrays
from export_roster_room_source_evidence import glb,mat,sha,write
import numpy as np
BASE=ROOT/'assets/roster-room-source-evidence';DEP=ROOT/'assets/cantina-owned-interactions'
BASE_COMMIT='246ec1ecceb5b039806743d864e70c2678173f46'
CORRECT_MANDO='9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20'
read=lambda p:json.loads(p.read_text())

def source(key,basis):
    """Exact native source hierarchy; never load an old Mando GLB as target."""
    env,bundle,file=load_bundle(DEFAULT_CACHE,'char_'+key+'_pre')
    if sha(bundle.read_bytes())!=basis['sourceBundleSha256']:raise ValueError('Original source bundle drift')
    objects=[o for o in env.objects if o.assets_file.name==file]
    actors=[o.read() for o in objects if o.type.name=='Animator' and o.read().m_GameObject.read().m_Name.lower()=='unit.char_'+key+'_pre']
    if len(actors)!=1:raise ValueError('Exact own Animator missing/ambiguous')
    actor=actors[0];avatar=actor.m_Avatar.read_typetree();gos,trs,bygo,world,active=transform_maps(objects,activate_roots=True);root=bygo[actor.m_GameObject.m_PathID].object_reader.path_id;paths={};ids={}
    def visit(tid,path):
        t=trs[tid];crc=zlib.crc32(path.encode());row=dict(path=path,pathCrc=crc,transformPathId=str(tid),gameObjectPathId=str(t.m_GameObject.m_PathID),bone=gos[t.m_GameObject.m_PathID].m_Name,parentTransformPathId=str(t.m_Father.m_PathID),localMatrix=mat(local_matrix(t)),referenceActorMatrix=mat(np.linalg.inv(world(root))@world(tid)),active=bool(active(t.m_GameObject.m_PathID)))
        paths.setdefault(crc,[]).append(row);ids[tid]=row
        for child in t.m_Children:
            name=gos[trs[child.m_PathID].m_GameObject.m_PathID].m_Name;visit(child.m_PathID,path+'/'+name if path else name)
    visit(root,'')
    return dict(env=env,bundle=bundle,file=file,objects=objects,actor=actor,avatar=avatar,paths=paths,ids=ids,root=root,world=world,trs=trs,gos=gos)

def recover(key,definition,role,ids,probe=False):
    basis=read(BASE/'catalogue.json')['models'][key];prior=read(BASE/'poses'/f'{key}.json');corrected=key=='mandalorian';model=ROOT/('assets/cantina/mandalorian-locomotion/mandalorian.glb' if corrected else f'assets/cantina/avatars/{key}.glb');modelsha=CORRECT_MANDO if corrected else basis['modelSha256']
    if sha(model.read_bytes())!=modelsha:raise ValueError('Exact supported model required; no rebaked Mando or variant substitution')
    s=source(key,basis);avatarsha=native.bda.tree_sha(s['avatar'])
    if avatarsha!=prior['avatarTreeSha256']:raise ValueError('Original target Avatar drift')
    h=s['avatar']['m_Avatar']['m_Human']['data']
    if h['m_HumanBoneIndex'][0]<0 or h['m_HasLeftHand'] or h['m_HasRightHand']:raise ValueError('Original target Human/default-hand path unavailable')
    _,doc,access=glb(model);bindings=node_bindings(s,doc,basis);skins,influence,affecting,rigid=native.bda.source_skins(s,basis);index,avatarids=native.bda.resolution_index(s,influence,affecting);av=s['avatar']['m_Avatar'];mapped={}
    for i,crc in enumerate(av['m_AvatarSkeleton']['data']['m_ID']):
        if i:
            matches=list(index.get(crc,{}).values())
            if len(matches)!=1:raise ValueError('Exact native output path unresolved')
            mapped[i]=int(matches[0][0]['transformPathId'])
    hierarchy=list(s['ids'].values());order=list(s['ids']);by_node={r['nodeIndex']:int(r['transformPathId']) for r in bindings};rest={tid:dict(position=[getattr(s['trs'][tid].m_LocalPosition,k) for k in 'xyz'],quaternion=[getattr(s['trs'][tid].m_LocalRotation,k) for k in 'xyzw'],scale=[getattr(s['trs'][tid].m_LocalScale,k) for k in 'xyz']) for tid in order}
    for row in hierarchy:row['restTRS']=rest[int(row['transformPathId'])]
    N=np.array(basis['exportNormalizationMatrix']).reshape(4,4,order='F');Ni=np.linalg.inv(N);M=np.array(basis['nativeRootWorldMatrix']).reshape(4,4,order='F');Mi=np.linalg.inv(M);parts=[];maxerror=0.;skin_proofs=[]
    original={}
    for o in s['objects']:
        if o.type.name!='SkinnedMeshRenderer':continue
        rr=o.read();name=rr.m_GameObject.read().m_Name
        if name in {p['renderer'] for p in skins}:
            pos,_,_,_,handler=mesh_arrays(rr.m_Mesh.read());original[name]=(pos,np.asarray(handler.m_BoneIndices,dtype=int).reshape(len(pos),-1),np.asarray(handler.m_BoneWeights).reshape(len(pos),-1))
    for ni,node in enumerate(doc['nodes']):
        if 'mesh' not in node:continue
        if 'skin' not in node:raise ValueError('Unbound static renderer unsupported')
        primitive=doc['meshes'][node['mesh']]['primitives'][0];p=access(primitive['attributes']['POSITION']).astype(float);j=access(primitive['attributes']['JOINTS_0']).astype(int);w=access(primitive['attributes']['WEIGHTS_0']).astype(float);skin=doc['skins'][node['skin']];tids=[by_node[n] for n in skin['joints']];bp=access(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1).astype(float);body=next((r for r in skins if r['renderer']==node['name']),None)
        if body:
            palette={int(b['transformPathId']):b for b in body['bones']};bones=[palette[t] for t in tids];original_bp=np.array([b['originalBindMatrix'] for b in bones]).reshape(-1,4,4).transpose(0,2,1);references=np.array([b['referenceActorMatrix'] for b in bones]).reshape(-1,4,4).transpose(0,2,1)
            if corrected:
                error=float(np.max(np.abs(p-original[node['name']][0])))
                if np.max(np.abs(bp-original_bp))>1e-7:raise ValueError('Corrected original inverse binds differ')
                positions=p
            else:
                K=references@original_bp;weighted=np.sum(K[j]*w[:,:,None,None],axis=1);positions=np.einsum('vij,vj->vi',np.linalg.inv(weighted),np.c_[p,np.ones(len(p))]@Ni.T)[:,:3];error=float(np.max(np.abs(positions-original[node['name']][0])));bp=original_bp
            if error>3e-6:raise ValueError('Original source vertices differ')
            maxerror=max(maxerror,error);source_pos,source_j,source_w=original[node['name']];source_bones=[b['transformPathId'] for b in body['bones']]
            maxweight=0.
            for i in range(len(p)):
                old={};new={}
                for k in range(4):
                    name=source_bones[source_j[i,k]];old[name]=old.get(name,0)+source_w[i,k];name=str(tids[j[i,k]]);new[name]=new.get(name,0)+w[i,k]
                maxweight=max(maxweight,max(abs(old.get(n,0)-new.get(n,0)) for n in old.keys()|new.keys()))
            if maxweight>1e-7:raise ValueError('Original semantic skin weights differ')
            skin_proofs.append(dict(renderer=node['name'],positionMaxError=error,semanticWeightMaxError=maxweight,originalPositionsSha256=body['originalPositionsSha256']))
        else:positions=p
        names=[s['ids'][tid]['bone'].lower() for tid in tids];foot=np.array([any(w[i,k]>.1 and any(n in names[j[i,k]] for n in ['ankle','ball','foot','toe']) for k in range(4)) for i in range(len(p))]) if body else np.zeros(len(p),bool)
        parts.append(dict(name=node['name'],node=ni,p=np.c_[positions,np.ones(len(p))],j=j,w=w,bp=bp,tids=tids,body=bool(body),foot=foot))
    cpu=SocialCPU();cpu.context(av);mathcpu=NativePipeline();clips={};goldens=[];discovery=read(DEP/'source/discovery.json')
    for clipid in ids:
        meta=discovery['clips'][str(clipid)];clip=read(DEP/'source/clips'/f"{meta['name']}.json")
        if native.bda.tree_sha(clip)!=meta['treeSha256']:raise ValueError('Immutable donor clip drift')
        duration=clip['m_MuscleClip']['m_StopTime'];times=sorted(set([f(duration*i/12) for i in range(13)] if probe else [f(i/120) for i in range(math.ceil(duration*120))]+[duration]));cpu.sample_context(clip);binary=bytearray();mn=np.full(3,np.inf);mx=-mn;footrange=[math.inf,-math.inf];propmin=np.full(3,np.inf);propmax=-propmin;frames=[];generic=[];roots=[]
        for fi,time in enumerate(times):
            values=cpu.dense_sample(time)
            if bits(values)!=bits(port_sample(clip,time)):raise ValueError('Native scalar mismatch')
            sample=pose_input(clip,values,time);pose=cpu.frame(sample,feet_ik=False);props={t:{k:list(v) for k,v in p.items()} for t,p in rest.items()};roots.append(list(sample['body']['t'].values()))
            for i,tid in mapped.items():props[tid]={name:[pose['avatar'][i][k][c] for c in 'xyzw'[:4 if k=='q' else 3]] for name,k in [('position','t'),('quaternion','q'),('scale','s')]}
            direct=[]
            for d in sample['direct']:
                r=native.bda.resolve_binding(d['binding'],d['value'],s,index,avatarids,influence,affecting);direct.append(r)
                if r['status']=='bound':props[int(r['transformPathId'])][r['property']]=d['value']
            if fi==0:generic=direct
            local=[];worlds={}
            for tid in order:
                p=props[tid];m=matrix_port(p['position'],normalization_port(p['quaternion'],mathcpu.epsilon),p['scale'],mathcpu.constants)
                if fi in [0,len(times)//2,len(times)-1] and bits(m)!=bits(mathcpu.trs(p['position'],p['quaternion'],p['scale'])['nativeLocalMatrix']):raise ValueError('Native hierarchy matrix mismatch')
                local.extend(m);parent=int(s['ids'][tid]['parentTransformPathId']);m=np.array(m).reshape(4,4,order='F');worlds[tid]=worlds[parent]@m if parent in worlds else m
            if not np.isfinite(local).all():raise ValueError('Nonfinite native matrix')
            blob=struct.pack('<'+'f'*len(local),*local);binary.extend(blob);bounds=[]
            for part in parts:
                matrices=np.array([Mi@worlds[t] for t in part['tids']])@part['bp'];weighted=np.sum(matrices[part['j']]*part['w'][:,:,None,None],axis=1);points=np.einsum('vij,vj->vi',weighted,part['p'])[:,:3];points[:,2]*=-1;lo=points.min(0);hi=points.max(0);mn=np.minimum(mn,lo);mx=np.maximum(mx,hi)
                if part['body'] and part['foot'].any():
                    sole=float(points[part['foot'],1].min());footrange=[min(footrange[0],sole),max(footrange[1],sole)]
                if not part['body']:propmin=np.minimum(propmin,lo);propmax=np.maximum(propmax,hi)
                bounds.append(dict(nodeIndex=part['node'],renderer=part['name'],min=lo.tolist(),max=hi.tolist()))
            if fi in [0,len(times)//6,len(times)//3,len(times)//2,len(times)*2//3,len(times)*5//6,len(times)-1]:frames.append(dict(index=fi,time=time,bounds=bounds));goldens.append(dict(clipPathId=str(clipid),time=time,sourceSampleReference=f'assets/cantina-owned-interactions/source/{"ahsoka" if role=="left" else "vader"}-native-goldens.json',avatar=pose['avatar'],localMatricesSha256=sha(blob)))
        filename=f'{key}-{clipid}.f32';OUT.mkdir(parents=True,exist_ok=True);(OUT/filename).write_bytes(binary);clips[str(clipid)]=dict(name=clip['m_Name'],clipTreeSha256=meta['treeSha256'],sourceClipFile=f'assets/cantina-owned-interactions/source/clips/{meta["name"]}.json',duration=duration,times=times,frameCount=len(times),matrixCount=len(order),file=filename,sha256=sha(binary),sampleHz=None if probe else 120,scalarComparisons=len(times)*cpu.sample_count,scalarMaxUlpError=0,feetIK=False,genericBindings=generic,lowestFootVertexY=footrange,heldObjectBounds=dict(min=propmin.tolist(),max=propmax.tolist()),bounds=dict(min=mn.tolist(),max=mx.tolist()),rootTBounds=dict(min=np.min(roots,0).tolist(),max=np.max(roots,0).tolist()),frames=frames)
        print(key,clipid,'frames',len(times),'feet',footrange,'held min',propmin.tolist(),flush=True)
    row=dict(schema='cantina-owned-interaction-target/v1',definition=definition,modelKey=key,role=role,modelFile=str(model.relative_to(ROOT)).replace('\\','/'),modelSha256=modelsha,sourceBundleSha256=basis['sourceBundleSha256'],avatarTreeSha256=avatarsha,avatarPathId=str(s['actor'].m_Avatar.m_PathID),ownControllerTreeSha256=native.bda.tree_sha(s['actor'].m_Controller.read_typetree()),sourceSkinReceiptSha256=sha((BASE/'poses'/f'{key}.json').read_bytes()),sourceSkinReceiptFile=f'assets/roster-room-source-evidence/poses/{key}.json',basisReceiptSha256=basis['receiptSha256'],sourceBasisFile='assets/roster-room-source-evidence/catalogue.json',sourceSkinMode='corrected-original-positions-and-binds' if corrected else 'restore-original-weighted-skin-before-playback',correctedModelDependency='assets/cantina/mandalorian-locomotion/manifest.json' if corrected else None,nativeHumanScale=h['m_Scale'],exportNormalizationMatrix=basis['exportNormalizationMatrix'],nativeRootWorldMatrix=basis['nativeRootWorldMatrix'],modelToNativeMatrix=basis['modelToNativeMatrix'],originalSkinRestorationMaxCoordinateError=maxerror,skinProofs=skin_proofs,hierarchy=hierarchy,exportNodeBindings=bindings,clips=clips,matrixSpace='Original Unity source-local column-major matrices. Preserve source N at actor root, native weighted skin and per-model modelToNativeMatrix; no added normalization.',nativeLimits='Source-backed foreign Humanoid body/default-hand retarget; no target own-controller membership, clip fingers, physical contact or full Animator/blend graph claim.',enabled=not probe)
    write(OUT/f'{key}.json',row);write(OUT/'source'/f'{key}-native-goldens.json',goldens);write(OUT/'source'/f'{key}-avatar.json',s['avatar']);return row

def probe_luke():
    old=native.OUT;native.OUT=WORK/'luke-left-probe';native.OUT.mkdir(parents=True,exist_ok=True)
    try:
        native.recover('luke_ep4','LUKESKYWALKER','left',[912,914,915,916,917],probe=True)
        r=native.read(native.OUT/'luke_ep4.json')
        for id,c in r['clips'].items():print(id,'held object',c['heldObjectBounds'],'feet',c['lowestFootVertexY'],flush=True)
    finally:native.OUT=old

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    basecatalogue=DEP/'catalogue.json'
    if sha(basecatalogue.read_bytes())!='167dd8155c1c1f8371264cd21d607b9fce0dbe7f0d3a62a4c2fbb8f8d48cbc0b':raise ValueError('Immutable 246 catalogue drift')
    modelmap=read(ROOT/'work/roster-room-source-evidence/primary-6edcebc3/extracted/assets/cantina/roster-models.json')['units']
    expected={'JEDIKNIGHTCONSULAR':'jediconsular','LUKESKYWALKER':'luke_ep4','JEDIKNIGHTLUKE':'luke_jediknight'}
    if any(modelmap.get(k)!=v for k,v in expected.items()):raise ValueError('Pinned UnitDef/model identity drift')
    records={}
    for key,definition,role,ids in [('luke_ep4','LUKESKYWALKER','left',[912,914]),('luke_jediknight','JEDIKNIGHTLUKE','right',[913,918])]:
        row=read(OUT/f'{key}.json') if '--metadata' in sys.argv else recover(key,definition,role,ids)
        if not row['enabled']:raise ValueError('Diagnostic probe cannot be published as enabled capability')
        row['referenceAnatomicalHeight']=read(BASE/'catalogue.json')['models'][key]['body']['height']
        row['nativeHumanBoneIndex']=read(OUT/'source'/f'{key}-avatar.json')['m_Avatar']['m_Human']['data']['m_HumanBoneIndex']
        write(OUT/f'{key}.json',row)
        goldpath=OUT/'source'/f'{key}-native-goldens.json';gold=read(goldpath)
        gold=[dict(clipPathId=g['clipPathId'],time=g['time'],sourceSampleReference=f'assets/cantina-owned-interactions/source/{"ahsoka" if role=="left" else "vader"}-native-goldens.json',avatar=g['avatar'],localMatricesSha256=g['localMatricesSha256']) for g in gold]
        write(goldpath,gold)
        record={k:row[k] for k in ['definition','modelKey','role','modelSha256','sourceBundleSha256','avatarTreeSha256','sourceSkinReceiptSha256','enabled']};record.update(file=f'{key}.json',sha256=sha((OUT/f'{key}.json').read_bytes()));records[key]=record;gc.collect()
    # Exact rejection, not a replacement Human schema for a Generic Avatar.
    basis=read(BASE/'catalogue.json')['models']['jediconsular'];s=source('jediconsular',basis);h=s['avatar']['m_Avatar']['m_Human']['data'];consular=dict(definition='JEDIKNIGHTCONSULAR',modelKey='jediconsular',modelSha256=basis['modelSha256'],sourceBundleSha256=basis['sourceBundleSha256'],avatarTreeSha256=native.bda.tree_sha(s['avatar']),humanBoneIndex=h['m_HumanBoneIndex'],reason='Original own Avatar has all 25 HumanBoneIndex entries -1. Shared Humanoid body channels have no valid native target mapping; Generic own idles elsewhere are separate.',enabled=False)
    mando_path=WORK/'mando-right-probe/mandalorian.json'
    if not mando_path.exists():
        old=globals()['OUT'];globals()['OUT']=mando_path.parent
        try:recover('mandalorian','THEMANDALORIAN','right',[913,918],probe=True)
        finally:globals()['OUT']=old
    mando=read(mando_path);mando_rejection={k:mando[k] for k in ['definition','modelKey','modelSha256','avatarTreeSha256','sourceBundleSha256','skinProofs','sourceSkinMode']};mando_rejection.update(enabled=False,samplesPerClip=13,lowestFootVertexY={i:r['lowestFootVertexY'] for i,r in mando['clips'].items()},reason='Exact corrected 0a rig tested, not old rebaked model. Source standing state feetIK=false native retarget probe has both-foot lower-envelope lifts up to 0.097001 source units; target-specific standing contact/time policy not proved. No floor shift, fitted IK override or joint edit enabled. This is not a new locomotion audit.')
    dependency=dict(commit=BASE_COMMIT,catalogue='assets/cantina-owned-interactions/catalogue.json',catalogueSha256=sha(basecatalogue.read_bytes()),runtime='assets/cantina-owned-interactions/player.js',runtimeSha256=sha((DEP/'player.js').read_bytes()),nativeSampler='tools/cantina_owned_interactions_native.py',nativeSamplerSha256=sha((ROOT/'tools/cantina_owned_interactions_native.py').read_bytes()),sourceClips={str(i):dict(file=f'assets/cantina-owned-interactions/source/clips/{read(DEP/"source/discovery.json")["clips"][str(i)]["name"]}.json',treeSha256=read(DEP/'source/discovery.json')['clips'][str(i)]['treeSha256']) for i in [912,913,914,918]})
    write(OUT/'source/rejections.json',dict(consular=consular,mandalorian=mando_rejection,han=dict(enabled=False,reason='Generic target Human mapping absent; immutable 246 rejection reused, no Human forcing or new Han search.')))
    evidence={str(p.relative_to(OUT)).replace('\\','/'):sha(p.read_bytes()) for p in sorted((OUT/'source').glob('*.json'))}
    write(OUT/'catalogue.json',dict(schema='cantina-owned-social-roster/v1',baseCommit=BASE_COMMIT,dependency=dependency,records=records,evidence=evidence,unitBindings=expected,ownership='Source capability is not account membership. Caller must separately prove current confirmed ownership for every actor; JEDIKNIGHTLUKE ownership is not asserted by this fixture.',coordination='Immutable 246 player: opposite original source roles; app-authored 1s idle / full 6.166666985s interaction01 / 1s idle. No native pair FSM or transition-blend parity.',limitations=['No table, sitting, drink, hand contact or clip-driven fingers claim.','Original source state feetIK=false; native foot overlap retained without floor fitting.','Consular/Han unavailable for shared Human path; corrected Mando tested but disabled for standing contact.','No source/target species height normalization or outer room scaling applied here.']))

def report():
    cat=read(OUT/'catalogue.json');browser=read(WORK/'visual-proof/browser-proof.json');targets={key:read(OUT/r['file']) for key,r in cat['records'].items()}
    if browser['errors'] or browser['rejected']:raise ValueError('Browser validation did not pass')
    for key,r in cat['records'].items():
        if sha((OUT/r['file']).read_bytes())!=r['sha256']:raise ValueError('Target receipt changed')
    proof=dict(baseCommit=BASE_COMMIT,catalogueSha256=sha((OUT/'catalogue.json').read_bytes()),supportedDefinitions=[r['definition'] for r in targets.values()],frames=sum(c['frameCount'] for r in targets.values() for c in r['clips'].values()),nativeScalarComparisons=sum(c['scalarComparisons'] for r in targets.values() for c in r['clips'].values()),maxScalarUlpError=0,nativeGoldenReplayFrames=28,originalSourceGeometryComparison='Focused test independently evaluates installed original weighted body and rigid weapon geometry over every complete exported cycle',browserProofSha256=sha((WORK/'visual-proof/browser-proof.json').read_bytes()),browserMaxSourceBoundsError=max(f['maxOriginalBoundsError'] or 0 for state in browser['evidence'] for f in state['frames']),browserRequestCount=len(browser['requests']),browserErrors=browser['errors'],externalOrNonGET=browser['rejected'],ownership='Source capability only; actual owned scene coverage is parent-measured',children='Browser capture awaits browser.close and server.close in finally; no persistent owned process')
    write(WORK/'verification.json',proof);print(json.dumps(proof,indent=2))

if __name__=='__main__':
    if '--probe-luke' in sys.argv:probe_luke()
    elif '--report' in sys.argv:report()
    else:main()
