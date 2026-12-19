"""Pin source receipts and catalogue-wide remaining boundaries; never imports an entrypoint."""
from roster_room_animated_idles_source import *
import gc,collections

def main():
    cat=read(OUT/'catalogue.json');basis=read(ACTOR/'assets/roster-room-source-evidence/catalogue.json')['models'];names=read(ACTOR/'work/roster-room-source-evidence/binding-names.json')
    gitrows=subprocess.check_output(['git','-C',str(ACTOR),'ls-tree','-r',PIN],text=True);blobs={line.split('\t')[1]:line.split()[2] for line in gitrows.splitlines()}
    def pin_file(relative):
        raw=(ACTOR/relative).read_bytes();candidates=[raw,raw.replace(b'\r\n',b'\n')]
        if not any(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==blobs.get(relative) for b in candidates):raise ValueError('Pinned original receipt modified '+relative)
        return sha(raw)
    proofpath='assets/roster-room-pose-remaining15/source/native-math.json';proof=read(ACTOR/proofpath);proof_sha=pin_file(proofpath);proof_subset={k:proof[k] for k in ['engineSha256','constants','epsilon','adversarial','boundary']};proof_subset.update(sourceFile=proofpath,sourceSha256=proof_sha,commit=PIN)
    dump(OUT/'source/native-matrix-proof.json',proof_subset)
    # Pin original sparse sampler bytes in addition to the whole engine identity.
    from roster_room_pose_remaining15_native import image
    dll,pe=image();ranges=[]
    for begin,end in [(0xbb75f0,0xbb78f0),(0xbb78f0,0xbb7b50),(0xbb7b50,0xbb7dc0),(0xbb7dc0,0xbb7fc4)]:
        raw=dll[pe.get_offset_from_rva(begin):pe.get_offset_from_rva(end)];ranges.append(dict(startRva=hex(begin),endRva=hex(end),sha256=sha(raw),bytes=len(raw)))
    dump(OUT/'source/sampler-proof.json',dict(engineSha256=proof['engineSha256'],ranges=ranges,sparseLayout='20-byte channel cache: time, cubic a,b,c,d; original BB7DC0 updates from source stream words; BB7B50 six separate float32 multiply/add operations; discrete channels copy d',denseLayout='BB75F0 complete streamed/dense/constants sampler with native reset/backward seek; BB78F0 float32 linear dense branch',importPins=IMPORT_PINS))
    summary=collections.Counter();boundaries={};audit={}
    for n,(key,record) in enumerate(cat['models'].items()):
        basepath=f'assets/roster-room-source-evidence/poses/{key}.json';pin_file(basepath);prior=read(ACTOR/basepath);path=OUT/record['file'];row=read(path)
        overlaypath=f'assets/roster-room-pose-gaps/poses/{key}.json'
        if (ACTOR/overlaypath).exists():pin_file(overlaypath);prior=read(ACTOR/overlaypath)
        prior.setdefault('clipPathId',None);prior.setdefault('clipTreeSha256',None)
        if row['status']=='source-cycle-ready':
            s=source.source(dict(prior,modelKey=key,modelSha256=basis[key]['modelSha256'],sourceBundleSha256=basis[key]['sourceBundleSha256']));ptr,states=source.select_clip(s,prior);clip=ptr.read_typetree()
            if tree_sha(clip)!=row['clipTreeSha256']:raise ValueError('Cycle source substituted')
            attributes=[names[str(b['attribute'])]['muscleIndex'] for b in clip['m_ClipBindingConstant']['genericBindings'] if b['typeID']==95 and b['customType']==8]
            h=s['avatar']['m_Avatar']['m_Human']['data'];scope=dict(ownHasLeftHand=h.get('m_HasLeftHand'),ownHasRightHand=h.get('m_HasRightHand'),ownHasTDoF=h.get('m_HasTDoF'),sourceBodyMuscleBindings=sum(0<=v<55 for v in attributes),sourceFingerMuscleBindings=sum(v>=55 for v in attributes),nativeBodySubset=row['humanoid'],clipDrivenFingerPackCertified=False if row['humanoid'] else None,noTargetChannels=len(row['unboundChannels']),nativeLoopBlendAuthored=bool(clip['m_MuscleClip'].get('m_LoopBlend')),nativeLoopBlendReproduced=False)
            row['sourceCoverage']=scope;row['proof']['wrapSeamMaxVertexDisplacement']=row['proof']['samples'][-1]['maxVertexDisplacementFromStart'];row['proof']['nativeMatrixArithmeticReference']='source/native-matrix-proof.json';row['proof']['scalarNativeCodeReference']='source/sampler-proof.json';row['sourceAnimatorStateActiveClaim']=False
            rendererpath=OUT/'renderer-states'/f'{key}.json'
            if rendererpath.exists():row['sourceRendererStates']=read(rendererpath)
            audit[key]=dict(scope,wrapSeamMaxVertexDisplacement=row['proof']['wrapSeamMaxVertexDisplacement']);summary['humanoid' if row['humanoid'] else 'generic']+=1
        else:
            reason=row['reason'];category='missing-original-gpu-weights' if 'GPU weights' in reason else 'unresolved-avatar-runtime-target' if 'skeleton ID' in reason else 'unsupported-original-renderer-enabled-curve' if 'component curve' in reason else 'constant-source-cycle' if 'no proven weighted vertex movement' in reason else 'unproven-source-attachment' if 'attachment' in reason else 'source-skin-hierarchy-boundary'
            row['boundaryCategory']=category;summary[category]+=1;boundaries[key]=dict(definitions=row['definitions'],reason=reason,category=category,sourceBundleSha256=row['sourceBundleSha256'],priorSourceIdentities=row.get('priorSourceIdentities'))
        dump(path,row);record['sha256']=sha(path.read_bytes())
        if n%25==0:print(n+1,key,flush=True)
        gc.collect()
    cat['coverage']['categories']=dict(summary);cat['contract']='Source-local Unity prefab matrix columns; parent owns restored source weights/skin, N*inverse(M), one reflection, stage and skeleton update';cat['matrixProofSha256']=sha((OUT/'source/native-matrix-proof.json').read_bytes());cat['samplerProofSha256']=sha((OUT/'source/sampler-proof.json').read_bytes());cat['correctedMandalorianVariant']=dict(modelSha256='9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20',status='not-admitted-by-this-receipt',reason='Distinct corrected 0a model: requires its own node/skin/basis receipt adapter; do not apply legacy weighted unbake twice. Legacy 539 is admitted only after validated original weighted restoration.')
    dump(OUT/'catalogue.json',cat);dump(WORK/'source-coverage.json',dict(categories=dict(summary),pending=boundaries,ready=audit,readyMeaning='Moving own source sampled cycle; not complete Animator/finger/loop-pose/live account coverage'))
if __name__=='__main__':main()
