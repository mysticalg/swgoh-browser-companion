"""Bounded, session-free activity projections in the existing private telemetry store."""
import hashlib,json,math,re,sys,time
from urllib.parse import parse_qs,urlparse

SCALARS={'activity','title','name','eventName','status','reason','message','error','running','confirmed','verified','verificationPending','savedAccountConfirmed','scoreEntryVerified',
 'scoreAfter','earnedScore','bestScore','dailyScore','score','rank','bannersEarned','earnedBanners','banners','keycards','deployedGP','deployedPower',
 'battles','battlesStarted','wins','stars','sims','claimed','damageDealt','reconciliationNeeded','spendingUncertain','accountUnavailable','boss','tier','turns','actions','rawEarnedScore'}
CHILDREN={'results','entries','details','battleResults','outcome','nativeOutcome','acceptedState','verification','episodeRewardPickup'}

def project(value):
 budget=[5000]
 def walk(node,depth=0,dynamic=False):
  budget[0]-=1
  if budget[0]<0 or depth>7:return None
  if node is None or type(node) is bool:return node
  if type(node) in (int,float):return node if math.isfinite(node) and abs(node)<=2**53-1 else None
  if isinstance(node,str):return node[:500]
  if isinstance(node,list):return [walk(item,depth+1) for item in node[:50]]
  if not isinstance(node,dict):return None
  return {str(key)[:180]:walk(item,depth+1,key=='details') for key,item in list(node.items())[:100]
   if dynamic or key in SCALARS or key in CHILDREN}
 return walk(value)

def record_result(profile,result,identity,at=None):
 code=str(profile.get('allyCode') or '').replace('-','')
 if not re.fullmatch(r'\d{9}',code) or not isinstance(result,dict):return False
 if not result.get('details') and not (result.get('episodeRewardPickup') or {}).get('claimed'):return False
 import telemetry_history
 safe=project(result)
 safe['running']=False
 ok=not any(result.get(key) for key in ('error','completedWithErrors','reconciliationNeeded','spendingUncertain','accountUnavailable'))
 row=dict(allyCode=code,name=str(profile.get('name') or 'Saved account')[:120],ok=ok,result=safe)
 key='cantina:'+hashlib.sha256((code+':'+str(identity)).encode()).hexdigest()
 return telemetry_history.instance().append(code,key,'cantina-activity',dict(source='saved-companion-activity',path='/api/action/smart.run',activity=row),at or time.time())

def record(session,profile,result):
 from protocol import native_session
 if not native_session(session) or not getattr(session,'endpoint',None) or getattr(session,'connection_source',None) not in ('saved-game-session','linked-client-session'):return False
 import account_updates
 identity=str(account_updates.operation_scope())+':'+str(profile.get('snapshotRevision',''))
 return record_result(profile,result,identity)

def history(after=0,limit=100):
 if type(after) is not int or after<0 or type(limit) is not int or not 1<=limit<=200:raise ValueError('Invalid Cantina history cursor')
 import telemetry_history
 owner=telemetry_history.instance()
 with owner.lock,owner._db() as db:
  rows=db.execute('SELECT sequence,event_id,code,t,payload FROM events WHERE kind=? AND sequence>? ORDER BY sequence LIMIT ?',('cantina-activity',after,limit)).fetchall()
 return dict(schema=1,events=[dict(sequence=seq,eventId=key,allyCode=code,occurredAt=at,**json.loads(raw)) for seq,key,code,at,raw in rows],
  cursor=rows[-1][0] if rows else after,hasMore=len(rows)==limit)

def handle(handler,server):
 # Match the existing read-only API's host/origin checks, including the
 # private-service deployment behind its authenticated same-origin gateway.
 if not handler.allowed():return handler.reply({'error':'Invalid host'},403)
 if handler.headers.get('Origin') and not server.trusted(handler.headers.get('Origin')):return handler.reply({'error':'Untrusted origin'},403)
 if urlparse(handler.path).path=='/api/cantina-dashboard':
  import cantina_dashboard
  return handler.reply(cantina_dashboard.public(server.state,server.lock))
 try:
  query=parse_qs(urlparse(handler.path).query)
  return handler.reply(history(int(query.get('after',['0'])[0]),int(query.get('limit',['100'])[0])))
 except (ValueError,TypeError):return handler.reply({'error':'Invalid Cantina activity filter'},400)

def install():
 """Adopt this additive GET route on an already-running, idle helper."""
 server=sys.modules.get('__main__');handler=getattr(server,'Handler',None)
 if handler is None:return
 previous=getattr(server,'_cantina_activity_original_get',None)
 if previous is None:
  previous=handler.do_GET;server._cantina_activity_original_get=previous
 def get(self):
  if urlparse(self.path).path in ('/api/cantina-activity','/api/cantina-dashboard'):return handle(self,server)
  return previous(self)
 handler.do_GET=get

install()
