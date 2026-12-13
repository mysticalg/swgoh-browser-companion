"""Export two pinned original Humanoid standing-role capabilities, no GLBs."""
import sys,os,json,struct,math,hashlib,gc
from pathlib import Path
sys.dont_write_bytecode=True
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','UV_THREADPOOL_SIZE']:os.environ[k]='1'
from cantina_owned_interactions_native import SocialCPU,port_sample,pose_input,f
import roster_room_pose_gaps_recover as bda
from roster_room_pose_remaining15_recover import node_bindings
from roster_room_pose_remaining15_native import NativePipeline,normalization_port,matrix_port,bits,image,disasm,ENGINE_SHA
from export_roster_room_source_evidence import glb,mat,sha,write
from extract_cantina_assets import mesh_arrays
import numpy as np
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'assets/cantina-owned-interactions';WORK=ROOT/'work/cantina-owned-interactions';BASE=ROOT/'assets/roster-room-source-evidence'
SOURCE=OUT
read=lambda p:json.loads(p.read_text())

def recover(key,definition,role,ids,probe=False):
    basis=read(BASE/'catalogue.json')['models'][key];prior=read(BASE/'poses'/f'{key}.json');s=bda.source(basis);_,doc,access=glb(ROOT/'assets/cantina/avatars'/f'{key}.glb');bindings=node_bindings(s,doc,basis);skins,influence,affecting,rigid=bda.source_skins(s,basis);idx,avatar_ids=bda.resolution_index(s,influence,affecting)
    if bda.tree_sha(s['avatar'])!=prior['avatarTreeSha256']:raise ValueError('Pinned target Avatar drift')
    h=s['avatar']['m_Avatar']['m_Human']['data']
    if h['m_HumanBoneIndex'][0]<0 or h['m_HasLeftHand'] or h['m_HasRightHand']:raise ValueError('This bounded target body/default-hand path does not cover target')
    cpu=SocialCPU();cpu.context(s['avatar']['m_Avatar']);mathcpu=NativePipeline();av=s['avatar']['m_Avatar'];av_nodes=[]
    for i,crc in enumerate(av['m_AvatarSkeleton']['data']['m_ID']):
        if i==0:continue
        matches=list(idx.get(crc,{}).values())
        if len(matches)!=1:raise ValueError('Native Avatar output lacks exact source path '+str(crc))
        av_nodes.append((i,int(matches[0][0]['transformPathId'])))
    hierarchy=list(s['ids'].values());order=list(s['ids']);bytid={tid:i for i,tid in enumerate(order)};node_sources={r['nodeIndex']:int(r['transformPathId']) for r in bindings};rest={tid:dict(position=[getattr(s['trs'][tid].m_LocalPosition,k) for k in 'xyz'],quaternion=[getattr(s['trs'][tid].m_LocalRotation,k) for k in 'xyzw'],scale=[getattr(s['trs'][tid].m_LocalScale,k) for k in 'xyz']) for tid in order}
    for tid in order:hierarchy[bytid[tid]]['restTRS']=rest[tid]
    renderers=[];N=np.array(basis['exportNormalizationMatrix']).reshape(4,4,order='F');Ni=np.linalg.inv(N);M=np.array(basis['nativeRootWorldMatrix']).reshape(4,4,order='F');F=np.diag([1,1,-1,1]);max_restore=0
    # Decode exact GLB positions, undo old weighted-reference rebake, compare
    # independently against original installed source mesh coordinates.
    source_meshes={}
    for o in s['objects']:
        if o.type.name!='SkinnedMeshRenderer':continue
        rr=o.read();name=rr.m_GameObject.read().m_Name
        if name not in {r['renderer'] for r in skins}:continue
        p,_,_,_,handler=mesh_arrays(rr.m_Mesh.read());source_meshes[name]=p
    for ni,node in enumerate(doc['nodes']):
        if 'mesh' not in node:continue
        if 'skin' not in node:raise ValueError('Static unbound renderer not covered')
        primitive=doc['meshes'][node['mesh']]['primitives'][0];p=access(primitive['attributes']['POSITION']).astype(float);j=access(primitive['attributes']['JOINTS_0']).astype(int);w=access(primitive['attributes']['WEIGHTS_0']).astype(float);skin=doc['skins'][node['skin']];tids=[node_sources[n] for n in skin['joints']];bp=access(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1).astype(float);source=next((r for r in skins if r['renderer']==node['name']),None)
        if source:
            smap={int(v['transformPathId']):v for v in source['bones']};bones=[smap[t] for t in tids];original=np.array([v['originalBindMatrix'] for v in bones]).reshape(-1,4,4).transpose(0,2,1);reference=np.array([v['referenceActorMatrix'] for v in bones]).reshape(-1,4,4).transpose(0,2,1);K=reference@original;weighted=np.sum(K[j]*w[:,:,None,None],axis=1);pN=np.c_[p,np.ones(len(p))]@Ni.T;original_p=np.einsum('vij,vj->vi',np.linalg.inv(weighted),pN)[:,:3];error=float(np.max(np.abs(original_p-source_meshes[node['name']])));max_restore=max(max_restore,error)
            if error>3e-6:raise ValueError('Original weighted-skin restoration differs '+str(error))
            positions=np.c_[original_p,np.ones(len(p))];bp=original
        else:
            # Original rigid props are synthetic one-bone export skins. Preserve
            # every original attachment/inverse-reference matrix unchanged.
            positions=np.c_[p,np.ones(len(p))]
        bone_names=[s['ids'][t]['bone'].lower() for t in tids];foot=np.array([any(w[v,k]>.1 and any(n in bone_names[j[v,k]] for n in ['ankle','ball','foot','toe']) for k in range(4)) for v in range(len(p))]) if source else np.zeros(len(p),dtype=bool)
        renderers.append(dict(name=node['name'],node=ni,p=positions,j=j,w=w,bp=bp,tids=tids,foot=foot,body=bool(source)))
    clips={};allgoldens=[]
    for clipid in ids:
        discovery=read(SOURCE/'source/discovery.json');meta=discovery['clips'][str(clipid)];clip=read(SOURCE/'source/clips'/f"{meta['name']}.json")
        if bda.tree_sha(clip)!=meta['treeSha256']:raise ValueError('Original clip tree changed')
        duration=clip['m_MuscleClip']['m_StopTime'];times=sorted(set([f(duration*i/12) for i in range(13)] if probe else [f(i/120) for i in range(math.ceil(duration*120))]+[duration]));cpu.sample_context(clip);binary=bytearray();bounds_min=np.full(3,np.inf);bounds_max=-bounds_min;foot_range=[math.inf,-math.inf];body_min=np.full(3,np.inf);body_max=-body_min;prop_min=np.full(3,np.inf);prop_max=-prop_min;frames=[];generic_proofs=[];scalar_compares=0;local_matrix_compares=0;rootT=[]
        for fi,time in enumerate(times):
            values=cpu.dense_sample(time);ported=port_sample(clip,time)
            if bits(values)!=bits(ported):raise ValueError('Native scalar replay mismatch')
            scalar_compares+=len(values);sample=pose_input(clip,values,time);rootT.append(list(sample['body']['t'].values()));pose=cpu.frame(sample,feet_ik=False);props={t:{k:list(v) for k,v in p.items()} for t,p in rest.items()}
            for i,tid in av_nodes:
                p=pose['avatar'][i];props[tid]=dict(position=[p['t'][c] for c in 'xyz'],quaternion=[p['q'][c] for c in 'xyzw'],scale=[p['s'][c] for c in 'xyz'])
            direct=[]
            for d in sample['direct']:
                r=bda.resolve_binding(d['binding'],d['value'],s,idx,avatar_ids,influence,affecting);direct.append(r)
                if r['status']=='bound':props[int(r['transformPathId'])][r['property']]=d['value']
            if fi==0:generic_proofs=direct
            worlds={};local=[]
            for tid in order:
                p=props[tid];q=normalization_port(p['quaternion'],mathcpu.epsilon);matrix=matrix_port(p['position'],q,p['scale'],mathcpu.constants);local.extend(matrix);m=np.array(matrix).reshape(4,4,order='F');parent=int(s['ids'][tid]['parentTransformPathId']);worlds[tid]=worlds[parent]@m if parent in worlds else m
                if fi in [0,len(times)//2,len(times)-1]:
                    native=mathcpu.trs(p['position'],p['quaternion'],p['scale'])
                    if bits(native['nativeLocalMatrix'])!=bits(matrix):raise ValueError('Native local matrix mismatch')
                    local_matrix_compares+=16
            if not np.isfinite(local).all():raise ValueError('Nonfinite native pose')
            binary.extend(struct.pack('<'+'f'*len(local),*local));frame_bounds=[]
            for r in renderers:
                skinm=np.array([np.linalg.inv(M)@worlds[t] for t in r['tids']])@r['bp'];weighted=np.sum(skinm[r['j']]*r['w'][:,:,None,None],axis=1);points=np.einsum('vij,vj->vi',weighted,r['p'])[:,:3];points[:,2]*=-1
                mn=points.min(axis=0);mx=points.max(axis=0);bounds_min=np.minimum(bounds_min,mn);bounds_max=np.maximum(bounds_max,mx)
                if r['body']:
                    body_min=np.minimum(body_min,mn);body_max=np.maximum(body_max,mx)
                    if r['foot'].any():
                        sole=float(points[r['foot'],1].min());foot_range=[min(foot_range[0],sole),max(foot_range[1],sole)]
                else:prop_min=np.minimum(prop_min,mn);prop_max=np.maximum(prop_max,mx)
                frame_bounds.append(dict(nodeIndex=r['node'],renderer=r['name'],min=mn.tolist(),max=mx.tolist()))
            if fi in [0,len(times)//6,len(times)//3,len(times)//2,len(times)*2//3,len(times)*5//6,len(times)-1]:
                frames.append(dict(index=fi,time=time,bounds=frame_bounds));allgoldens.append(dict(clipPathId=str(clipid),time=time,values=values,input=sample,avatar=pose['avatar'],localMatricesSha256=sha(struct.pack('<'+'f'*len(local),*local))))
        filename=f'{key}-{clipid}.f32';(OUT/filename).write_bytes(binary);clips[str(clipid)]=dict(name=meta['name'],clipTreeSha256=meta['treeSha256'],file=filename,sha256=sha(binary),duration=duration,times=times,frameCount=len(times),matrixCount=len(order),sampleHz=120,sourceRate=clip['m_SampleRate'],feetIK=False,scalarComparisons=scalar_compares,scalarMaxUlpError=0,nativeLocalMatrixScalarComparisons=local_matrix_compares,genericBindings=generic_proofs,bodyBounds=dict(min=body_min.tolist(),max=body_max.tolist()),heldObjectBounds=dict(min=prop_min.tolist(),max=prop_max.tolist()),bounds=dict(min=bounds_min.tolist(),max=bounds_max.tolist()),lowestFootVertexY=foot_range,rootTBounds=dict(min=np.min(rootT,axis=0).tolist(),max=np.max(rootT,axis=0).tolist()),frames=frames,fullAnimatorParity=False)
        print(key,clipid,'native frames',len(times),'sole',foot_range,flush=True)
        if probe:
            clips[str(clipid)]['sampleHz']=None
            clips[str(clipid)]['sampling']='Thirteen native source times; candidate diagnostic only, not a complete-cycle capability'
    row=dict(schema='cantina-owned-interaction-target/v1',definition=definition,modelKey=key,role=role,modelSha256=basis['modelSha256'],basisReceiptSha256=basis['receiptSha256'],sourceBundleSha256=basis['sourceBundleSha256'],avatarTreeSha256=prior['avatarTreeSha256'],avatarPathId=prior['avatarPathId'],ownControllerTreeSha256=prior['controllerTreeSha256'],sourceAvatarFile=f'source/{key}-avatar.json',sourceSkinReceiptFile=f'../roster-room-source-evidence/poses/{key}.json',sourceSkinReceiptSha256=sha((BASE/'poses'/f'{key}.json').read_bytes()),nativeHumanScale=h['m_Scale'],originalBodyHeight=basis['body']['height'],normalization='Original prefab authoring units; no 1.75m normalization and no room/world multiplier',matrixSpace='Original Unity source-local matrices, column-major, complete own hierarchy. Native root rest preserved. Apply exporter N only once at own Animator root; source-unit stage uses modelToNativeMatrix.',hierarchy=hierarchy,exportNodeBindings=bindings,clips=clips,originalSkinRestorationMaxCoordinateError=max_restore,nativeHumanoidBoneIndex=h['m_HumanBoneIndex'],limits='Body muscles/default native hands only; target Avatar has no finger retarget mapping. No shared controller/AI/physical contact/full Animator graph claim. Source weapons retained.',enabled=True)
    if probe:row.update(enabled=False,diagnosticProbe=True)
    write(OUT/'source'/f'{key}-avatar.json',s['avatar']);write(OUT/f'{key}.json',row);write(OUT/'source'/f'{key}-native-goldens.json',allgoldens)
    return dict(definition=definition,modelKey=key,role=role,file=f'{key}.json',sha256=sha((OUT/f'{key}.json').read_bytes()),modelSha256=basis['modelSha256'],avatarTreeSha256=prior['avatarTreeSha256'],sourceBundleSha256=basis['sourceBundleSha256'],sourceSkinReceiptSha256=row['sourceSkinReceiptSha256'],enabled=True)

def main():
    OUT.mkdir(parents=True,exist_ok=True);records={}
    for key,definition,role,ids in [('ahsoka','AHSOKATANO','left',[912,914]),('vader','VADER','right',[913,918])]:
        if '--metadata' in sys.argv:
            row=read(OUT/f'{key}.json');records[key]={k:row[k] for k in ['definition','modelKey','role','modelSha256','avatarTreeSha256','sourceBundleSha256','sourceSkinReceiptSha256','enabled']};records[key].update(file=f'{key}.json',sha256=sha((OUT/f'{key}.json').read_bytes()))
        else:records[key]=recover(key,definition,role,ids)
        gc.collect()
    data,pe=image();methods=[]
    for name,rva,size in [('sample',0xbb75f0,0x157),('sparse-prepare',0xbb7dc0,0x204),('sparse-evaluate',0xbb7b50,0x270)]:
        off=pe.get_offset_from_rva(rva);methods.append(dict(name=name,rva=hex(rva),sha256=sha(data[off:off+size]),assembly=disasm(data,pe,rva,size)))
    write(OUT/'source/native-sampler.json',dict(engineSha256=ENGINE_SHA,methods=methods,scope='Original sparse polynomial cache/evaluation + previous native dense/constants, target Human body/default fingers + full Avatar remap. No live Animator graph parity.'))
    discovery=read(OUT/'source/discovery.json');controller=discovery['controllers'][0];states=controller['controller']['m_StateMachineArray'][0]['data']['m_StateConstantArray'];labels=dict(controller['tos']);state_rows=[]
    for i in [8,9,10,19]:
        st=states[i]['data'];state_rows.append(dict(index=i,name=labels.get(st['m_NameID']),raw=st))
    write(OUT/'catalogue.json',dict(schema='cantina-owned-interactions/v1',baseCommit='4ce3db146ef686a6695f0ac9c78a9cdb4db70d52',records=records,sourceAssetSha256=discovery['assetSha256'],controllerTreeSha256=controller['treeSha256'],sourceStates=state_rows,coordination='Application-authored opposite-role variant01 simultaneous window; no original shared pair FSM proved. Native source controller transition data retained but not reproduced by matrix sample player.',tableModes=dict(enabled=False,reason='Original controller has feet IK and prop/table generic channels; target/table contact/height not verified.'),ownership='Caller must prove confirmed owned UnitDef; source capability is not account membership.',selection='Only exact AHSOKATANO and VADER model/Avatar/source/skin receipts. Han and Jedi Consular current generic Avatars rejected. Luke rifle/floor conflict disabled. Mando and all other variants unsupported.',playerSampling='Native frames at 120Hz, zero-order hold, no edited curves or invented interpolated joints. Complete source cycles available; entry/exit is explicit caller adapter restoration policy.'))

if __name__=='__main__':main()
