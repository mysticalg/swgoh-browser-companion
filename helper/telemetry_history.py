"""Bounded per-account confirmed history. No RPC payloads or session records."""
import hashlib,json,math,os,re,sqlite3,threading,time
from contextlib import contextmanager
from pathlib import Path

def _number(value):return type(value) in (int,float) and math.isfinite(value) and 0<=value<=2**53-1
def _code(value):
 value=str(value or '').replace('-','')
 if not re.fullmatch(r'\d{9}',value):raise ValueError('Stable ally code required')
 return value
def _item(row):
 if not isinstance(row,dict) or type(row.get('id')) not in (str,int) or not str(row['id']) or not isinstance(row.get('category'),str) or not _number(row.get('quantity')):return None
 result=dict(id=str(row['id'])[:200],category=row['category'][:60],quantity=row['quantity'])
 if isinstance(row.get('name'),str):result['name']=row['name'][:240]
 if _number(row.get('bonus')):result['bonus']=row['bonus']
 return result
def _profile(profile):
 result={key:profile[key] for key in ('level','highestGalacticPower','rosterCount','syncedAt') if _number(profile.get(key))}
 for key in ('allyCode','name','snapshotRevision'):
  if isinstance(profile.get(key),str):result[key]=profile[key][:240]
 for key,fields in [('currencies',('type','quantity')),('energy',('type','current','maximum'))]:
  if isinstance(profile.get(key),list):result[key]=[{field:row[field] for field in fields if _number(row.get(field))} for row in profile[key][:100] if isinstance(row,dict)]
 if isinstance(profile.get('inventoryItems'),list):result['inventoryItems']=[item for row in profile['inventoryItems'][:6000] if (item:=_item(row))]
 if isinstance(profile.get('objectives'),list):
  result['objectives']=[]
  for row in profile['objectives'][:2000]:
   if not isinstance(row,dict) or not isinstance(row.get('id'),str):continue
   result['objectives'].append(dict(id=row['id'],claimed=bool(row.get('claimed')),ready=bool(row.get('ready')),tasks=[{key:task[key] for key in ('id','current','target') if key in task and (key=='id' or _number(task[key]))} for task in row.get('tasks',[])[:40] if isinstance(task,dict)]))
 return result
def _values(profile):
 values={}
 for kind,key,amount in [('currency','currencies','quantity'),('energy','energy','current')]:
  for row in profile.get(key,[]):
   if 'type' in row and amount in row:values[f'{kind}:{row["type"]}']=row[amount]
 for row in profile.get('inventoryItems',[]):
  if row['category'] not in ('Currencies','Energy'):values['item:'+json.dumps([row['category'],str(row['id'])])]=row['quantity']
 return values

class TelemetryHistory:
 def __init__(self,path,per_account=1000,total=6000,journal=None):self.path=Path(path);self.per_account=per_account;self.total=total;self.journal=journal;self.lock=threading.RLock();self.connection=None
 @contextmanager
 def _db(self):
  if self.connection is None:
   self.path.parent.mkdir(parents=True,exist_ok=True);db=sqlite3.connect(self.path,timeout=3,check_same_thread=False)
   db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA synchronous=NORMAL')
   db.execute('CREATE TABLE IF NOT EXISTS events(sequence INTEGER PRIMARY KEY AUTOINCREMENT,event_id TEXT UNIQUE,code TEXT,t REAL,kind TEXT,payload TEXT)')
   db.execute('CREATE INDEX IF NOT EXISTS events_account ON events(code,sequence)')
   db.execute('CREATE TABLE IF NOT EXISTS accounts(code TEXT PRIMARY KEY,payload TEXT)')
   if self.journal is not None:db.execute('CREATE TABLE IF NOT EXISTS journal_outbox(event_id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
   self.connection=db
  with self.connection:yield self.connection
 def close(self):
  with self.lock:
   if self.connection is not None:self.connection.close();self.connection=None
 def _insert(self,db,code,event_id,kind,payload,at):
  encoded=json.dumps(payload,separators=(',',':'),allow_nan=False)
  if len(encoded)>500000:raise ValueError('Telemetry sample exceeds bound')
  inserted=db.execute('INSERT OR IGNORE INTO events(event_id,code,t,kind,payload) VALUES(?,?,?,?,?)',(event_id,code,at,kind,encoded)).rowcount
  if not inserted:return False
  if self.journal is not None:
   sequence=db.execute('SELECT sequence FROM events WHERE event_id=?',(event_id,)).fetchone()[0]
   event=dict(sequence=sequence,eventId=event_id,allyCode=code,occurredAt=at,kind=kind,**payload)
   db.execute('INSERT OR IGNORE INTO journal_outbox VALUES(?,?)',(event_id,json.dumps(event,separators=(',',':'),allow_nan=False)))
  if self.per_account:db.execute('DELETE FROM events WHERE code=? AND sequence NOT IN (SELECT sequence FROM events WHERE code=? ORDER BY sequence DESC LIMIT ?)',(code,code,self.per_account))
  if self.total:db.execute('DELETE FROM events WHERE sequence NOT IN (SELECT sequence FROM events ORDER BY sequence DESC LIMIT ?)',(self.total,))
  return True
 def append(self,code,event_id,kind,payload,at=None):
  code=_code(code);at=time.time() if at is None else at
  if not isinstance(event_id,str) or not event_id or len(event_id)>300 or not _number(at) or not isinstance(payload,dict):raise ValueError('Identified event and timestamp required')
  with self.lock,self._db() as db:inserted=self._insert(db,code,event_id,kind,payload,at)
  self.flush_journal()
  return inserted
 def snapshot(self,profile):
  code=_code(profile.get('allyCode'));revision=profile.get('snapshotRevision')
  if not isinstance(revision,str) or not revision:return False
  clean=_profile(profile);detailed='objectives' in clean or 'inventoryItems' in clean
  identity='snapshot:'+hashlib.sha256(f'{code}:{revision}:{detailed}'.encode()).hexdigest()
  with self.lock,self._db() as db:
   old=db.execute('SELECT payload FROM accounts WHERE code=?',(code,)).fetchone()
   before=json.loads(old[0]) if old else {}
   if clean.get('syncedAt',0)<before.get('syncedAt',0):return False
   after={**before,**clean};prior=_values(before);current=_values(after)
   if 'inventoryItems' in clean:
    for key in prior:
     if key.startswith('item:') and key not in current:current[key]=0
   deltas=[dict(key=key,before=prior[key],after=value,gained=max(0,value-prior[key]),spent=max(0,prior[key]-value),source='confirmed-snapshot-delta') for key,value in current.items() if key in prior and prior[key]!=value]
   old_tasks={task.get('id'):task.get('current') for row in before.get('objectives',[]) for task in row['tasks'] if task.get('id')}
   progress=[dict(id=task['id'],before=old_tasks[task['id']],after=task['current'],gained=max(0,task['current']-old_tasks[task['id']])) for row in clean.get('objectives',[]) for task in row['tasks'] if task.get('id') in old_tasks and _number(old_tasks[task['id']]) and _number(task.get('current')) and task['current']!=old_tasks[task['id']]]
   old_claims={row['id']:row['claimed'] for row in before.get('objectives',[])}
   claims=[row['id'] for row in clean.get('objectives',[]) if row['claimed'] and old_claims.get(row['id']) is False]
   payload=dict(source='confirmed-snapshot',revision=revision,baseline=not bool(before),incomplete=True,profile=clean,deltas=deltas,questProgress=progress,claims=claims)
   if not self._insert(db,code,identity,'snapshot',payload,profile.get('syncedAt') or time.time()):return False
   db.execute('INSERT OR REPLACE INTO accounts VALUES(?,?)',(code,json.dumps(after,separators=(',',':'))))
  self.flush_journal()
  return True
 def grants(self,code,receipt_id,items,at=None,revision=None):
  if not isinstance(receipt_id,str) or not receipt_id:raise ValueError('Stable receipt identity required')
  clean=[item for row in items if (item:=_item(row))]
  if not clean:return False
  return self.append(code,'grant:'+hashlib.sha256(f'{code}:{receipt_id}'.encode()).hexdigest(),'item-grant',dict(source='verified-receipt',receiptId=receipt_id,verifiedRevision=revision,items=clean),at)
 def battle(self,event):
  if event.get('source')!='confirmed-battle-result' or event.get('confirmed') is not True:raise ValueError('Authoritative confirmed battle result required')
  allowed={'battlesCompleted','wins','losses','kills','damageDealt','damageTaken','healing','debuffsApplied','buffsApplied','assists','revives','criticalHits','turns'}
  metrics=event.get('metrics',{})
  if not metrics or any(key not in allowed or not _number(value) or key not in {'damageDealt','damageTaken','healing'} and type(value) is not int for key,value in metrics.items()) or not _number(event.get('occurredAt')):raise ValueError('Invalid battle telemetry')
  return self.append(event.get('allyCode'),'battle:'+event['eventId'],'battle',dict(source='confirmed-battle-result',confirmed=True,metrics=metrics),event.get('occurredAt'))
 def flush_journal(self):
  if self.journal is None:return 0
  count=0
  with self.lock:
   while True:
    with self._db() as db:
     rows=db.execute('SELECT event_id,payload FROM journal_outbox ORDER BY rowid LIMIT 100').fetchall()
     if not rows:return count
     for identity,payload in rows:
      self.journal.append(json.loads(payload))
      db.execute('DELETE FROM journal_outbox WHERE event_id=?',(identity,))
      count+=1
 def history(self,after=0,limit=1000,code=None):
  if type(after) is not int or after<0 or type(limit) is not int or not 1<=limit<=2000:raise ValueError('Invalid telemetry cursor')
  self.flush_journal()
  with self.lock,self._db() as db:
   query='SELECT sequence,event_id,code,t,kind,payload FROM events WHERE sequence>?';args=[after]
   if code:query+=' AND code=?';args.append(_code(code))
   query+=' ORDER BY sequence LIMIT ?';args.append(limit);rows=db.execute(query,args).fetchall();first=db.execute('SELECT MIN(sequence) FROM events').fetchone()[0]
  return dict(version=1,events=[dict(sequence=s,eventId=i,allyCode=c,occurredAt=t,kind=k,**json.loads(p)) for s,i,c,t,k,p in rows],cursor=rows[-1][0] if rows else after,retentionGap=bool(first and after<first-1),hasMore=len(rows)==limit)

_history=None
def instance():
 global _history
 if _history is None:
  from runtime_config import server_mode,data_directory
  if server_mode():
   from private_journal import PrivateJournal
   journal=PrivateJournal(data_directory()/'logs'/'telemetry',web_roots=(Path(__file__).resolve().parents[1]/'dist',))
   _history=TelemetryHistory(data_directory()/'telemetry.sqlite3',per_account=0,total=0,journal=journal)
  else:_history=TelemetryHistory(data_directory()/'telemetry.sqlite3')
 return _history
def record_snapshot(profile):
 try:return instance().snapshot(profile)
 except (OSError,ValueError,TypeError,sqlite3.Error):return False
def record_grants(code,receipt_id,items,revision=None):
 try:return instance().grants(code,receipt_id,items,revision=revision)
 except (OSError,ValueError,TypeError,sqlite3.Error):return False
