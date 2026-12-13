"""Private daily operation logs. These observations never confirm game rewards."""
import json,os,re,threading,time,uuid
from datetime import datetime,timezone
from runtime_config import server_mode,data_directory
_lock=threading.RLock();_boot=uuid.uuid4().hex;_last_sync=0.;_error=None

def append(row):
 global _last_sync,_error
 if not server_mode():return
 try:
  clean={key:row[key] for key in ('id','time','message','level','category','accountName') if key in row}
  clean.update(schema=1,eventId=f'{_boot}:{row["id"]}',kind='operation-log',source='companion-observation',occurredAtUtc=datetime.fromtimestamp(row['time'],timezone.utc).isoformat())
  # The existing producer contract excludes request bodies/credentials. Apply
  # an extra fail-closed bound/redaction before archiving human-readable text.
  for key,value in list(clean.items()):
   if isinstance(value,str):
    value=re.sub(r'https?://[^\s]+','[endpoint]',value)
    value=re.sub(r'(?i)\b(authid|token|authorization|password|cookie)\s*[:=]\s*[^\s]+',r'\1=[redacted]',value)
    clean[key]=value[:1000]
  with _lock:
   directory=data_directory()/'logs'/'operations';directory.mkdir(mode=0o700,parents=True,exist_ok=True)
   path=directory/(datetime.fromtimestamp(row['time'],timezone.utc).strftime('%Y-%m-%d')+'.jsonl')
   descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_APPEND|getattr(os,'O_NOFOLLOW',0),0o600)
   try:
    raw=(json.dumps(clean,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()
    if os.write(descriptor,raw)!=len(raw):raise OSError('Incomplete operation log write')
    if time.monotonic()-_last_sync>=1:os.fsync(descriptor);_last_sync=time.monotonic()
   finally:os.close(descriptor)
   _error=None
 except (OSError,ValueError,TypeError,KeyError):_error='Private operation history could not be written.'

def public():return {'durable':server_mode(),'error':_error}
