"""Package application files only; never the user's vault, state, logs or keys."""
import hashlib,json,subprocess,tarfile
from datetime import datetime,timezone
from pathlib import Path

root=Path(__file__).resolve().parents[1]
work=root/'work/private-deployment';build=root/'work/private-app-build'
assert (build/'index.html').is_file()
files={}
for path in (root/'helper').rglob('*'):
 if path.is_file() and '__pycache__' not in path.parts and path.suffix!='.pyc' and path.name!='smart_burst_intents.py':files['app/'+path.relative_to(root).as_posix()]=path
for path in build.rglob('*'):
 if path.is_file() and not path.relative_to(build).as_posix().startswith('work/'):files['app/dist/'+path.relative_to(build).as_posix()]=path
for directory in ['character-models','local-native-audio']:
 for path in (root/'dist'/directory).rglob('*'):
  if path.is_file():files['app/dist/'+path.relative_to(root/'dist').as_posix()]=path
files['app/assets/roster/catalogue.json']=root/'assets/roster/catalogue.json'
for name in files:
 assert not any(part in ('.git','__pycache__') for part in Path(name).parts)
 assert Path(name).suffix.lower() not in ('.key','.pem','.sqlite3','.db','.log','.pyc','.jsonl')
bundle=work/'companion-app.tar.gz';manifest={}
with tarfile.open(bundle,'w:gz',compresslevel=1) as archive:
 for name,path in sorted(files.items()):
  before=path.stat();archive.add(path,arcname=name,recursive=False);manifest[name]=hashlib.sha256(path.read_bytes()).hexdigest();after=path.stat()
  if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise RuntimeError('Application source changed while packaging; discard this package')
with bundle.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
meta=dict(schema=1,sha256=digest,bytes=bundle.stat().st_size,files=len(files),sourceCommit=subprocess.run(['git','rev-parse','HEAD'],cwd=root,capture_output=True,text=True,check=True).stdout.strip(),workingSourceChanges=True,containsAccounts=False,containsUserHistory=False,createdAt=datetime.now(timezone.utc).isoformat())
(work/'bundle.json').write_text(json.dumps(meta,indent=2),encoding='utf-8');(work/'bundle-files.json').write_text(json.dumps(manifest),encoding='utf-8')
names=['test_private_session_store.py','test_private_journal.py','test_private_migration.py','test_private_telemetry_outbox.py','test_private_run_log.py','test_private_deploy.py','test_prepare_private_migration.py','test_runtime_config.py','test_maintenance_gate.py','test_daily_reset.py','test_telemetry_history.py','test_account_view_actions.py','test_account_inspection.py','test_live_controls.py','test_smart_preflight.py','test_galactic_war_unlock.py','test_roster_identity.py']
with tarfile.open(work/'private-tests.tar.gz','w:gz',compresslevel=1) as archive:
 for name in names:archive.add(root/'tests'/name,arcname='tests/'+name)
 for name in ['check_private_service.py','prepare_private_migration.py']:archive.add(root/'tools'/name,arcname='tools/'+name)
 for path in (root/'deploy/private-service').iterdir():
  if path.is_file():archive.add(path,arcname='deploy/private-service/'+path.name)
print(json.dumps(meta))
