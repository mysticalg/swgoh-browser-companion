from contextlib import closing
"""One initial encrypted import into an idle, authenticated private companion.

The HTTPS proxy authenticates the entire application, including these routes.
The import additionally needs the ordinary same-origin nonce and is unavailable
after accounts have been installed. No game request is made here.
"""
import base64,hashlib,json,os,re,shutil,sqlite3,threading,uuid
from pathlib import Path
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from runtime_config import data_directory,server_mode
from private_session_store import PrivateSessionStore,validate,normalize_ally_code

AAD=b'SWGoH private migration v1'
MAX_ENVELOPE=134_217_728
FILES=frozenset(('telemetry.sqlite3','cantina-unlocks.sqlite3','quest-history.json',
                 'shipment-watcher.json','cached-accounts.json','browser-statistics.json','browser-settings.json'))
_lock=threading.Lock()


def _decode(value,limit):
 if not isinstance(value,str) or len(value)>limit*4//3+8:raise ValueError('Invalid encrypted import')
 try:result=base64.b64decode(value,validate=True)
 except Exception:raise ValueError('Invalid encrypted import') from None
 if len(result)>limit:raise ValueError('Encrypted import exceeds its bound')
 return result


def public_key():
 if not server_mode():raise ValueError('Private-service migration is not enabled')
 key=serialization.load_pem_private_key(Path(os.environ['SWGOH_MIGRATION_KEY_FILE']).read_bytes(),password=None)
 pem=key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo)
 return dict(schema=1,algorithm='RSA-OAEP-SHA256+AES-256-GCM',publicKey=pem.decode('ascii'),sha256=hashlib.sha256(pem).hexdigest())


def open_envelope(envelope,key_file):
 try:
  if not isinstance(envelope,dict) or set(envelope)!={'schema','wrappedKey','nonce','ciphertext'} or envelope['schema']!=1:raise ValueError()
  key=serialization.load_pem_private_key(Path(key_file).read_bytes(),password=None)
  secret=key.decrypt(_decode(envelope['wrappedKey'],1024),padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
  nonce=_decode(envelope['nonce'],12)
  if len(secret)!=32 or len(nonce)!=12:raise ValueError()
  return json.loads(AESGCM(secret).decrypt(nonce,_decode(envelope['ciphertext'],MAX_ENVELOPE),AAD))
 except Exception:raise ValueError('Encrypted migration could not be authenticated') from None


def _json(bytes_value):
 try:return json.loads(bytes_value)
 except (ValueError,UnicodeError):raise ValueError('Invalid migration history file') from None


def _safe_public(value,depth=0):
 if depth>40:raise ValueError('Migration history is too deeply nested')
 if isinstance(value,dict):
  forbidden={'token','authid','endpoint','password','authorization','cookie','credentials','nonce','session'}
  if any(str(k).lower() in forbidden for k in value):raise ValueError('Raw credentials do not belong in history files')
  for child in value.values():_safe_public(child,depth+1)
 elif isinstance(value,list):
  for child in value:_safe_public(child,depth+1)


def _validate_file(name,contents,path,accounts):
 if name.endswith('.sqlite3'):
  if not contents.startswith(b'SQLite format 3\x00'):raise ValueError('Invalid SQLite migration snapshot')
  path.write_bytes(contents);os.chmod(path,0o600)
  with closing(sqlite3.connect('file:'+path.as_posix()+'?mode=ro',uri=True)) as db:
   if db.execute('PRAGMA quick_check').fetchone()!=('ok',):raise ValueError('SQLite migration snapshot failed validation')
  return
 value=_json(contents);_safe_public(value)
 if name=='shipment-watcher.json':
  if not isinstance(value,dict):raise ValueError('Invalid shipment watcher configuration')
  value['enabled']=False
 if name=='cached-accounts.json':
  if not isinstance(value,dict) or set(value)!={'schema','accounts'} or value['schema']!=1 or not isinstance(value['accounts'],list):raise ValueError('Invalid cached accounts')
  for row in value['accounts']:
   if not isinstance(row,dict) or normalize_ally_code(str(row.get('allyCode',''))) not in accounts:raise ValueError('Cached account identity does not match the imported vault')
 path.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8');os.chmod(path,0o600)


def import_envelope(envelope,*,busy=False):
 if not server_mode() or os.environ.get('SWGOH_AUTOMATION_ENABLED')=='1' or busy:raise ValueError('An idle read-only private service is required')
 with _lock:
  data=data_directory();key_file=Path(os.environ['SWGOH_SESSION_KEY_FILE'])
  existing=PrivateSessionStore(data/'sessions',key_file,web_roots=(Path(__file__).resolve().parents[1]/'dist',))
  if existing.available() or (data/'migration-complete.json').exists():raise ValueError('This private service already has imported accounts')
  payload=open_envelope(envelope,os.environ['SWGOH_MIGRATION_KEY_FILE'])
  if not isinstance(payload,dict) or set(payload)!={'schema','migrationId','accounts','files'} or payload['schema']!=1 or not re.fullmatch(r'[a-f0-9]{32}',str(payload['migrationId'])):raise ValueError('Invalid migration package')
  if not isinstance(payload['accounts'],list) or not 1<=len(payload['accounts'])<=50 or not isinstance(payload['files'],dict) or set(payload['files'])-FILES:raise ValueError('Invalid migration package inventory')
  codes=set()
  for row in payload['accounts']:
   if not isinstance(row,dict) or set(row)!={'allyCode','name','session'} or not normalize_ally_code(row['allyCode']) or row['allyCode'] in codes or not isinstance(row['name'],str) or not 1<=len(row['name'])<=256:raise ValueError('Invalid migration account identity')
   validate(row['session']);codes.add(row['allyCode'])
  stage=data.parent/('.import-'+uuid.uuid4().hex);stage.mkdir(mode=0o700,parents=False)
  previous=None
  try:
   store=PrivateSessionStore(stage/'sessions',key_file,web_roots=(Path(__file__).resolve().parents[1]/'dist',))
   for row in payload['accounts']:store.save(row['session'],row['allyCode'],row['name'])
   for name,encoded in payload['files'].items():_validate_file(name,_decode(encoded,MAX_ENVELOPE//2),stage/name,codes)
   # Archive retained confirmed history as real per-account log files as well
   # as preserving its original SQLite sequences and account baselines.
   if (stage/'telemetry.sqlite3').exists():
    from telemetry_history import TelemetryHistory
    from private_journal import PrivateJournal
    history=TelemetryHistory(stage/'telemetry.sqlite3',per_account=0,total=0)
    journal=PrivateJournal(stage/'logs'/'telemetry',web_roots=(Path(__file__).resolve().parents[1]/'dist',))
    try:
     after=0
     while True:
      page=history.history(after=after,limit=1000)
      journal.import_events(page['events']);after=page['cursor']
      if not page['hasMore']:break
    finally:history.close()
   marker=dict(schema=1,migrationId=payload['migrationId'],accounts=len(codes),files=sorted(payload['files']),automationEnabled=False)
   (stage/'migration-complete.json').write_text(json.dumps(marker),encoding='utf-8');os.chmod(stage/'migration-complete.json',0o600)
   # The live process is read-only. Restart after this atomic directory cutover
   # to release any empty pre-import SQLite handles and initialize new caches.
   previous=data.parent/('.before-import-'+uuid.uuid4().hex)
   data.rename(previous)
   try:stage.rename(data)
   except Exception:previous.rename(data);previous=None;raise
   return dict(imported=True,accounts=len(codes),files=len(payload['files']),restartRequired=True,automationEnabled=False)
  finally:
   if stage.exists():shutil.rmtree(stage)
   # Keep the pre-import directory private for explicit recovery; never delete
   # unknown prior files merely because their account vault was empty.


def restore_cached_accounts(state):
 if not server_mode():return
 try:
  value=_json((data_directory()/'cached-accounts.json').read_bytes());_safe_public(value)
  if value.get('schema')==1 and isinstance(value.get('accounts'),list):
   state['accountBalances']=dict(running=False,accounts=value['accounts'])
 except (OSError,ValueError,TypeError):return
