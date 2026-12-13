"""Bounded SWGoH account/inbox RPC client. Authentication never reaches browser JS."""
import calendar,gzip,time,uuid,urllib.request,urllib.parse,math
from operation_log import emit as log_operation
ALLOWED_HOSTS={'sw-live.cgswprod.com','swgoh-api.akamaized.net'}
# Activity modules retain this set during idle feature reloads. Preserve its
# identity and registered methods when the RPC client itself is reloaded.
if 'ALLOWED_METHODS' not in globals():ALLOWED_METHODS=set()
ALLOWED_METHODS.update({('AuthRpc','IsSessionActive'),('PlayerRpc','GetInitialData'),('PlayerRpc','UpdateInbox')})
ALLOWED_METHODS.update({('PlayerRpc','ClaimDailyReward'),('PlayerRpc','ClaimEnergyReward'),('ChallengeRpc','ClaimChallenge'),('SagaRpc','ClaimQuestsAndHeadlines'),('SagaRpc','ClaimEpisodeTrackReward'),('StoreRpc','BuyItem')})
ALLOWED_METHODS.update({('StoreRpc','BuyShipmentItem'),('BattleRpc','RedeemGrindTicketsMulti'),('BattleRpc','GetEvents'),('PlayerRpc','GetPlayerArenaProfile'),('LeaderboardRpc','GetLeaderboard')})
ALLOWED_METHODS.update({('BattleRpc','BattleStart'),('BattleRpc','BattleFinish')})
ALLOWED_METHODS.add(('MatchMakingRpc','FindPlayer'))
ALLOWED_METHODS.add(('GuildRpc','ClaimImmediateReward'))
ALLOWED_METHODS.add(('CraftingRpc','Craft'))
# Existing activity modules retain imported exception classes during an idle
# feature reload. Keep this identity stable so native rejections stay catchable.
if 'RpcError' not in globals():
 class RpcError(RuntimeError):
  def __init__(self,code):self.code=code;super().__init__(f'Game server returned response code {code}')
def varint(n):
 b=bytearray()
 while n>127:b.append((n&127)|128);n>>=7
 b.append(n);return bytes(b)
def field(n,v):
 if isinstance(v,int):return varint(n*8)+varint(v)
 if isinstance(v,str):v=v.encode()
 return varint(n*8+2)+varint(len(v))+v
def decode(b):
 out={};pos=0
 def vint():
  nonlocal pos
  n=0;shift=0
  while pos<len(b):
   v=b[pos];pos+=1;n|=(v&127)<<shift
   if v<128:return n
   shift+=7
   if shift>70:raise ValueError('Invalid protobuf varint')
  raise ValueError('Truncated protobuf varint')
 while pos<len(b):
  k=vint();wire=k&7;n=k>>3
  if not n:raise ValueError('Invalid protobuf field')
  if wire==0:v=vint()
  elif wire==2:
   length=vint()
   if length>len(b)-pos:raise ValueError('Truncated protobuf field')
   v=b[pos:pos+length];pos+=length
  elif wire in (1,5):
   length=8 if wire==1 else 4
   if length>len(b)-pos:raise ValueError('Truncated fixed-width field')
   v=b[pos:pos+length];pos+=length
  else:raise ValueError('Unsupported protobuf wire type')
  out.setdefault(n,[]).append(v)
 return out
def first(d,n,default=0):return d.get(n,[default])[0]
def text(d,n):
 value=first(d,n,b'');return value.decode('utf8','replace') if isinstance(value,bytes) else ''
def energy_snapshot(raw,now):
 e=decode(raw);maximum=first(e,3);overflow=first(e,6);full_at=first(e,2);rate=first(e,4)
 missing=math.ceil(max(0,full_at-now)/rate) if rate>0 else 0
 return dict(type=first(e,1,1),current=max(0,maximum+overflow-missing),maximum=maximum,overflow=overflow,fullAt=full_at,regenSeconds=rate)
class Session:
 def __init__(self,session):
  endpoint=urllib.parse.urlparse(session['endpoint'])
  if endpoint.scheme!='https' or endpoint.hostname not in ALLOWED_HOSTS or endpoint.username or endpoint.password or endpoint.port not in (None,443):raise ValueError('Unapproved game endpoint')
  self.endpoint=endpoint.geturl();self._authid=session['authid'];self._token=session['token'];self._request_token=''
  self.connection_source='linked-client-session';self.saved_session=False
 def rpc(self,service,method,payload=b''):
  import job_control
  job_control.checkpoint()
  if (service,method) not in ALLOWED_METHODS:raise ValueError(f'Helper does not allow this method: {service}.{method}')
  log_operation(f'{service}.{method}: requesting')
  now=int(time.time()*1000)
  vals={4:service,5:method,6:payload,7:self._authid,8:self._token,9:5150,11:now,12:'StandaloneWindows64',13:'ROW',14:'0.41.1',15:'0.41.2125546',16:str(uuid.uuid4()),20:now,22:'Europe/London',37:'Heroes'}
  if self._request_token:vals[36]=self._request_token
  req=urllib.request.Request(self.endpoint,data=b''.join(field(k,v) for k,v in vals.items()),headers={'Content-Type':'application/x-protobuf','X-Rpc-Service-Name':service,'X-Rpc-Method-Name':method})
  # Do not follow redirects with the authenticated request.
  class NoRedirect(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,*args,**kwargs):return None
  response=None;transport_phase='connect-or-send'
  try:
   response=urllib.request.build_opener(NoRedirect).open(req,timeout=25)
   transport_phase='response-read';data=response.read(32*1024*1024)
  except Exception as failure:
   failure.rpc_service=service;failure.rpc_method=method;failure.rpc_transport_phase=transport_phase
   from rpc_diagnostics import failure_context
   context=failure_context(failure)
   log_operation(f'{service}.{method}: transport failed','warning')
   log_operation(f"Transport detail: {service}.{method} Â· {transport_phase} Â· {context.get('transportKind','unclassified transport failure')}",'warning')
   raise
  finally:
   if response is not None and callable(getattr(response,'close',None)):
    try:response.close()
    except Exception:pass
  envelope=decode(data);code=first(envelope,5)
  self.server_time=first(envelope,2,int(time.time()))
  if self.server_time>10**12:self.server_time/=1000
  if code!=1:
   log_operation(f'{service}.{method}: server code {code}','warning')
   failure=RpcError(code)
   failure.rpc_service=service;failure.rpc_method=method
   raise failure
  log_operation(f'{service}.{method}: response received')
  for raw_message in envelope.get(9,[]):
   message=decode(raw_message)
   if not hasattr(self,'_dynamic_types'):self._dynamic_types=set()
   self._dynamic_types.add(text(message,2))
   if text(message,2).replace('_','').lower() not in ('13','conquestpreviewinfo','conquestdynamicpreview'):continue
   previews=decode(first(message,3,b''))
   if not hasattr(self,'_conquest_previews'):self._conquest_previews={}
   for raw_node in previews.get(1,[]):
    node=decode(raw_node);node_id=text(node,1)
    if node_id:self._conquest_previews[node_id]=node
   if len(self._conquest_previews)>2000:self._conquest_previews=dict(list(self._conquest_previews.items())[-2000:])
  next_token=text(envelope,13)
  if next_token:self._request_token=next_token
  payload=first(envelope,4,b'')
  if first(envelope,7)==1:payload=gzip.decompress(payload)
  result=decode(payload)
  job_control.checkpoint()
  return result
 def active(self):return bool(first(self.rpc('AuthRpc','IsSessionActive'),1))
 def account(self,compact=False):
  initial=self.rpc('PlayerRpc','GetInitialData');self._initial=initial;player=decode(first(initial,2,b''));inventory=decode(first(initial,5,b''));roster=[]
  for raw in inventory.get(1,[]):
   u=decode(raw);relic=decode(first(u,22,b''));roster.append(dict(definition=text(u,2).split(':')[0],level=first(u,9),stars=min(7,first(u,8)),gear=first(u,19,1),relic=max(0,first(relic,1,1)-2),mods=len(u.get(21,[])),skills=len(u.get(16,[]))))
  currencies=[]
  for raw in inventory.get(9,[]):
   c=decode(raw);currencies.append(dict(type=first(c,1,1),quantity=first(c,2),bonus=first(c,3)))
  now=getattr(self,'server_time',int(time.time()));energies=[energy_snapshot(raw,now) for raw in player.get(4,[])]
  # Daily challenge records carry the server-authoritative end of the
  # current daily window. Preserve the earliest active boundary so the UI
  # can show a countdown without another polling request or a guessed local
  # midnight. Older/partial snapshots simply omit this optional field.
  # Field 21 also contains long-lived episode/event expirations. Only use a
  # nearby boundary as a daily reset; otherwise derive the next server reset
  # at 06:00 UTC so an event expiry can never become a 59-day countdown.
  daily_reset_candidates=[]
  for raw_daily in initial.get(21,[]):
   daily=decode(raw_daily);expiry=first(daily,5,0)
   if int(expiry or 0)>0:
    expiry=int(expiry);expiry=expiry/1000 if expiry>10**12 else expiry
    if now<expiry<=now+2*24*60*60:daily_reset_candidates.append(int(expiry))
  utc=time.gmtime(now);daily_reset_at=calendar.timegm((utc.tm_year,utc.tm_mon,utc.tm_mday,6,0,0,0,0,0))
  if daily_reset_at<=now:daily_reset_at+=24*60*60
  if daily_reset_candidates:daily_reset_at=min(daily_reset_candidates)
  guild=decode(first(initial,40,b''));guild_profile=decode(first(guild,1,b''))
  from inbox import messages
  from free_rewards import public_plan
  from activities import daily_tasks,bronzium_quote
  profile=dict(name=text(player,7),level=first(player,3),xp=first(player,2),allyCode=str(first(player,19)),guild=text(guild_profile,2),highestGalacticPower=first(initial,67),currencies=currencies,energy=energies,serverTime=now,syncedAt=int(time.time()),roster=roster,rosterCount=len(roster),inbox=messages(initial,now),freeClaims=public_plan(initial,now),dailies=daily_tasks(initial,now),connection='native-client-session',liveBattles=False)
  if daily_reset_at:profile['dailyResetAt']=daily_reset_at
  profile['portraitId']=text(decode(first(initial,58,b'')),1)
  if compact:return profile
  return self.enrich_profile(profile)
 def enrich_profile(self,profile):
  initial=self._initial;now=profile['serverTime']
  from activities import bronzium_quote
  profile['bronzium']=bronzium_quote(initial,profile)
  from unlocks import unlock_quote
  profile['unlocks']=unlock_quote(initial,profile)
  free_candidates={a['key'] for a in profile.get('freeClaims',[])}
  declined=[dict(v) for v in getattr(self,'_free_declined',{}).values() if v['until']>now and v['key'] in free_candidates]
  profile['freeUnavailable']=declined
  unavailable={v['key'] for v in declined};profile['freeClaims']=[p for p in profile['freeClaims'] if p['key'] not in unavailable]
  from actions import enrich
  enrich(initial,profile)
  from account_inventory import snapshot as inventory_snapshot
  profile['inventoryItems']=inventory_snapshot(initial,profile)
  profile.update(connection=self.connection_source,sessionSaved=self.saved_session,requiresExe=False)
  return profile


def native_session(session):
 # Feature updates replace the Session class, but linked accounts retain their
 # original class. Recognize that native class across reloads, including subclasses.
 return isinstance(session,Session) or any(cls.__module__==__name__ and cls.__name__=='Session' for cls in type(session).__mro__)

def account_snapshot(session):
 return session.account(compact=True) if native_session(session) else session.account()
def finish_snapshot(session,profile):
 return session.enrich_profile(profile) if native_session(session) else profile
