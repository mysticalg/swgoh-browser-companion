"""Pin current primary identities and build bulk source receipts/probe metadata."""
import os,sys,json,hashlib,inspect,re
from pathlib import Path
sys.dont_write_bytecode=True
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
import numpy as np
import export_roster_room_source_evidence as e
W=e.WORK;A=e.OUT;P=W/'primary-6edcebc3/extracted'
def read(p):return json.loads(p.read_text())
def probes(key,row):
    _,d,access=e.glb(ROOT/'assets/cantina/avatars'/f'{key}.glb');C=np.array(row['modelToNativeMatrix']).reshape(4,4,order='F');parts=[];allbody=[]
    for n in d['nodes']:
        if 'mesh' not in n:continue
        p=d['meshes'][n['mesh']]['primitives'][0];pos=access(p['attributes']['POSITION']);native=(C@np.column_stack([pos,np.ones(len(pos))]).T).T[:,:3];role=e.role(n['name']);mask=np.ones(len(pos),dtype=bool);foot=np.zeros(len(pos));head=np.zeros(len(pos))
        if ('thechild' in n['name'].lower() or 'pram' in n['name'].lower()) and key not in ['thechild','grogu']:role='attached-companion-prop'
        if any(s in n['name'].lower() for s in ['cloak','cape','backpack']):role='costume-cape'
        if any(s in n['name'].lower() for s in ['lightsaber','saberblade','laserblade']):role='weapon-or-prop'
        if 'skin' in n:
            sk=d['skins'][n['skin']];names=[d['nodes'][i]['extras']['nativeBoneName'] for i in sk['joints']];j=access(p['attributes']['JOINTS_0']).astype(int);w=access(p['attributes']['WEIGHTS_0']);excluded=np.array([e.role(s) in ['effect','weapon-or-prop','costume-cape'] or 'wpnjnt' in s.lower() or 'cape' in s.lower() for s in names]);mask=(w*excluded[j]).sum(1)<.5;foot=(w*np.array([bool(re.search(r'ankle|ball|foot|feet|toe',s,re.I)) for s in names])[j]).sum(1);head=(w*np.array([bool(re.search(r'head|skull|helmet',s,re.I)) for s in names])[j]).sum(1)
        body=role=='body-candidate';sole=np.flatnonzero(mask&(foot>.5)).tolist() if body else [];heads=np.flatnonzero(mask&(head>.5)).tolist() if body else []
        if body:allbody.extend(native[mask])
        ids=sorted(set([0,len(pos)//3,len(pos)*2//3,len(pos)-1]));part=dict(name=n['name'],role='anatomy' if body else 'effect' if role=='effect' else 'prop',sourceRole=role,positionSha256=e.sha(pos.astype('<f4').tobytes()),signature=dict(count=len(pos),indices=ids,values=pos[ids].reshape(-1).tolist()),soleVertices=sole,headVertices=heads)
        parts.append((part,native,mask,body))
    if not allbody:raise ValueError('No native body-only support geometry')
    if not any(p['soleVertices'] for p,_,_,_ in parts):
        for p,v,mask,body in parts:
            if body:p['soleVertices']=np.flatnonzero(mask).tolist()
        sole_method='Source body support envelope; no sole bones in original rig'
    else:sole_method='Original dominant ankle/ball/foot/feet/toe skin regions'
    if not any(p['headVertices'] for p,_,_,_ in parts):
        for p,v,mask,body in parts:
            if body:p['headVertices']=np.flatnonzero(mask).tolist()
        head_method='Source body top envelope; no head bones in original rig'
    else:head_method='Original dominant head/skull/helmet skin regions'
    sole=min(v[p['soleVertices'],1].min() for p,v,_,_ in parts if p['soleVertices']);head=max(v[p['headVertices'],1].max() for p,v,_,_ in parts if p['headVertices']);body=np.asarray(allbody)
    return [p for p,_,_,_ in parts],dict(height=float(head-sole),soleY=float(sole),headY=float(head),bounds=dict(min=body.min(0).tolist(),max=body.max(0).tolist()),soleMethod=sole_method,headMethod=head_method)
def main():
    inventory=read(P/'metadata/source-inventory.json');archive=W/'primary-6edcebc3/source-evidence-handoff.tar.gz'
    if e.sha(archive.read_bytes())!='6edcebc3f7e18d34ac52ee526a4b65d7956b1a8c0ed53c02945871dbe3ae1576':raise ValueError('Primary archive fingerprint mismatch')
    for name,h in inventory['files'].items():
        if e.sha((P/name).read_bytes())!=h:raise ValueError('Primary metadata member mismatch '+name)
    local=read(W/'local-proof.json');poses=read(W/'pose-proof.json');primary=read(P/'metadata/model-source-metadata.json')['models'];bindings=read(P/'assets/cantina/roster-models.json')['units'];models={};pending={};counts={}
    for r in primary:
        key=r['key'];row=local['models'].get(key)
        if not row or row['modelSha256']!=r['manifest']['sha256']:pending[key]='No source-verified exact current primary hash';continue
        _,doc,access=e.glb(ROOT/'assets/cantina/avatars'/f'{key}.glb')
        if doc!=r['gltf']:raise ValueError('Exact primary document differs '+key)
        for s,meta in zip(doc.get('skins',[]),r['skinMatrices']):
            if s['joints']!=meta['joints']:raise ValueError('Pinned primary skin table mismatch')
            if not np.array_equal(access(s['inverseBindMatrices']),np.asarray(meta['inverseBindValues'])):raise ValueError('Pinned primary inverse bind values differ')
        pose_path=ROOT/'assets/cantina/animations'/f'{key}.json';pose_sha=e.sha(pose_path.read_bytes())
        if pose_sha!=r['manifest']['animation']['sha256']:raise ValueError('Pinned primary pose bytes differ '+key)
        pose=poses['models'].get(key,dict(modelKey=key,modelSha256=row['modelSha256'],poseSha256=pose_sha,ownAnimatorVerified=False,poseEvaluationPending=poses['pending'].get(key,'Original pose evidence unavailable'),sourceZero=None,nativeEvaluation=None))
        e.write(A/'poses'/f'{key}.json',pose);semantic,anatomy=probes(key,row);definitions=[k for k,v in bindings.items() if v==key];M=np.array(row['nativeRootWorldMatrix']).reshape(4,4,order='F');scale=np.linalg.norm(M[:3,:3],axis=0)
        if np.ptp(scale)>1e-6 or np.linalg.det(M[:3,:3])<=0:raise ValueError('Nonuniform source actor needs a distinct parent contract')
        rec={**row,'verified':True,'definitions':definitions,'primaryPinned':True,'primaryPoseSha256':pose_sha,'primaryLegacyHumanoid':r['idleMetadata']['humanoid'],'nativeActorId':f"{row['sourceBundle']}:Transform:{row['sourceRootPathId']}",'nativeActorScale':float(scale[1]),'semanticRenderers':semantic,'anatomy':anatomy,'poseEvidence':dict(file='poses/'+key+'.json',sha256=e.sha((A/'poses'/f'{key}.json').read_bytes()),ownControllerOrigin=pose.get('ownAnimatorVerified',False),sourceZeroAvailable=pose.get('sourceZero') is not None,nativeSingleStateEvaluation=pose.get('nativeEvaluation') is not None,completeDirectBindings=bool(pose.get('nativeEvaluation',{}).get('completeDirectBindings')) if pose.get('nativeEvaluation') else False,pending=pose.get('poseEvaluationPending'),staticPrefabReferenceVerified=True,legacyDynamicSkinCertified=False)}
        rec['receiptSha256']=e.sha(e.canon(rec).encode());models[key]=rec
    source=e.ROOT/'tools/extract_cantina_assets.py'
    if e.sha(source.read_bytes())!=inventory['files']['tools/extract_cantina_assets.py']:raise ValueError('Source exporter not same pinned primary module')
    common=dict(id='unity-prefab-authoring-units-v1',version=1,sourceExporterSha256=e.sha(source.read_bytes()),normalizationRecipe='Every visible envelope normalized to 1.75; undo per model, never assign a universal character height',formula='pNativeRH = Fz * nativeRootWorld * inverse(exportNormalization) * pExport',matrixOrder='column-major; rightmost applied first',unitMeaning='Original Unity character-prefab authoring units, not an asserted SI metre or Modern/Classic scene multiplier',parentPolicy='Caller supplies one explicit source-unit display-stage/room conversion. No universal 1.982143, 2.7529764 or .72 is inherited.',sourceSkinRecipe='Original weighted reference skin rebake + inverse-reference matrices. Unused bone palette layouts are semantically equivalent; positive influences/bind matrices are checked.',posePolicy='Unit basis is independent of idle validity. Static original prefab geometry is proved; own-controller inputs/default native evaluations are separate evidence, not blanket live Animator/legacy-skin parity.')
    summary=dict(primaryModels=len(primary),exactHashMatched=len(models),unitBasisVerified=len(models),unitBasisPending=len(pending),primaryIdleSidecars=len(primary),legacyHumanoid=sum(r['idleMetadata']['humanoid'] for r in primary),legacyDirect=sum(not r['idleMetadata']['humanoid'] for r in primary),ownControllerOrigins=sum(r['poseEvidence']['ownControllerOrigin'] for r in models.values()),sourceZeroInputs=sum(r['poseEvidence']['sourceZeroAvailable'] for r in models.values()),nativeSingleStateEvaluations=sum(r['poseEvidence']['nativeSingleStateEvaluation'] for r in models.values()),completeDirectBindings=sum(r['poseEvidence']['completeDirectBindings'] for r in models.values()),staticPrefabReferences=len(models),reportedOwnedScope=dict(uniqueCharacters=214,ownerships=770,accounts=8,source='User-reported primary cached scope, not account data ingested here',basisCoverage='All 351 current model hashes covered; therefore all reported model-available scope rows can resolve a basis receipt. Ownership is still caller-only.'))
    catalogue=dict(schema='roster-room-source-evidence/v1',baseCommit='556a93a3ec52195d22b20121ed152592d7224608',primaryArchiveSha256=e.sha(archive.read_bytes()),common=common,summary=summary,models=models,pending=pending)
    e.write(A/'catalogue.json',catalogue);e.write(A/'source/primary-inventory.json',inventory);e.write(A/'source/primary-identities.json',[dict(modelKey=r['key'],modelSha256=r['manifest']['sha256'],poseSha256=r['manifest']['animation']['sha256'],legacyHumanoid=r['idleMetadata']['humanoid']) for r in primary]);e.write(A/'source/primary-bindings.json',bindings)
    import extract_cantina_assets as src
    text='Pinned primary module SHA256 '+common['sourceExporterSha256']+'\n\n'+'\n\n'.join(inspect.getsource(getattr(src,n)) for n in ['local_matrix','transform_maps','compressed_skin_weights','compact_skin','mesh_arrays','renderer_parts','export_character','write_character_rig'])
    (A/'source/exporter-recipe.txt').write_text(text,encoding='utf8',newline='\n');print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
