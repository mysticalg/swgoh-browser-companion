"""Durable duplicate prevention for client-reported Galactic War battles."""
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import threading
import uuid

from protocol import native_session,text

_LOCK=globals().get('_LOCK') or threading.RLock()
PENDING={'starting','finishing','acknowledged','uncertain'}
FINAL={'verified','rejected','no-progress'}


class PendingAttempt(ValueError):pass


def _unique(pairs):
 result=dict(pairs)
 if len(result)!=len(pairs):raise ValueError('Duplicate Galactic War history field')
 return result


class Journal:
 def __init__(self,path=None):self.path=Path(path) if path else None;self.memory={}
 def read(self):
  if self.path is None:return copy.deepcopy(self.memory)
  try:data=json.loads(self.path.read_text(encoding='utf-8'),object_pairs_hook=_unique)
  except FileNotFoundError:return {}
  except (OSError,ValueError):raise ValueError('Galactic War attempt history needs reconciliation') from None
  if type(data) is not dict or data.keys()!={'schema','attempts'} or type(data['schema']) is not int or data['schema']!=1 or type(data['attempts']) is not dict:
   raise ValueError('Galactic War attempt history is invalid')
  rows=data['attempts']
  if len(rows)>1000:raise ValueError('Galactic War attempt history is too large')
  for token,row in rows.items():
   if (type(token) is not str or not re.fullmatch('[a-f0-9]{32}',token) or type(row) is not dict
       or row.keys()!={'warId','nodeId','wins','battle','run','fingerprint','requestHash','state'}
       or type(row['state']) is not str or row['state'] not in PENDING|FINAL
       or any(type(row[k]) is not str or not row[k] or len(row[k])>300 for k in ('warId','nodeId','run'))
       or any(type(row[k]) is not int or row[k]<0 for k in ('wins','battle'))
       or any(type(row[k]) is not str or not re.fullmatch('[a-f0-9]{64}',row[k]) for k in ('fingerprint','requestHash'))):
    raise ValueError('Galactic War attempt history is invalid')
  return rows
 def write(self,rows):
  completed=[key for key,row in rows.items() if row['state'] in FINAL]
  for key in completed[:-128]:del rows[key]
  if self.path is None:self.memory=copy.deepcopy(rows);return
  self.path.parent.mkdir(parents=True,exist_ok=True)
  temp=self.path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
  try:
   with temp.open('x',encoding='utf-8') as stream:
    json.dump(dict(schema=1,attempts=rows),stream,separators=(',',':'));stream.flush();os.fsync(stream.fileno())
   os.replace(temp,self.path)
  finally:temp.unlink(missing_ok=True)
 def settle(self,rows,approved,run,native):
  changed=False
  for token,row in rows.items():
   if row['state'] not in PENDING:continue
   if token in approved and row['state']=='acknowledged' and row['run']==run:continue
   proved=bool(native and native['id']==row['warId'] and
      (native['warsCompleted']>row['wins'] or native['warsCompleted']==row['wins'] and native['battlesCompleted']>row['battle']))
   if not proved:raise PendingAttempt('An earlier Galactic War battle could not be confirmed; no repeat sent')
   row['state']='verified';changed=True
  return changed
 def check(self,approved=(),run='',native=None):
  with _LOCK:
   rows=self.read()
   if self.settle(rows,approved,run,native):self.write(rows)
 def begin(self,context,request,approved=(),native=None):
  with _LOCK:
   rows=self.read();self.settle(rows,approved,context['run'],native)
   for row in rows.values():
    if (row['state'] in ('rejected','no-progress') and all(row[k]==context[k] for k in ('warId','nodeId','wins','fingerprint'))):
     raise ValueError('This Galactic War squad did not advance; unchanged attempts are paused')
   token=uuid.uuid4().hex
   rows[token]=dict(context,state='starting',requestHash=hashlib.sha256(request).hexdigest())
   self.write(rows);return token
 def update(self,token,state):
  with _LOCK:
   rows=self.read()
   if token not in rows or rows[token]['state'] not in PENDING or state not in PENDING|FINAL:
    raise ValueError('Galactic War attempt state changed before confirmation')
   rows[token]['state']=state;self.write(rows)


def for_session(session):
 if native_session(session) and getattr(session,'endpoint',None):
  from runtime_config import data_directory
  player=text(session._initial,1)
  if not player:raise ValueError('A confirmed Galactic War account is required')
  return Journal(data_directory()/'galactic-war-attempts'/(hashlib.sha256(player.encode()).hexdigest()+'.json'))
 current=getattr(session,'_galactic_war_journal',None)
 if not isinstance(current,Journal):
  journal=Journal()
  if current is not None:journal.memory=current.memory
  session._galactic_war_journal=journal
 return session._galactic_war_journal
