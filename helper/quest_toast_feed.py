"""Compact confirmed objective snapshots for UI toasts, using the existing read.

No requests, claims or inferred reward grants. Missing objective state is not
an empty snapshot. Native expiry remains an opaque lifecycle boundary.
"""
import copy,hashlib,math,re,time
from protocol import decode,first,text

def attach(session,profile):
 try:return _attach(session,profile)
 except Exception:
  # Presentation evidence must never interrupt an account job or its receipts.
  return None

def _attach(session,profile):
 initial=getattr(session,'_initial',{})
 code=str(profile.get('allyCode') or '').replace('-','')
 revision=profile.get('snapshotRevision');at=profile.get('syncedAt');server=profile.get('serverTime')
 if not isinstance(initial.get(21),list) or profile.get('questStatePartial') or not re.fullmatch(r'\d{9}',code) or not isinstance(revision,str) or not revision:return None
 if type(at) not in (int,float) or not math.isfinite(at) or at<=0 or type(server) not in (int,float) or not math.isfinite(server):return None
 digest=hashlib.blake2b(digest_size=16)
 for number in (21,5,83):
  digest.update(str(number).encode())
  for value in initial.get(number,[]):
   if not isinstance(value,bytes):return None
   digest.update(len(value).to_bytes(8,'little'));digest.update(value)
 digest.update(str(int(server//60)).encode())
 key=digest.hexdigest();cached=getattr(session,'_quest_toast_rows',None)
 if not cached or cached[0]!=key:
  import objectives
  expires={}
  for raw in initial[21]:
   state=decode(raw);expires[text(state,1)]=first(state,5)
  def clean(row,parent=None):
   result={k:copy.deepcopy(row[k]) for k in ('id','name','description','category','current','target','claimed','ready','claimBlocked','passGated','progressComplete') if k in row}
   result['expiresAt']=expires.get(row.get('id'),0)
   if parent:result['parentId']=parent
   result['tasks']=[clean(task,row['id']) for task in row.get('tasks',[])]
   return result
  rows=[clean(row) for row in objectives.overview(initial,server,include_daily=True)]
  session._quest_toast_rows=(key,rows)
 else:rows=cached[1]
 feed=dict(source='confirmed-objectives',allyCode=code,revision=revision,timestamp=at,observedAt=time.time_ns()/1e9,complete=True,quests=copy.deepcopy(rows))
 profile['questToasts']=feed
 return feed
