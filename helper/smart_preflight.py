"""Smart's bounded energy quota and daily-only claim phase; no background work."""
import copy,math
import energy_refills,farming,free_rewards,activities,job_control
from protocol import decode,first,text,field,account_snapshot,RpcError
from operation_log import emit

ENERGY_ORDER=(1,3,6,5,7)
ICONS={1:'icon_energy_pve',3:'icon_energy_ship_pve',5:'icon_energy_cantina',6:'icon_energy_mod',7:'icon_energy_pathofconquest'}


def identity(session,profile):
 """Bind a held full native snapshot to the confirmed public account."""
 initial=getattr(session,'_initial',None)
 if not isinstance(initial,dict) or not isinstance(profile,dict):raise ValueError('Complete native account snapshot is unavailable')
 for key in (1,2,5):
  if len(initial.get(key,[]))!=1 or type(initial[key][0]) is not bytes:raise ValueError('Native account identity, Player or Inventory is unavailable')
 native_id=initial[1][0].decode('utf8');player=decode(initial[2][0]);inventory=decode(initial[5][0]);code=str(profile.get('allyCode') or '')
 if not native_id or len(native_id)>256 or any(ord(c)<32 for c in native_id):raise ValueError('Native account identity is unavailable')
 if profile.get('playerId') is not None and profile['playerId']!=native_id:raise ValueError('Native player ID did not match the confirmed profile')
 if len(code)!=9 or not code.isdigit() or len(player.get(19,[]))!=1 or type(first(player,19)) is not int or str(first(player,19))!=code:raise ValueError('Native account identity did not match the confirmed profile')
 if type(profile.get('level')) is not int or len(player.get(3,[]))!=1 or type(first(player,3)) is not int or first(player,3)!=profile['level']:raise ValueError('Native player level did not match the confirmed profile')
 now=profile.get('serverTime')
 if type(now) not in (int,float) or not math.isfinite(now) or now<=0:raise ValueError('Confirmed server time is unavailable')
 wallet=[decode(raw) for raw in inventory.get(9,[])];coins=[row for row in wallet if first(row,1,1)==2];public_coins=[c for c in profile.get('currencies',[]) if isinstance(c,dict) and c.get('type')==2]
 if len(public_coins)!=1 or type(public_coins[0].get('quantity')) is not int or len(coins)!=1 or type(first(coins[0],2)) is not int or first(coins[0],2)<0 or first(coins[0],2)!=public_coins[0]['quantity']:raise ValueError('Native crystal balance did not match the confirmed profile')
 return native_id,code


def server_count(initial,kind,now):
 rows=[decode(raw) for raw in initial.get(33,[]) if text(decode(raw),1)==farming.REFILL_CAPS[kind]]
 if len(rows)>1:raise ValueError('Daily refill count is ambiguous')
 row=rows[0] if rows else {}
 if any(len(row.get(key,[]))>1 for key in (1,3,4,5)):raise ValueError('Daily refill count is malformed')
 count=first(row,3);expiry=first(row,4);flag=first(row,5,1)
 if any(type(v) is not int or v<0 for v in (count,expiry,flag)) or flag not in (0,1):raise ValueError('Daily refill count is malformed')
 active=not flag or free_rewards.seconds(expiry)>now
 return count if active else 0


def available_energy(session,profile,kind):
 rows=[row for row in profile.get('energy',[]) if row.get('type')==kind]
 if len(rows)!=1 or type(rows[0].get('current')) is not int or rows[0]['current']<0:return 'Energy type is not present in the confirmed account snapshot'
 if kind==7:
  # A joined record alone can outlive its event. Require a held active native
  # window too, without GetEvents/join RPCs merely to buy energy.
  import conquest
  selected=conquest.status(session._initial);event_id=text(selected,6);definition=text(selected,8);difficulty=first(selected,7)
  if not event_id or str(difficulty) not in conquest.DATA['definitions'].get(definition,{}).get('difficulties',{}):return 'Conquest entry is not verified from held account data'
  for raw in session._initial.get(6,[]):
   event=decode(raw)
   if text(event,1)!=event_id:continue
   for raw_instance in event.get(10,[]):
    instance=decode(raw_instance)
    if first(instance,2) and first(instance,3) and free_rewards.active(first(instance,2),first(instance,3),profile['serverTime']):return None
  return 'No held active Conquest event window is verified; no lookup or entry request sent'
 definition=next((d for d in free_rewards.CATALOGUE['energy'] if d['energyType']==kind),None)
 if definition is None:return 'Native energy availability requirements are unavailable'
 requirement=definition.get('showRequirement') or {}
 if requirement.get('evalType',1)!=1:return 'Native energy availability requirements are unsupported'
 for item in requirement.get('requirementItem',[]):
  if item.get('id') or item.get('type') not in (20,33):return 'Native energy availability requirements are unsupported'
  met=profile['level']>=item['value'] if item['type']==20 else profile['level']<=item['value']
  if item.get('negate'):met=not met
  if not met:return 'Native player-level requirement for this energy is not met'
 return None


def energy_quota(session,profile,budget,progress=lambda value:None,*,conquest_budget=None):
 """Buy the remaining server-day quota even above capacity, with one read/buy."""
 if type(budget) is not int or not 0<=budget<=100000:raise ValueError('Choose a valid remaining crystal budget')
 if conquest_budget is None:conquest_budget=budget
 if type(conquest_budget) is not int or not 0<=conquest_budget<=100000:raise ValueError('Choose a valid remaining Conquest share budget')
 profile=copy.deepcopy(profile);rows=[];spent=0;purchases=0;error=None;conquest_spent=0
 def result():return profile,dict(results=rows,crystalsSpent=spent,conquestCrystalsSpent=conquest_spent,refills=purchases,error=error,crystalLimit=budget,conquestCrystalLimit=conquest_budget,dailyLimit=energy_refills.DAILY_LIMIT)
 if not energy_refills.enabled():
  rows.append(dict(activity='Daily energy purchase quota',status='skipped',reason='Automatic energy refills are disabled or no refill policy was supplied'))
  return result()
 try:account=identity(session,profile)
 except (TypeError,ValueError,IndexError,AttributeError) as failure:
  reason=str(failure)+'; no preflight energy purchase sent'
  rows.append(dict(activity='Daily energy purchase quota',status='blocked',reason=reason))
  if 'did not match' in reason:error='Preflight account could not be confirmed: '+reason
  return result()
 pending=getattr(session,'_smart_refill_uncertain',{})
 if not isinstance(pending,dict):error='Preflight refill guard could not be confirmed; stopped without retrying';return result()
 prior=next((reason for key,reason in pending.items() if isinstance(key,tuple) and len(key)==2 and key[1]==account[1]),None)
 if prior:error=prior;rows.append(dict(activity='Daily energy purchase quota',status='unverified',reason=error));return result()
 if len(pending)>=8:error='Preflight refill guard is full; no new purchase sent';return result()
 session._smart_refill_uncertain=pending
 for kind in ENERGY_ORDER:
  label=energy_refills.NAMES[kind]+' daily energy quota'
  if kind==7 and conquest_budget<=conquest_spent:
   rows.append(dict(activity=label,energyType=kind,status='skipped',reason='The configured Conquest crystal share is zero or exhausted'));continue
  try:blocked=available_energy(session,profile,kind)
  except (TypeError,ValueError,IndexError,AttributeError):blocked='Native energy availability is malformed'
  if blocked:rows.append(dict(activity=label,energyType=kind,status='skipped',reason=blocked));continue
  for _ in range(energy_refills.DAILY_LIMIT):
   job_control.checkpoint()
   try:count=server_count(session._initial,kind,profile['serverTime']);quote=farming.refill_quote(session._initial,kind,profile['serverTime'])
   except (TypeError,ValueError,IndexError,AttributeError):quote=None;count=None
   if not quote:
    reason=energy_refills.reason(kind,'No verified native refill quote is available' if count is not None else 'Native daily refill count is malformed')
    rows.append(dict(activity=label,energyType=kind,status='skipped',purchases=count,reason=reason));break
   price=quote['price'];wallet=farming.balance(profile,2);remaining=max(0,budget-spent)
   if type(price) is not int or price<=0 or quote.get('purchases')!=count:
    rows.append(dict(activity=label,energyType=kind,status='blocked',reason='Native refill quote does not match the confirmed daily count'));break
   if kind==7 and price>max(0,conquest_budget-conquest_spent):
    rows.append(dict(activity=label,energyType=kind,status='skipped',purchases=count,reason=f'Next Conquest refill costs {price} crystals; remaining configured Conquest share is {max(0,conquest_budget-conquest_spent)}'));break
   if price>remaining or price>wallet:
    reason=f'Next refill costs {price} crystals; remaining total account allowance is {remaining}' if price>remaining else f'Next refill costs {price} crystals; confirmed crystal balance is {wallet}'
    rows.append(dict(activity=label,energyType=kind,status='skipped',purchases=count,reason=reason));break
   before_energy=farming.energy(profile,kind)
   emit(f'{label} · purchase {count+1}/{energy_refills.DAILY_LIMIT} · {price} crystals · {remaining} account allowance remaining')
   # Mark before sending, including cancellation after a possibly accepted RPC.
   pending[account]='Preflight energy refill could not be confirmed; stopped without retrying'
   try:
    session.rpc('StoreRpc','RefreshEnergy',field(1,kind))
   except RpcError as failure:
    pending.pop(account,None);reason=f'Native energy refill rejected (server code {failure.code}); no retry'
    rows.append(dict(activity=label,energyType=kind,status='blocked',responseCode=failure.code,reason=reason))
    if failure.code in (4,5,6,11,12,50,51):error='The game session needs attention after '+reason
    break
   except Exception as failure:
    from rpc_diagnostics import failure_context
    error=pending[account];rows.append(dict(activity=label,energyType=kind,status='unverified',reason=error,errorType=type(failure).__name__,**failure_context(failure)));break
   try:
    fresh=account_snapshot(session)
    if identity(session,fresh)!=account:raise ValueError('Account identity did not match after the refill')
    debit=max(0,wallet-farming.balance(fresh,2));gain=farming.energy(fresh,kind)-before_energy
    spent+=debit;profile=fresh
    if kind==7:conquest_spent+=debit
    after_count=server_count(session._initial,kind,profile['serverTime'])
    if wallet-farming.balance(fresh,2)!=price or gain<=0 or after_count!=count+1:raise ValueError('Refill cost, energy gain or server daily count did not match the quote')
    purchases+=1;pending.pop(account,None)
   except Exception as failure:
    error='Preflight energy refill could not be confirmed: '+(str(failure) if isinstance(failure,ValueError) else type(failure).__name__)+'; stopped without retrying'
    pending[account]=error;rows.append(dict(activity=label,energyType=kind,status='unverified',reason=error));break
   row=dict(activity=label,energyType=kind,status='purchased',purchases=after_count,energyGained=gain,crystalsSpent=debit)
   rows.append(row)
   items=[dict(category='Energy',id=str(kind),name=energy_refills.NAMES[kind]+' energy',quantity=gain,direction='gained',icon=ICONS[kind]),dict(category='Currencies',id='2',name='Crystals',quantity=debit,direction='spent',icon='crystals')]
   emit(f'{energy_refills.NAMES[kind]} energy refill verified · daily quota {after_count}/{energy_refills.DAILY_LIMIT} · +{gain} energy · {debit} crystals','success',items,'Resources')
   progress(dict(current=label,results=list(rows),crystalsSpent=spent,refills=purchases,running=True))
   if after_count>=energy_refills.DAILY_LIMIT:break
  if error:break
 return result()


def daily_state(profile):
 return tuple(sorted((d.get('id',''),d.get('current',0),d.get('target',0),bool(d.get('claimed'))) for d in profile.get('dailies',[])))


def ready_daily(profile):
 return any(not d.get('claimed') and type(d.get('target')) is int and d['target']>0 and type(d.get('current')) is int and d['current']>=d['target'] for d in profile.get('dailies',[]))


class _DailyClaimSession:
 """Per-call view: reuse the native claim verifier, never patch a global plan.

 Only daily ChallengeProgress rows are exposed to reward planning. The real
 Session keeps its full snapshot, feeds, credentials and account-read cache.
 """
 def __init__(self,session,account):object.__setattr__(self,'_source',session);object.__setattr__(self,'_account',account)
 def __getattr__(self,name):
  if name=='_initial':
   source=self._source._initial;selected=[]
   for raw in source.get(21,[]):
    row=decode(raw)
    if free_rewards.CATALOGUE['challenges'].get(text(row,1),{}).get('type')==1:selected.append(raw)
   return {**source,21:selected}
  return getattr(self._source,name)
 def __setattr__(self,name,value):setattr(self._source,name,value)
 def account(self):
  profile=account_snapshot(self._source)
  if identity(self._source,profile)!=self._account:raise ValueError('Account identity changed during daily reward claims')
  return profile
 def rpc(self,service,method,payload=b''):
  request=decode(payload);id=text(request,1)
  if (service,method)!=('ChallengeRpc','ClaimChallenge') or set(request)!={1} or len(request[1])!=1 or free_rewards.CATALOGUE['challenges'].get(id,{}).get('type')!=1:raise ValueError('Only confirmed daily reward claims are allowed in the daily preflight')
  guards=getattr(self._source,'_smart_daily_claim_uncertain',{})
  if not isinstance(guards,dict) or len(guards)>=8 and self._account not in guards:raise ValueError('Daily claim guard is unavailable')
  ids=guards.setdefault(self._account,set())
  if not isinstance(ids,set) or id in ids or len(ids)>=100:raise ValueError('A daily claim has an unknown result; stopped without retrying')
  self._source._smart_daily_claim_uncertain=guards;ids.add(id)
  try:return self._source.rpc(service,method,payload)
  except RpcError:
   ids.discard(id)
   if not ids:guards.pop(self._account,None)
   raise


class _DailyChallengeSession(_DailyClaimSession):
 """Exclude optional challenge-quest tiers from the daily challenge runner."""
 def account(self):
  profile=account_snapshot(self._source);native_id,code=self._account
  if code and str(profile.get('allyCode') or '')!=code:raise ValueError('Account identity changed during daily challenges')
  if native_id and text(self._source._initial,1)!=native_id:raise ValueError('Native player identity changed during daily challenges')
  return profile
 def rpc(self,service,method,payload=b''):
  if (service,method) not in (('BattleRpc','GetEvents'),('BattleRpc','RedeemGrindTicketsMulti')):raise ValueError('Unsupported request in the daily challenge phase')
  try:return self._source.rpc(service,method,payload)
  except RpcError as failure:
   if failure.code not in (4,5,6,11,12,50,51):raise
   # The general challenge runner may try another event after a rejection.
   # A session/rate/version refusal cannot be repaired by another daily event.
   problem=RuntimeError(f'Daily challenge session needs attention (server code {failure.code}); no further daily request sent')
   problem.code=failure.code;problem.rpc_service=service;problem.rpc_method=method
   raise problem from None


def challenge_dailies(session,profile):
 # Preserve the existing callback/API and its bounded attempts; only its
 # optional non-daily ChallengeProgress planning view is restricted.
 account=(text(getattr(session,'_initial',{}),1),str(profile.get('allyCode') or ''))
 return activities.run_challenge_dailies(_DailyChallengeSession(session,account))


def claim_dailies(session,profile):
 if not ready_daily(profile):return profile,dict(results=[],claimed=0,error=None,reason='No confirmed daily reward is ready to claim')
 try:account=identity(session,profile)
 except (TypeError,ValueError,IndexError,AttributeError) as failure:return profile,dict(results=[dict(activity='Daily reward claims',status='blocked',reason=str(failure))],claimed=0,error=None)
 guards=getattr(session,'_smart_daily_claim_uncertain',{})
 if not isinstance(guards,dict) or any(ids for key,ids in guards.items() if isinstance(key,tuple) and len(key)==2 and key[1]==account[1]):return profile,dict(results=[dict(activity='Daily reward claims',status='unverified',reason='A prior daily claim could not be confirmed; stopped without retrying')],claimed=0,error='A prior daily claim could not be confirmed; stopped without retrying')
 view=_DailyClaimSession(session,account)
 profile,result=free_rewards.claim_all_free(view,categories={'Completed objectives'},enrich_result=False)
 guards=getattr(session,'_smart_daily_claim_uncertain',{})
 for row in result.get('results',[]):
  if row.get('status')=='claimed' and row.get('questId'):guards.get(account,set()).discard(row['questId'])
  elif row.get('status')=='not-claimed' and row.get('code') is not None:row['reason']=f"Native daily reward rejected (server code {row['code']}); no retry"
 if account in guards and not guards[account]:guards.pop(account,None)
 result['dailyRemaining']=sum(not d.get('claimed') for d in profile.get('dailies',[]))
 if not result.get('error'):
  from quest_requirements import claim_block
  reported={r.get('questId') for r in result.get('results',[])}
  for daily in profile.get('dailies',[]):
   if not ready_daily({'dailies':[daily]}) or daily.get('id') in reported:continue
   meta=free_rewards.CATALOGUE['challenges'].get(daily.get('id'),{})
   reason=claim_block(session._initial,meta) if meta.get('type')==1 else 'Native daily reward metadata is not verified'
   result['results'].append(dict(activity='Daily reward claims',questId=daily.get('id'),status='blocked',reason=reason or 'Daily reward is not currently claimable from the authoritative native planner'))
 return profile,result
