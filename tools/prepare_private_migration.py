from contextlib import closing
"""Prepare one encrypted owner migration after the local companion is stopped.

Never prints or writes plaintext game sessions. The server's authenticated
public key is an input; its private key never leaves the server.
"""
import argparse,base64,json,os,socket,sqlite3,sys,tempfile,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from private_migration import AAD,_safe_public


def encode(value):return base64.b64encode(value).decode('ascii')


def _windows_tcp_listening():
 """Query the OS listener table: a filtered closed port may just time out."""
 import ctypes
 from ctypes import wintypes
 class Row(ctypes.Structure):
  _fields_=[(name,wintypes.DWORD) for name in ('state','localAddress','localPort','remoteAddress','remotePort','pid')]
 size=wintypes.DWORD()
 api=ctypes.windll.iphlpapi.GetExtendedTcpTable
 result=api(None,ctypes.byref(size),False,2,3,0)  # AF_INET, OWNER_PID_LISTENER
 if result not in (0,122) or not 4<=size.value<=16*1024*1024:raise RuntimeError('Cannot verify the local listener table')
 buffer=ctypes.create_string_buffer(size.value)
 if api(buffer,ctypes.byref(size),False,2,3,0)!=0:raise RuntimeError('Cannot verify the local listener table')
 count=wintypes.DWORD.from_buffer_copy(buffer).value
 if 4+count*ctypes.sizeof(Row)>size.value:raise RuntimeError('Invalid local listener table')
 return any(socket.ntohs(Row.from_buffer_copy(buffer,4+i*ctypes.sizeof(Row)).localPort & 0xffff)==5185 for i in range(count))


def require_stopped():
 if sys.platform=='win32':
  if _windows_tcp_listening():raise ValueError('Stop the idle local companion before exporting saved accounts')
  return
 try:
  with socket.create_connection(('127.0.0.1',5185),timeout=1):raise ValueError('Stop the idle local companion before exporting saved accounts')
 except ConnectionRefusedError:pass


def build_payload(status,store,source_dir,browser=None):
 if not isinstance(status,dict) or status.get('busy') or (status.get('multiRun') or {}).get('running') or (status.get('operationProgress') or {}).get('running'):raise ValueError('Wait until every local account job has stopped')
 rows=[row for row in store.list_accounts() if not row.get('legacy')]
 if not rows:raise ValueError('No saved accounts are available to migrate')
 accounts=[]
 for row in rows:
  record=store.load(row['allyCode'])
  if record is None:raise ValueError('A saved account disappeared during migration')
  accounts.append(dict(allyCode=row['allyCode'],name=row['name'],session=record))
 files={};source=Path(source_dir)
 # Consistent SQLite backups retain original sequence IDs and baselines even
 # when a closed companion left a WAL file from its last confirmed event.
 with tempfile.TemporaryDirectory(prefix='migration-backup-') as temporary:
  for name in ('telemetry.sqlite3','cantina-unlocks.sqlite3'):
   original=source/name
   if not original.exists():continue
   target=Path(temporary)/name
   with closing(sqlite3.connect(original.resolve().as_uri()+'?mode=ro',uri=True)) as src,closing(sqlite3.connect(target)) as dst:
    src.backup(dst)
    if dst.execute('PRAGMA quick_check').fetchone()!=('ok',):raise ValueError('A history backup failed validation')
   files[name]=encode(target.read_bytes())
 for name in ('quest-history.json','shipment-watcher.json'):
  if not (source/name).exists():continue
  value=json.loads((source/name).read_text(encoding='utf-8'));_safe_public(value)
  if name=='shipment-watcher.json':value['enabled']=False
  files[name]=encode(json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode())
 codes={row['allyCode'] for row in accounts}
 cached=[{key:value for key,value in row.items() if key not in ('questToasts','resourceDeltas')} for row in status.get('accountBalances',{}).get('accounts',[]) if str(row.get('allyCode')) in codes]
 _safe_public(cached)
 files['cached-accounts.json']=encode(json.dumps(dict(schema=1,accounts=cached),ensure_ascii=False,separators=(',',':'),allow_nan=False).encode())
 if browser:
  _safe_public(browser)
  files['browser-settings.json']=encode(json.dumps(browser,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode())
 return dict(schema=1,migrationId=uuid.uuid4().hex,accounts=accounts,files=files)


def seal(payload,public_pem):
 public=serialization.load_pem_public_key(public_pem)
 if public.key_size<2048:raise ValueError('A strong migration transport key is required')
 key=AESGCM.generate_key(bit_length=256);nonce=os.urandom(12)
 wrapped=public.encrypt(key,padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
 contents=json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
 return dict(schema=1,wrappedKey=encode(wrapped),nonce=encode(nonce),ciphertext=encode(AESGCM(key).encrypt(nonce,contents,AAD)))


def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--idle-status',required=True);parser.add_argument('--public-key',required=True);parser.add_argument('--output',required=True);parser.add_argument('--browser-settings')
 args=parser.parse_args()
 # A stopped local process is the handoff lock: no local watcher or game job
 # can rotate account state while the initial private-server package is made.
 require_stopped()
 import session_store
 from runtime_config import data_directory
 status=json.loads(Path(args.idle_status).read_text(encoding='utf-8'))
 browser=json.loads(Path(args.browser_settings).read_text(encoding='utf-8')) if args.browser_settings else None
 payload=build_payload(status,session_store,data_directory(),browser)
 envelope=seal(payload,Path(args.public_key).read_bytes());output=Path(args.output)
 output.parent.mkdir(parents=True,exist_ok=True);descriptor=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(descriptor,'w',encoding='utf-8') as stream:json.dump(envelope,stream,separators=(',',':'));stream.flush();os.fsync(stream.fileno())
 print(json.dumps(dict(encrypted=True,accounts=len(payload['accounts']),files=len(payload['files']),bytes=output.stat().st_size)))

if __name__=='__main__':
 try:main()
 except Exception:
  print('Private migration preparation failed; no credential values were printed.',file=sys.stderr);sys.exit(1)
