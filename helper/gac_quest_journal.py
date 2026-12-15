"""Private, credential-free admission ledger. Uncertain native writes never replay.

The owning account queue remains responsible for exclusive Session access. This
ledger survives module/process reloads; it never clears uncertainty by guessing
from a quest counter. A new native round has a separate key.
"""
import hashlib,json,os,threading,time,uuid
from pathlib import Path

_lock=threading.RLock()

class Journal:
 def __init__(self,path=None):self.path=Path(path) if path else None;self.memory={}
 def read(self):
  if self.path is None:return self.memory
  try:
   value=json.loads(self.path.read_text(encoding='utf-8'))
   if value.get('schema')!=1 or not isinstance(value.get('rounds'),dict):raise ValueError('schema')
   return value['rounds']
  except FileNotFoundError:return {}
  except (ValueError,TypeError,AttributeError):raise RuntimeError('Grand Arena attempt ledger needs reconciliation; no battle sent') from None
 def write(self,rows):
  if self.path is None:self.memory=rows;return
  self.path.parent.mkdir(parents=True,exist_ok=True)
  temp=self.path.with_name(self.path.name+'.'+uuid.uuid4().hex+'.tmp')
  try:
   with temp.open('x',encoding='utf-8') as f:
    json.dump(dict(schema=1,rounds=rows),f,separators=(',',':'));f.flush();os.fsync(f.fileno())
   os.replace(temp,self.path)
  finally:
   if temp.exists():temp.unlink()
 def key(self,player,match):
  return hashlib.sha256(json.dumps([player,match['eventId'],match['matchId'],match.get('round'),match['endsAt']],separators=(',',':')).encode()).hexdigest()
 def state(self,key):
  with _lock:return self.read().get(key,dict(used=[],attempts=[]))
 def begin(self,key,units,target,run_id,maximum,criteria_routes=None):
  with _lock:
   rows=self.read();state=rows.setdefault(key,dict(used=[],attempts=[]))
   reason=blocked(state,maximum,run_id,criteria_routes)
   if reason:raise RuntimeError(reason)
   if set(units)&set(state['used']):raise RuntimeError('Grand Arena units were already consumed; no repeat sent')
   row=dict(id=uuid.uuid4().hex,state='starting',units=units,targetId=target,runId=run_id,startedAt=time.time())
   if criteria_routes is not None:row['criteriaRoutes']=criteria_routes
   state['attempts'].append(row);self.write(rows);return row['id']
 def update(self,key,identifier,state,**facts):
  with _lock:
   rows=self.read();round_row=rows[key];row=next(r for r in round_row['attempts'] if r['id']==identifier)
   row.update(state=state,updatedAt=time.time(),**facts)
   if state in ('started','finishing','finished','verified','no-progress','native-finalized'):
    round_row['used']=sorted(set(round_row['used'])|set(row['units']))
   self.write(rows)

def paused_routes(state):
 result=set()
 for row in state.get('attempts',[]):
  if row['state'] not in ('verified','no-progress'):continue
  proof=row.get('questState',{})
  for quest,values in proof.items():
   before=values.get('before');after=values.get('after')
   advanced=bool(before and after and (after['current']>before['current'] or after.get('claimed') and not before.get('claimed')))
   if not advanced:result.add((quest,row.get('criteriaRoutes',{}).get(quest,'legacy-single-tag-v1')))
 return result

def blocked(state,maximum,run_id,criteria_routes=None):
 attempts=state.get('attempts',[])
 if any(r['state'] in ('starting','started','finishing','finished') for r in attempts):return 'An earlier Grand Arena entry or outcome needs authoritative reconciliation; no replay sent'
 if any(r['state']=='rejected' for r in attempts):return 'Grand Arena entry was rejected in this round; reconcile its context before another attempt'
 if any(r['state']=='no-progress' and not r.get('questState') for r in attempts):return 'An earlier Grand Arena outcome has no saved quest proof; authoritative reconciliation is required'
 if criteria_routes is None and any(r['state']=='no-progress' for r in attempts):return 'An earlier Grand Arena outcome advanced no saved quest counter; inspect its quest criteria before another entry'
 if criteria_routes and any((quest,route) in paused_routes(state) for quest,route in criteria_routes.items()):return 'This Grand Arena quest criteria plan already advanced no saved counter; no repeat sent'
 if sum(r.get('runId')==run_id for r in attempts)>=maximum:return 'Grand Arena battle allowance for this account/run is exhausted'
 return None

def for_session(session):
 if hasattr(session,'_gac_quest_journal'):
  existing=session._gac_quest_journal
  if not isinstance(existing,Journal):
   # Idle feature reload preserves Session objects. Rebind the implementation
   # without deleting or changing a durable attempt or its consumed units.
   current=Journal(existing.path);current.memory=existing.memory;session._gac_quest_journal=current
  return session._gac_quest_journal
 from protocol import native_session,text
 if native_session(session):
  from runtime_config import data_directory
  player=text(session._initial,1)
  if not player:raise RuntimeError('Missing native account identity; no Grand Arena battle sent')
  name=hashlib.sha256(player.encode()).hexdigest()+'.json'
  journal=Journal(data_directory()/'gac-quest-attempts'/name)
 else:journal=Journal()
 session._gac_quest_journal=journal;return journal
