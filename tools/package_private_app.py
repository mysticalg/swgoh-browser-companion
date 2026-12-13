"""Package application files only; never the user's vault, state, logs or keys."""
import ast,hashlib,json,subprocess,tarfile,sys
from datetime import datetime,timezone
from pathlib import Path

root=Path(__file__).resolve().parents[1]
work=root/'work/private-deployment';build=root/'work/private-app-build'
assert (build/'index.html').is_file()
names=['test_private_session_store.py','test_private_journal.py','test_private_migration.py','test_private_telemetry_outbox.py','test_private_run_log.py','test_private_held_inputs.py','test_private_scene_preferences.py','test_private_deploy.py','test_prepare_private_migration.py','test_runtime_config.py','test_maintenance_gate.py','test_daily_reset.py','test_telemetry_history.py','test_account_view_actions.py','test_account_inspection.py','test_live_controls.py','test_smart_preflight.py','test_galactic_war_unlock.py','test_roster_identity.py','test_smart_burst.py','test_smart_burst_intents.py','test_smart.py','test_farming_receipts.py','test_smart_burst_integration.py']
names.append('test_shipment_watcher.py')
names.append('test_private_idle_update.py')
names.append('test_private_frontend_transport.py')
# Include local fixture modules imported by the selected tests, transitively.
for name in names:
 for node in ast.walk(ast.parse((root/'tests'/name).read_text(encoding='utf-8-sig'))):
  imports=([node.module] if isinstance(node,ast.ImportFrom) and node.module else [alias.name for alias in node.names] if isinstance(node,ast.Import) else [])
  for module in imports:
   dependency=module.split('.')[0]+'.py'
   if dependency.startswith('test_') and dependency not in names:
    assert (root/'tests'/dependency).is_file(), 'Missing local test fixture '+dependency
    names.append(dependency)
assert all((root/'tests'/name).is_file() for name in names)
def package_tests():
 with tarfile.open(work/'private-tests.tar.gz','w:gz',compresslevel=1) as archive:
  for name in names:archive.add(root/'tests'/name,arcname='tests/'+name)
  for name in ['check_private_service.py','prepare_private_migration.py','private_frontend_transport.py']:archive.add(root/'tools'/name,arcname='tools/'+name)
  for path in (root/'deploy/private-service').iterdir():
   if path.is_file():archive.add(path,arcname='deploy/private-service/'+path.name)
if '--tests-only' in sys.argv:
 package_tests();print('Private test archive updated');raise SystemExit(0)
files={};retained=work/'retained-assets'
previous=work/'companion-app.tar.gz'
if previous.exists():
 old=json.loads((work/'bundle.json').read_text(encoding='utf-8'));known=json.loads((work/'bundle-files.json').read_text(encoding='utf-8'))
 with previous.open('rb') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==old['sha256']
 # Keep prior content-addressed client assets available for already-open tabs.
 # Only verified public application assets are copied, never helper/state data.
 with tarfile.open(previous,'r:gz') as archive:
  for member in archive:
   if not member.name.startswith('app/dist/assets/') or not member.isfile():continue
   relative=Path(member.name).relative_to('app/dist/assets')
   assert '..' not in relative.parts and not relative.is_absolute() and member.name in known and member.size<=512*1024*1024
   target=retained/relative;assert target.resolve().is_relative_to(retained.resolve()) and not target.is_symlink()
   data=archive.extractfile(member).read();assert hashlib.sha256(data).hexdigest()==known[member.name]
   target.parent.mkdir(parents=True,exist_ok=True)
   if target.exists():assert hashlib.sha256(target.read_bytes()).hexdigest()==known[member.name]
   else:target.write_bytes(data)
 for path in retained.rglob('*'):
  if path.is_file():
   assert not path.is_symlink() and path.resolve().is_relative_to(retained.resolve())
   files['app/dist/assets/'+path.relative_to(retained).as_posix()]=path
for path in (root/'helper').rglob('*'):
 if path.is_file() and '__pycache__' not in path.parts and path.suffix!='.pyc':files['app/'+path.relative_to(root).as_posix()]=path
for path in build.rglob('*'):
 if path.is_file() and not path.relative_to(build).as_posix().startswith('work/'):
  name='app/dist/'+path.relative_to(build).as_posix()
  if name in files:assert hashlib.sha256(files[name].read_bytes()).digest()==hashlib.sha256(path.read_bytes()).digest(),'Content-addressed asset changed bytes'
  files[name]=path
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
package_tests()
print(json.dumps(meta))
