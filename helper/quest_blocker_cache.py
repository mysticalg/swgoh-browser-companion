"""Bounded report deduplication and conservative quest-attempt quarantine."""
from collections import OrderedDict
import hashlib,json
import job_control,operation_progress

MAX_REPORTS=512


def digest(value):
 return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode('utf8')).hexdigest()


class Reports:
 def __init__(self,context):
  self.context=context;self.rows=OrderedDict()

 def retain(self,blocked_ids):
  for key in list(self.rows):
   if key not in blocked_ids:del self.rows[key]

 def changed(self,quest_id,signature):
  previous=self.rows.pop(quest_id,None);self.rows[quest_id]=signature
  while len(self.rows)>MAX_REPORTS:self.rows.popitem(last=False)
  return previous!=signature


def reports_for(session,profile):
 # Use only this worker's attached contexts, never another account's global run.
 job=job_control.current() or {}
 run=getattr(operation_progress._local,'run',None) or {}
 context=(str(profile.get('allyCode') or ''),job.get('id'),run.get('id'))
 reports=getattr(session,'_quest_blocker_reports',None)
 if not isinstance(reports,Reports) or reports.context!=context:
  reports=Reports(context);session._quest_blocker_reports=reports
 return reports


class Attempts:
 """No-progress routes are run-local; ambiguous writes stay session-quarantined."""
 def __init__(self):
  self.rows={};self.full=False

 def held(self,context,row,dependency,route=None):
  records=[record for key,record in self.rows.items() if key[:2]==(context[0],row['id'])]
  for record in records:
   if record['uncertain']:return record
  for record in records:
   if record['context']==context and record['dependency']==dependency and (route is None or record['route']==route):return record
  if self.full:return dict(status='battle reconciliation required',reason='Quest attempt quarantine is full; reconcile before more battles')
  return None

 def remember(self,context,row,dependency,route,status,reason,uncertain=False):
  key=(context[0],row['id'],context[1:],dependency,route)
  if key not in self.rows and len(self.rows)>=MAX_REPORTS:self.full=True;return
  self.rows[key]=dict(context=context,dependency=dependency,route=route,status=status,reason=reason,uncertain=uncertain)

 def verified(self,context,row):
  for key in list(self.rows):
   if key[:2]==(context[0],row['id']):del self.rows[key]

 def begin(self,context):
  for key,record in list(self.rows.items()):
   if key[0]==context[0] and record['context']!=context and not record['uncertain']:del self.rows[key]


def attempts_for(session,context):
 attempts=getattr(session,'_quest_attempt_quarantine',None)
 if not isinstance(attempts,Attempts):
  attempts=Attempts();session._quest_attempt_quarantine=attempts
 attempts.begin(context)
 return attempts


def route_signature(plan):
 # Hash only; do not retain native squad or mission packet bytes in the cache.
 return digest([plan['id'],plan['identifier'].hex(),plan['squad'].hex()])
