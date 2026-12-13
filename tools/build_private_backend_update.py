"""Offline helper-only package and guarded filesystem staging. No RPC/SSH/pip.

Never stops/starts a service or changes nginx, env, keys, sessions or histories.
Linux CLI stage/switch/rollback additionally require the real service stopped.
"""
import argparse
import ast
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work/private-deployment/quest-backend-update'
PARENT = '38053615d51c6186b88bf245970ac6eef52c39953403853b790d288a02ff31bf'
INDEX = 'e855564932e0f4a247191772492490a8396849931c01bb33f995e5a4908962d0'
SHA = re.compile(r'^[a-f0-9]{64}$')
SECRET_KEYS = frozenset(('authid','authtoken','accesstoken','refreshtoken','sessiontoken','sessionid','password','privatekey','credentials','allycode','accountid','sessions','nonce'))
PLAIN_JSON = frozenset(('currency-ids.json','promotion-shard-costs.json','quest-enemy-guides.json'))
MAX_FILE = 64 * 1024**2
MAX_JSON = 256 * 1024**2
MAX_TOTAL = 256 * 1024**2


class UpdateError(RuntimeError):
    pass


def sha(raw): return hashlib.sha256(raw).hexdigest()
def canonical(value): return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def file_sha(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def regular(path, maximum=MAX_FILE):
    path=Path(path);info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size>maximum: raise UpdateError('Expected bounded regular file')
    return path.read_bytes()


def name_ok(name):
    p=PurePosixPath(name)
    if not isinstance(name,str) or '\\' in name or ':' in name or p.is_absolute() or p.as_posix()!=name or any(x in ('.','..','') for x in p.parts) or not name.startswith('helper/'):
        raise UpdateError('Only canonical helper package paths are allowed')
    if name=='helper/third_party/swgoh-stat-calc.LICENSE': return
    if len(p.parts)!=2 or not re.fullmatch(r'[A-Za-z0-9_.-]+',p.name): raise UpdateError('Unexpected helper path depth/name')
    if p.suffix=='.py' or p.name.endswith('.json.gz') or p.name in PLAIN_JSON or p.name=='swgoh-stat-calc.LICENSE': return
    raise UpdateError('State, keys, logs, sessions, pyc and unknown files are excluded')


def validate_data(name, raw):
    name_ok(name)
    if len(raw)>MAX_FILE: raise UpdateError('Helper file exceeds bound')
    if name.endswith('.py'):
        ast.parse(raw.decode('utf-8-sig'),filename=name);return
    if name.endswith('.LICENSE'): return
    if name.endswith('.gz'):
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f: data=f.read(MAX_JSON+1)
        if len(data)>MAX_JSON: raise UpdateError('Expanded static JSON exceeds bound')
    else: data=raw
    value=json.loads(data)
    def scan(row):
        if isinstance(row,dict):
            for k,v in row.items():
                if re.sub(r'[^a-z]','',k.lower()) in SECRET_KEYS: raise UpdateError('Session/account-shaped JSON is forbidden')
                scan(v)
        elif isinstance(row,list):
            for v in row: scan(v)
    scan(value)


def helper_source(root=ROOT):
    files={};directory=Path(root)/'helper';total=0
    for p in sorted(directory.rglob('*')):
        if p.is_symlink(): raise UpdateError('Helper source links are forbidden')
        if '__pycache__' in p.parts or p.suffix=='.pyc' or not p.is_file(): continue
        name='helper/'+p.relative_to(directory).as_posix();raw=regular(p);validate_data(name,raw)
        total+=len(raw)
        if total>MAX_TOTAL: raise UpdateError('Helper payload exceeds bound')
        files[name]=raw
    if not {'helper/server.py','helper/protocol.py','helper/session_store.py'}<=files.keys(): raise UpdateError('Missing core helper modules')
    inventory={n:{'sha256':sha(b),'size':len(b)} for n,b in files.items()}
    return files,inventory,sha(canonical(inventory))


def pinned_json(path, expected_sha256, maximum=2*1024**2):
    if not isinstance(expected_sha256,str) or not SHA.fullmatch(expected_sha256): raise UpdateError('Explicit evidence SHA required')
    raw=regular(path,maximum)
    if sha(raw)!=expected_sha256: raise UpdateError('Baseline evidence fingerprint mismatch')
    return json.loads(raw),raw


def composition_identity(composition, release):
    """Recompute the actual generated release identity, never trust a flag."""
    keys=('schema','kind','parentRelease','parentTreeSha256','archiveSha256','maintenanceSha256','helperTreeSha256','preservedParentTreeSha256','expectedFrontendIndexSha256')
    if composition.get('schema')==2: keys+=('baselineEvidenceSha256',)
    elif composition.get('schema')!=1: raise UpdateError('Unsupported parent composition schema')
    if composition.get('kind')!='backend-overlay-clone' or composition.get('release')!=release or not SHA.fullmatch(release): raise UpdateError('Wrong generated parent identity')
    seed={k:composition.get(k) for k in keys}
    if any(not isinstance(seed[k],str) or not SHA.fullmatch(seed[k]) for k in keys if k not in ('schema','kind')) or sha(canonical(seed))!=release:
        raise UpdateError('Generated parent composition does not derive its release ID')
    if not isinstance(composition.get('baseBundleSha256'),str) or not SHA.fullmatch(composition['baseBundleSha256']): raise UpdateError('Original bundle provenance is absent')
    return composition


def receipt_inventory(receipt):
    if receipt.get('schema') not in (1,2) or receipt.get('kind')!='private-helper-only-update' or any(receipt.get(k) is not False for k in ('containsSessions','containsHistory','containsFrontend','requirementsChanged')):
        raise UpdateError('Invalid prior helper receipt')
    inventory=receipt.get('files')
    if not isinstance(inventory,dict) or not 3<=len(inventory)<=1024 or sha(canonical(inventory))!=receipt.get('helperTreeSha256'): raise UpdateError('Prior helper inventory digest mismatch')
    for name,row in inventory.items():
        name_ok(name)
        if not isinstance(row,dict) or set(row)!= {'sha256','size'} or not isinstance(row['sha256'],str) or not SHA.fullmatch(row['sha256']) or type(row['size']) is not int or not 0<=row['size']<=MAX_FILE: raise UpdateError('Malformed prior helper member')
    if not {'helper/server.py','helper/protocol.py','helper/session_store.py'}<=inventory.keys() or receipt.get('serverSha256')!=inventory['helper/server.py']['sha256']: raise UpdateError('Prior helper core identity mismatch')
    if not isinstance(receipt.get('archiveSha256'),str) or not SHA.fullmatch(receipt['archiveSha256']): raise UpdateError('Prior helper archive identity missing')
    return inventory


def generated_baseline(*, parent, index_sha256, baseline_receipt, baseline_receipt_sha256, parent_composition, parent_composition_sha256, frontend_override, frontend_override_sha256):
    prior,_=pinned_json(baseline_receipt,baseline_receipt_sha256)
    inventory=receipt_inventory(prior)
    comp,_=pinned_json(parent_composition,parent_composition_sha256)
    composition_identity(comp,parent)
    if comp['archiveSha256']!=prior['archiveSha256'] or comp['helperTreeSha256']!=prior['helperTreeSha256'] or comp['parentRelease']!=prior['parentRelease'] or comp['expectedFrontendIndexSha256']!=prior['expectedFrontendIndexSha256']:
        raise UpdateError('Prior receipt is not the helper update that created this parent')
    if comp['schema']!=prior['schema'] or prior['schema']==2 and comp.get('baselineEvidenceSha256')!=sha(canonical(prior.get('generatedBaseline'))): raise UpdateError('Prior generated lineage evidence mismatch')
    override,raw=pinned_json(frontend_override,frontend_override_sha256)
    if override.get('schema')!=1 or override.get('kind')!='additive-private-frontend' or override.get('indexAfterSha256')!=index_sha256 or override.get('helperRestarted') is not False or override.get('serverConfigurationChanged') is not False:
        raise UpdateError('Current frontend override is not a verified additive update')
    # A backend-only child may inherit its parent's earlier frontend marker.
    inherited=comp.get('protected',{}).get('markers',{}).get('frontend-overrides.json')==sha(raw) and comp['expectedFrontendIndexSha256']==index_sha256
    if override.get('release')!=parent and not inherited: raise UpdateError('Frontend override does not belong to or inherit from this generated parent')
    evidence={'kind':'generated-backend-release','priorHelperReceiptSha256':baseline_receipt_sha256,'parentCompositionSha256':parent_composition_sha256,'frontendOverrideSha256':frontend_override_sha256,'helperTreeSha256':prior['helperTreeSha256'],'priorHelperArchiveSha256':prior['archiveSha256'],'baseBundleSha256':comp['baseBundleSha256'],'files':inventory}
    return evidence


def build(root=ROOT, output=WORK, *, expected_helper_sha256, parent=PARENT, index_sha256=INDEX,
          baseline_receipt=None, baseline_receipt_sha256=None, parent_composition=None, parent_composition_sha256=None, frontend_override=None, frontend_override_sha256=None):
    files,inventory,digest=helper_source(root)
    if digest!=expected_helper_sha256 or not SHA.fullmatch(parent) or not SHA.fullmatch(index_sha256): raise UpdateError('Final helper or parent/frontend pin mismatch')
    supplied=(baseline_receipt,baseline_receipt_sha256,parent_composition,parent_composition_sha256,frontend_override,frontend_override_sha256)
    evidence=None
    if any(v is not None for v in supplied):
        if any(v is None for v in supplied): raise UpdateError('Generated baseline requires all three evidence files and independent SHA pins')
        if Path(output).resolve()==Path(baseline_receipt).resolve().parent: raise UpdateError('New output must not overwrite its prior baseline receipt')
        evidence=generated_baseline(parent=parent,index_sha256=index_sha256,baseline_receipt=baseline_receipt,baseline_receipt_sha256=baseline_receipt_sha256,parent_composition=parent_composition,parent_composition_sha256=parent_composition_sha256,frontend_override=frontend_override,frontend_override_sha256=frontend_override_sha256)
        baseline_raw=canonical(evidence['files']);baseline={n:r['sha256'] for n,r in evidence['files'].items()}
        baseline_archive=evidence['baseBundleSha256'];identity_sha=evidence['parentCompositionSha256']
    else:
        if parent!=PARENT: raise UpdateError('A generated/non-original parent requires explicit pinned baseline evidence')
        sealed=Path(root)/'work/private-deployment/previous-380-source-sealed'
        baseline_raw=regular(sealed/'bundle-files.json',4*1024**2);baseline=json.loads(baseline_raw)
        baseline={n.removeprefix('app/'):h for n,h in baseline.items() if n.startswith('app/helper/')}
        oldmeta=json.loads(regular(sealed/'bundle.json',8192))
        identity_path=sealed/'parent-identity.json';identity=json.loads(regular(identity_path,8192)) if identity_path.exists() else None
        if oldmeta['sha256']!=parent and not (identity and identity.get('servedParentSha256')==parent and identity.get('localSourceArchiveSha256')==oldmeta['sha256'] and identity.get('sameVerifiedLogicalTree') is True): raise UpdateError('Sealed baseline is not the expected parent')
        if (sealed/'companion-app.tar.gz').exists() and file_sha(sealed/'companion-app.tar.gz')!=oldmeta['sha256']: raise UpdateError('Sealed baseline archive changed')
        baseline_archive=oldmeta['sha256'];identity_sha=file_sha(identity_path) if identity_path.exists() else None
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    archive=output/'helper-update.tar.gz'
    with archive.open('wb') as target,gzip.GzipFile(fileobj=target,mode='wb',filename='',mtime=0) as gz,tarfile.open(fileobj=gz,mode='w',format=tarfile.USTAR_FORMAT) as tar:
        for name,raw in sorted(files.items()):
            m=tarfile.TarInfo(name);m.size=len(raw);m.mode=0o640;m.mtime=0;tar.addfile(m,io.BytesIO(raw))
    if helper_source(root)[2]!=digest: archive.unlink();raise UpdateError('Helper source changed while packaging')
    delta={'changed':[n for n in files if n in baseline and baseline[n]!=inventory[n]['sha256']],
           'added':[n for n in files if n not in baseline], 'removed':[n for n in baseline if n not in files],
           'unchanged':[n for n in files if baseline.get(n)==inventory[n]['sha256']]}
    receipt={'schema':2 if evidence else 1,'kind':'private-helper-only-update','parentRelease':parent,'expectedFrontendIndexSha256':index_sha256,
        'helperTreeSha256':digest,'serverSha256':inventory['helper/server.py']['sha256'], 'files':inventory,
        'archiveSha256':file_sha(archive),'archiveBytes':archive.stat().st_size,'baselineManifestSha256':sha(baseline_raw),
        'baselineSourceArchiveSha256':baseline_archive,'baselineParentIdentitySha256':identity_sha,
        'delta':delta,'deltaSha256':sha(canonical(delta)),'containsSessions':False,'containsHistory':False,'containsFrontend':False,'requirementsChanged':False}
    if evidence: receipt['generatedBaseline']=evidence
    raw=canonical(receipt);(output/'receipt.json').write_bytes(raw)
    (output/'receipt.sha256').write_text(sha(raw)+'\n')
    return receipt


def verify_package(archive, receipt_path, expected_receipt_sha256):
    raw=regular(receipt_path,2*1024**2)
    if sha(raw)!=expected_receipt_sha256: raise UpdateError('Receipt pin mismatch')
    r=json.loads(raw)
    if r.get('schema') not in (1,2) or r.get('kind')!='private-helper-only-update' or canonical(r)!=raw or r.get('containsFrontend') is not False or r.get('containsSessions') is not False or r.get('containsHistory') is not False: raise UpdateError('Unsupported backend receipt')
    receipt_inventory(r)
    if r['schema']==2 and not isinstance(r.get('generatedBaseline'),dict): raise UpdateError('Generated baseline evidence is required')
    if Path(archive).is_symlink() or not stat.S_ISREG(Path(archive).lstat().st_mode) or file_sha(archive)!=r['archiveSha256']: raise UpdateError('Archive pin/type mismatch')
    files={};total=0
    with tarfile.open(archive,'r:gz') as tar:
        for m in tar:
            if not m.isfile() or m.issym() or m.islnk() or m.pax_headers or m.name in files: raise UpdateError('Unexpected tar link/type/duplicate')
            name_ok(m.name)
            if not 0<=m.size<=MAX_FILE or len(files)>=1024: raise UpdateError('Tar member bound')
            total+=m.size
            if total>MAX_TOTAL: raise UpdateError('Tar total bound')
            body=tar.extractfile(m).read();validate_data(m.name,body)
            if r['files'].get(m.name)!={'sha256':sha(body),'size':len(body)}: raise UpdateError('Helper member content mismatch')
            files[m.name]=body
    if set(files)!=set(r['files']) or sha(canonical(r['files']))!=r['helperTreeSha256']: raise UpdateError('Helper inventory mismatch')
    return r,files


def require_idle(status, *, expected_accounts=8):
    if not isinstance(status,dict) or status.get('busy') is not False or status.get('connected') is not False: raise UpdateError('Fresh idle disconnected status required')
    if (status.get('maintenance') or {}).get('requested') is not True: raise UpdateError('Owner maintenance hold must already be observed')
    for key in ('multiRun','operationProgress','linkStatus'):
        row=status.get(key)
        if row is not None and (not isinstance(row,dict) or row.get('running')): raise UpdateError('A job or link operation is still running')
    controls=status.get('liveControls')
    if not isinstance(controls,dict) or not isinstance(controls.get('commands'),list) or any(not isinstance(r,dict) or r.get('status') in ('queued','running') for r in controls['commands']): raise UpdateError('Explicit empty active command queue required')
    if (status.get('jobControl') or {}).get('id') is not None: raise UpdateError('An owning worker is still active')
    if not isinstance(status.get('savedAccounts'),list) or len(status['savedAccounts'])!=expected_accounts: raise UpdateError('Saved account inventory changed')


def _tree(root, *, omit_helper=False, metadata_only=False):
    root=Path(root);records={}
    if root.is_symlink() or not root.is_dir(): raise UpdateError('Expected real directory')
    for p in sorted(root.rglob('*')):
        rel=p.relative_to(root).as_posix()
        if omit_helper and (rel=='app/helper' or rel.startswith('app/helper/')): continue
        info=p.lstat()
        if stat.S_ISDIR(info.st_mode): continue
        if stat.S_ISLNK(info.st_mode): records[rel]={'link':os.readlink(p)}
        elif stat.S_ISREG(info.st_mode): records[rel]=({'size':info.st_size,'mtimeNs':info.st_mtime_ns,'inode':info.st_ino} if metadata_only else {'size':info.st_size,'sha256':file_sha(p)})
        else: raise UpdateError('Unexpected filesystem entry')
    return records


def validate_generated_parent(parent,config,receipt):
    """Check the real parent bytes and current frontend override before cloning."""
    if receipt.get('schema')==1:
        if receipt.get('parentRelease')!=PARENT: raise UpdateError('Non-original parent needs schema2 generated baseline')
        return
    evidence=receipt.get('generatedBaseline')
    if receipt.get('schema')!=2 or not isinstance(evidence,dict) or evidence.get('kind')!='generated-backend-release': raise UpdateError('Invalid generated baseline')
    for key in ('priorHelperReceiptSha256','parentCompositionSha256','frontendOverrideSha256','helperTreeSha256','priorHelperArchiveSha256','baseBundleSha256'):
        if not isinstance(evidence.get(key),str) or not SHA.fullmatch(evidence[key]): raise UpdateError('Invalid generated evidence pin')
    inventory=evidence.get('files')
    if not isinstance(inventory,dict) or sha(canonical(inventory))!=evidence['helperTreeSha256'] or sha(canonical(inventory))!=receipt.get('baselineManifestSha256'): raise UpdateError('Generated baseline inventory changed')
    parent=Path(parent);comp,raw=pinned_json(parent/'.backend-update.json',evidence['parentCompositionSha256'])
    composition_identity(comp,receipt['parentRelease'])
    if comp['helperTreeSha256']!=evidence['helperTreeSha256'] or comp['archiveSha256']!=evidence['priorHelperArchiveSha256'] or comp['baseBundleSha256']!=evidence['baseBundleSha256'] or receipt.get('baselineSourceArchiveSha256')!=evidence['baseBundleSha256']: raise UpdateError('Generated parent lineage mismatch')
    if regular(parent/'.bundle-sha256',65).decode().strip()!=evidence['baseBundleSha256']: raise UpdateError('Original bundle marker changed')
    override,_=pinned_json(Path(config)/'frontend-overrides.json',evidence['frontendOverrideSha256'])
    if override.get('schema')!=1 or override.get('kind')!='additive-private-frontend' or override.get('indexAfterSha256')!=receipt['expectedFrontendIndexSha256'] or override.get('helperRestarted') is not False or override.get('serverConfigurationChanged') is not False: raise UpdateError('Current frontend override changed')
    inherited=comp.get('protected',{}).get('markers',{}).get('frontend-overrides.json')==evidence['frontendOverrideSha256'] and comp['expectedFrontendIndexSha256']==receipt['expectedFrontendIndexSha256']
    if override.get('release')!=parent.name and not inherited: raise UpdateError('Current override is unrelated to generated parent')
    actual={'helper/'+n:row for n,row in _tree(parent/'app/helper').items()}
    if actual!=inventory: raise UpdateError('Actual generated parent helper differs from pinned prior inventory')


def preflight(base, *, expected_parent=PARENT, expected_index=INDEX, config=None, receipt=None):
    """Read-only timing/link admission before the owner stops anything."""
    base=Path(base);current=base/'current';releases=base/'releases'
    if not current.is_symlink() or current.resolve().parent!=releases.resolve() or current.resolve().name!=expected_parent: raise UpdateError('Unexpected current release')
    parent=current.resolve();start=time.monotonic();links=[]
    if receipt is not None:
        if config is None or receipt.get('parentRelease')!=expected_parent or receipt.get('expectedFrontendIndexSha256')!=expected_index: raise UpdateError('Preflight receipt/parent/frontend mismatch')
        validate_generated_parent(parent,config,receipt)
    elif (parent/'.backend-update.json').exists(): raise UpdateError('Generated parent preflight requires a pinned new update receipt')
    for source in parent.rglob('*'):
        if not source.is_symlink():continue
        rel=source.relative_to(parent)
        if rel.parts[0]!='venv' or Path(os.readlink(source)).is_absolute() or not source.resolve().is_relative_to(parent/'venv'): raise UpdateError('Unexpected source symlink')
        links.append({'path':rel.as_posix(),'target':os.readlink(source)})
    inventory=_tree(parent)
    if file_sha(parent/'app/dist/index.html')!=expected_index: raise UpdateError('Current frontend index drifted')
    return {'parentRelease':expected_parent,'frontendIndexSha256':expected_index,'sourceFiles':len(inventory),
        'sourceTreeSha256':sha(canonical(inventory)),'hashingSeconds':round(time.monotonic()-start,3),'venvLinks':links,'serviceStopped':False,'filesChanged':0}


def _protected(data,config):
    open_raw=regular(Path(config)/'browser-access-mode.json',512)
    if json.loads(open_raw)!={'schema':1,'mode':'open'}: raise UpdateError('Expected unchanged open browser mode')
    markers={n:file_sha(Path(config)/n) for n in ('browser-access-mode.json','frontend-overrides.json')}
    sessions=Path(data)/'state/sessions'
    if sessions.is_symlink() or not sessions.is_dir(): raise UpdateError('Existing encrypted session directory required')
    records=list(sessions.glob('*.session'))
    if len(records)!=8 or any(p.is_symlink() or not p.is_file() or not re.fullmatch(r'[a-f0-9]{64}\.session',p.name) for p in records): raise UpdateError('Expected unchanged eight encrypted session records')
    protected_config={}
    for name in ('service.env','browser-access-mode.json','frontend-overrides.json'):
        p=Path(config)/name;info=p.lstat()
        if not stat.S_ISREG(info.st_mode): raise UpdateError('Expected existing regular service config')
        protected_config[name]={'size':info.st_size,'mtimeNs':info.st_mtime_ns,'inode':info.st_ino}
    return {'dataMetadataSha256':sha(canonical(_tree(data,metadata_only=True))),
            'configMetadataSha256':sha(canonical(protected_config)), 'markers':markers,'encryptedSessionRecords':8}


def _atomic(path, raw, *, mode=0o640, uid=None, gid=None):
    path=Path(path);fd,name=tempfile.mkstemp(prefix='.backend-new-',dir=path.parent)
    try:
        os.chmod(name,mode)
        if uid is not None and hasattr(os,'fchown'): os.fchown(fd,uid,gid)
        with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        if Path(name).exists(): Path(name).unlink()


def stage_clone(base, data, config, receipt, files, status, *, service_stopped, expected_maintenance_sha256):
    require_idle(status)
    if service_stopped is not True: raise UpdateError('Actual stopped process proof required')
    hold_raw=regular(Path(data)/'state/maintenance.json',16384);hold=json.loads(hold_raw)
    if not SHA.fullmatch(expected_maintenance_sha256) or sha(hold_raw)!=expected_maintenance_sha256 or hold.get('requested') is not True or (status.get('maintenance') or {}).get('requestedAt')!=hold.get('requestedAt'): raise UpdateError('Explicit owner maintenance lease does not match')
    base=Path(base);releases=base/'releases';parent=releases/receipt['parentRelease']
    if base.is_symlink() or releases.is_symlink() or parent.is_symlink() or not parent.is_dir(): raise UpdateError('Managed parent directory required')
    validate_generated_parent(parent,config,receipt)
    if file_sha(parent/'app/dist/index.html')!=receipt['expectedFrontendIndexSha256']: raise UpdateError('Live frontend index drifted')
    if (parent/'venv').is_symlink() or not (parent/'venv').is_dir(): raise UpdateError('Existing isolated venv required')
    protected=_protected(data,config);parent_inventory=_tree(parent);front=_tree(parent,omit_helper=True)
    stage=releases/('.backend-stage-'+uuid.uuid4().hex);stage.mkdir(mode=stat.S_IMODE(parent.stat().st_mode))
    if hasattr(os,'chown'): os.chown(stage,parent.stat().st_uid,parent.stat().st_gid)
    try:
        for source in sorted(parent.rglob('*')):
            rel=source.relative_to(parent);dest=stage/rel;info=source.lstat()
            if stat.S_ISDIR(info.st_mode):
                dest.mkdir(mode=stat.S_IMODE(info.st_mode));shutil.copystat(source,dest)
                if hasattr(os,'chown'): os.chown(dest,info.st_uid,info.st_gid)
            elif stat.S_ISREG(info.st_mode): os.link(source,dest)
            elif stat.S_ISLNK(info.st_mode):
                if not source.resolve().is_relative_to(parent/'venv') or rel.parts[0]!='venv' or Path(os.readlink(source)).is_absolute(): raise UpdateError('Only original relative internal venv links are allowed')
                dest.symlink_to(os.readlink(source),target_is_directory=source.resolve().is_dir())
            else: raise UpdateError('Unsupported parent entry')
        old_helper=stage/'app/helper';owner=old_helper.stat()
        for p in old_helper.rglob('*'):
            if p.is_file() and 'helper/'+p.relative_to(old_helper).as_posix() not in files: p.unlink()
        for name,raw in files.items():
            target=stage/'app'/name
            target.parent.mkdir(parents=True,exist_ok=True)
            if hasattr(os,'chown'): os.chown(target.parent,owner.st_uid,owner.st_gid)
            if target.is_symlink(): raise UpdateError('Helper destination link refused')
            if target.exists() and file_sha(target)==sha(raw): continue
            _atomic(target,raw,uid=owner.st_uid,gid=owner.st_gid)
        actual={n:{'sha256':file_sha(stage/'app'/n),'size':(stage/'app'/n).stat().st_size} for n in files}
        if actual!=receipt['files'] or _tree(stage,omit_helper=True)!=front or _tree(parent)!=parent_inventory or _protected(data,config)!=protected: raise UpdateError('Clone touched protected/parent/frontend bytes')
        composition={'schema':receipt['schema'],'kind':'backend-overlay-clone','parentRelease':parent.name,'parentTreeSha256':sha(canonical(parent_inventory)),'archiveSha256':receipt['archiveSha256'],'maintenanceSha256':expected_maintenance_sha256,
            'helperTreeSha256':receipt['helperTreeSha256'],'preservedParentTreeSha256':sha(canonical(front)), 'expectedFrontendIndexSha256':receipt['expectedFrontendIndexSha256']}
        if receipt['schema']==2: composition['baselineEvidenceSha256']=sha(canonical(receipt['generatedBaseline']))
        release_id=sha(canonical(composition));destination=releases/release_id
        if destination.exists() or destination.is_symlink(): raise UpdateError('Destination release already exists')
        # Preserve .bundle-sha256 as original base archive provenance. New
        # metadata explicitly identifies this clone instead of pretending the
        # helper tar is a whole-app installer bundle.
        composition.update(release=release_id,baseBundleSha256=regular(parent/'.bundle-sha256',65).decode().strip(),protected=protected,maintenanceSha256=expected_maintenance_sha256)
        _atomic(stage/'.backend-update.json',canonical(composition));_atomic(stage/'.release-files.json',canonical(_tree(stage/'app')))
        stage.rename(destination);return composition
    except BaseException:
        if stage.exists() and stage.parent.resolve()==releases.resolve() and stage.name.startswith('.backend-stage-'): shutil.rmtree(stage)
        raise


def _switch(base, target, expected_current):
    base=Path(base);current=base/'current';releases=base/'releases'
    if not current.is_symlink() or current.resolve().parent!=releases.resolve() or current.resolve().name!=expected_current: raise UpdateError('Current release changed; no switch')
    destination=releases/target
    if not SHA.fullmatch(target) or destination.is_symlink() or not destination.is_dir(): raise UpdateError('Invalid managed target')
    link=base/('.current-backend-'+uuid.uuid4().hex)
    try:link.symlink_to(destination,target_is_directory=True);os.replace(link,current)
    finally:link.unlink(missing_ok=True)


def activate(base,data,config,composition,status,*,service_stopped):
    require_idle(status)
    if service_stopped is not True or _protected(data,config)!=composition['protected']: raise UpdateError('Stopped service/protected-state guard failed')
    if file_sha(Path(data)/'state/maintenance.json')!=composition['maintenanceSha256']: raise UpdateError('Owner maintenance hold changed')
    target=Path(base)/'releases'/composition['release']
    if json.loads(regular(target/'.backend-update.json'))!=composition or file_sha(target/'app/dist/index.html')!=composition['expectedFrontendIndexSha256']: raise UpdateError('Staged release changed')
    if _tree(target/'app')!=json.loads(regular(target/'.release-files.json',8*1024**2)): raise UpdateError('Staged app inventory changed')
    if sha(canonical(_tree(Path(base)/'releases'/composition['parentRelease'])))!=composition['parentTreeSha256']: raise UpdateError('Parent release changed since staging')
    _switch(base,composition['release'],composition['parentRelease'])


def rollback(base,data,config,composition,*,service_stopped):
    if service_stopped is not True: raise UpdateError('Stop the new service before rollback')
    if file_sha(Path(data)/'state/maintenance.json')!=composition['maintenanceSha256']: raise UpdateError('Owner maintenance hold changed')
    if json.loads(regular(Path(config)/'browser-access-mode.json',512))!={'schema':1,'mode':'open'}: raise UpdateError('Browser access marker changed')
    if any(file_sha(Path(config)/n)!=h for n,h in composition['protected']['markers'].items()): raise UpdateError('Config marker drift; no rollback overwrite')
    current=Path(base)/'current'
    if not current.is_symlink() or json.loads(regular(current.resolve()/'.backend-update.json'))!=composition: raise UpdateError('Rollback composition does not match current release')
    _switch(base,composition['parentRelease'],composition['release'])


def stopped_service():
    text=subprocess.check_output(['systemctl','show','swgoh-companion.service','--property=ActiveState,MainPID','--no-pager'],text=True)
    values=dict(line.split('=',1) for line in text.splitlines() if '=' in line)
    return values.get('ActiveState') in ('inactive','failed') and values.get('MainPID')=='0'


def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('digest')
    pre=sub.add_parser('preflight');pre.add_argument('--base',type=Path,default=Path('/opt/swgoh-companion'));pre.add_argument('--parent-release',default=PARENT);pre.add_argument('--frontend-index-sha256',default=INDEX);pre.add_argument('--config',type=Path,default=Path('/etc/swgoh-companion'));pre.add_argument('--update-receipt',type=Path);pre.add_argument('--update-receipt-sha256')
    verify=sub.add_parser('verify');verify.add_argument('--archive',type=Path,required=True);verify.add_argument('--receipt',type=Path,required=True);verify.add_argument('--receipt-sha256',required=True)
    b=sub.add_parser('build');b.add_argument('--expected-helper-sha256',required=True);b.add_argument('--output',type=Path,default=WORK);b.add_argument('--parent-release',default=PARENT);b.add_argument('--frontend-index-sha256',default=INDEX)
    for name in ('baseline-receipt','parent-composition','frontend-override'):
        b.add_argument('--'+name,type=Path);b.add_argument('--'+name+'-sha256')
    for command in ('stage','switch','rollback'):
        s=sub.add_parser(command);s.add_argument('--base',type=Path,default=Path('/opt/swgoh-companion'));s.add_argument('--data',type=Path,default=Path('/var/lib/swgoh-companion'));s.add_argument('--config',type=Path,default=Path('/etc/swgoh-companion'));s.add_argument('--composition',type=Path,required=True)
        if command!='rollback':s.add_argument('--status-snapshot',type=Path,required=True);s.add_argument('--maintenance-sha256',required=True)
        if command=='stage':s.add_argument('--archive',type=Path,required=True);s.add_argument('--receipt',type=Path,required=True);s.add_argument('--receipt-sha256',required=True)
    args=p.parse_args()
    if args.command=='digest':
        _,inventory,digest=helper_source();print(json.dumps({'helperTreeSha256':digest,'serverSha256':inventory['helper/server.py']['sha256'],'files':len(inventory)}));return
    if args.command=='build':
        r=build(expected_helper_sha256=args.expected_helper_sha256,output=args.output,parent=args.parent_release,index_sha256=args.frontend_index_sha256,baseline_receipt=args.baseline_receipt,baseline_receipt_sha256=args.baseline_receipt_sha256,parent_composition=args.parent_composition,parent_composition_sha256=args.parent_composition_sha256,frontend_override=args.frontend_override,frontend_override_sha256=args.frontend_override_sha256);print(json.dumps({k:r[k] for k in ('archiveSha256','archiveBytes','helperTreeSha256','serverSha256','deltaSha256')}));return
    if args.command=='preflight':
        receipt=None
        if args.update_receipt is not None:
            receipt,_=pinned_json(args.update_receipt,args.update_receipt_sha256);receipt_inventory(receipt)
        elif args.update_receipt_sha256 is not None: raise UpdateError('Preflight update receipt path required')
        print(json.dumps(preflight(args.base,expected_parent=args.parent_release,expected_index=args.frontend_index_sha256,config=args.config,receipt=receipt)));return
    if args.command=='verify':
        start=time.monotonic();r,files=verify_package(args.archive,args.receipt,args.receipt_sha256);print(json.dumps({'helperTreeSha256':r['helperTreeSha256'],'files':len(files),'verifiedSeconds':round(time.monotonic()-start,3),'filesChanged':0}));return
    if os.name!='posix' or os.geteuid()!=0 or not stopped_service(): raise UpdateError('Linux root and inactive helper/MainPID=0 required')
    # Owner supplies the captured final status privately after its idle hold.
    if args.command!='rollback':
        if args.status_snapshot.resolve().is_relative_to(args.base.resolve()) or args.status_snapshot.stat().st_mode&0o077 or time.time()-args.status_snapshot.stat().st_mtime>120: raise UpdateError('Fresh private status outside webroot required')
        status=json.loads(regular(args.status_snapshot,64*1024**2));require_idle(status)
        flag=json.loads(regular(args.data/'state/maintenance.json',16384))
        if flag.get('requested') is not True or file_sha(args.data/'state/maintenance.json')!=args.maintenance_sha256: raise UpdateError('Maintenance hold disappeared or changed')
    if args.command=='stage':
        if any(args.composition.resolve().is_relative_to(p.resolve()) for p in (args.base,args.data,args.config)): raise UpdateError('Composition receipt must stay in a separate private workspace')
        args.composition.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
        if args.composition.parent.is_symlink() or args.composition.parent.stat().st_uid!=0 or args.composition.parent.stat().st_mode&0o077: raise UpdateError('Composition workspace must be root-owned and private')
        r,files=verify_package(args.archive,args.receipt,args.receipt_sha256);composition=stage_clone(args.base,args.data,args.config,r,files,status,service_stopped=True,expected_maintenance_sha256=args.maintenance_sha256)
        args.composition.parent.mkdir(parents=True,exist_ok=True);_atomic(args.composition,canonical(composition),mode=0o600);print(json.dumps({'stagedRelease':composition['release'],'frontendPreserved':True,'serviceStarted':False}))
    elif args.command=='switch':
        activate(args.base,args.data,args.config,json.loads(regular(args.composition)),status,service_stopped=True);print('Backend-only current switch complete; service remains stopped')
    else:
        rollback(args.base,args.data,args.config,json.loads(regular(args.composition)),service_stopped=True);print('Current pointer rolled back; private state/config unchanged; service remains stopped')


if __name__=='__main__':
    try:main()
    except Exception as failure:
        print('Backend-only update stopped: '+(str(failure) if isinstance(failure,UpdateError) else type(failure).__name__),file=__import__('sys').stderr);raise SystemExit(1)
