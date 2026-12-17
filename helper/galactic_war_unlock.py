"""Bounded level prerequisite and verified native empty-list Galactic War start.

Level 40 is native GameConstants.FeatureUnlockLevelCharacterGalacticWar (0xE64,
constructor 0x125CCF2 writes 0x28), also documented by EA. Availability still
requires actual War state. A level or UI flag is never an unlock confirmation.
"""
import math
UNLOCK_LEVEL=40
DEFAULT_WAR='ship.NORMAL_DIFF'
STARTUP_BLOCKER='Player level 40 is met, but no usable Galactic War is confirmed. First startup requires a complete, identity-matched native snapshot with an empty entire War list; no Galactic War request was sent.'


def _identity(session,profile):
 """Validate the held GetInitialData identity, never a public UI absence flag."""
 from protocol import decode,first
 initial=getattr(session,'_initial',None)
 if not isinstance(profile,dict) or not isinstance(initial,dict) or not initial:raise ValueError('Complete native account snapshot is unavailable')
 if any(type(k) is not int or k<1 or type(v) is not list or any(type(x) not in (bytes,int) for x in v) for k,v in initial.items()):raise ValueError('Native account snapshot is malformed')
 for key in (1,2,5):
  if len(initial.get(key,[]))!=1 or type(initial[key][0]) is not bytes:raise ValueError('Native account identity, player or inventory is missing')
 native_id=initial[1][0].decode('utf8')
 if not native_id or len(native_id)>256 or any(ord(c)<32 for c in native_id):raise ValueError('Native player ID is unavailable')
 player=decode(initial[2][0]);inventory=decode(initial[5][0])
 if profile.get('playerId') is not None and profile['playerId']!=native_id:raise ValueError('Native player ID does not match the confirmed profile')
 code=profile.get('allyCode')
 if type(code) not in (str,int) or not str(code).isdigit() or len(str(code))!=9 or str(code).startswith('0'):raise ValueError('Confirmed account identity is unavailable')
 if len(player.get(19,[]))!=1 or type(first(player,19)) is not int or str(first(player,19))!=str(code):raise ValueError('Native snapshot account does not match the confirmed profile')
 if len(player.get(3,[]))!=1 or type(first(player,3)) is not int or first(player,3)!=profile.get('level') or type(profile.get('level')) is not int:raise ValueError('Native snapshot player level does not match the confirmed profile')
 now=profile.get('serverTime')
 if type(now) not in (int,float) or not math.isfinite(now) or now<=0:raise ValueError('Confirmed snapshot server time is unavailable')
 wallet=[decode(raw) for raw in inventory.get(9,[])]
 crystals=[row for row in wallet if first(row,1,1)==2]
 if len(crystals)!=1 or type(first(crystals[0],2)) is not int or first(crystals[0],2)!=_crystals(profile):raise ValueError('Native snapshot crystal balance does not match the confirmed profile')
 return native_id,str(code)


def _crystals(profile):
 rows=[r for r in profile.get('currencies',[]) if isinstance(r,dict) and r.get('type')==2]
 if len(rows)!=1 or type(rows[0].get('quantity')) is not int or rows[0]['quantity']<0:raise ValueError('Confirmed crystal balance is unavailable')
 return rows[0]['quantity']


def _startup_eligibility(session,profile):
 from protocol import decode,first,text
 from war import WARS,CAPS,seconds
 identity=_identity(session,profile);_crystals(profile)
 if not UNLOCK_LEVEL<=profile['level']<=85:raise ValueError('Confirmed player level must meet the native Galactic War prerequisite')
 if session._initial.get(35,[]):raise ValueError('The entire native War list must be empty for first startup')
 if list(WARS)!=[DEFAULT_WAR]:raise ValueError('The native default Galactic War definition is ambiguous')
 definition=WARS[DEFAULT_WAR];cap=CAPS.get(definition.get('cap'),{})
 if type(cap.get('maxActions')) is not int or cap['maxActions']!=1 or cap.get('purchaseCost'):raise ValueError('A free native Galactic War reset cannot be verified')
 relevant=[]
 for raw in session._initial.get(33,[]):
  row=decode(raw)
  if text(row,1)!='WAR:'+DEFAULT_WAR:continue
  relevant.append(row)
  if len(row.get(1,[]))!=1 or any(len(row.get(key,[]))>1 for key in (2,4,5)):raise ValueError('Native Galactic War reset eligibility is malformed')
  used=first(row,2);expiry=first(row,4);expired=first(row,5,1)
  if any(type(v) is not int or v<0 for v in (used,expiry,expired)) or expired not in (0,1):raise ValueError('Native Galactic War reset eligibility is malformed')
  if (not expired or seconds(expiry)>profile['serverTime']) and used>=cap['maxActions']:raise ValueError('The native Galactic War daily reset allowance is exhausted')
 if len(relevant)>1:raise ValueError('Native Galactic War reset eligibility is ambiguous')
 return identity


def _validate_war(raw,level):
 """Require a complete freshly initialized War, not a WarStatus partial delta."""
 from protocol import decode,first,text
 from war import WARS
 if type(raw) is not bytes:raise ValueError('Returned Galactic War is malformed')
 row=decode(raw)
 if len(row.get(1,[]))!=1 or text(row,1)!=DEFAULT_WAR:raise ValueError('Returned Galactic War ID does not match the native default')
 if len(row.get(5,[]))!=1 or type(first(row,5)) is not int or first(row,5)!=level:raise ValueError('Returned Galactic War level is incomplete or mismatched')
 for key in (4,6):
  if key in row and (len(row[key])!=1 or type(row[key][0]) is not int or row[key][0] not in (0,1)):raise ValueError('Returned Galactic War flags are malformed')
 if first(row,4):raise ValueError('Returned Galactic War is invalid')
 if 7 in row and (len(row[7])!=1 or type(row[7][0]) is not int or row[7][0]<0):raise ValueError('Returned Galactic War completion count is malformed')
 bracket=next((b for b in WARS[DEFAULT_WAR]['brackets'] if b['min']<=level and (not b['max'] or level<=b['max'])),None)
 if not bracket or not bracket.get('nodes'):raise ValueError('Native Galactic War level bracket is unavailable')
 expected=bracket['nodes'];seen=set();unlocked=False
 for raw_node in row.get(2,[]):
  if type(raw_node) is not bytes:raise ValueError('Returned Galactic War node is malformed')
  node=decode(raw_node);node_id=text(node,1);status=first(node,3,1)
  if len(node.get(1,[]))!=1 or node_id not in expected or node_id in seen:raise ValueError('Returned Galactic War node identity is unknown or duplicated')
  if type(status) is not int or status not in (1,2,3) or len(node.get(3,[1]))!=1:raise ValueError('Returned Galactic War is not a freshly initialized War')
  seen.add(node_id);unlocked|=expected[node_id]==1 and status==3
 if seen!=set(expected) or not unlocked:raise ValueError('Returned Galactic War nodes are incomplete or no initial battle is unlocked')
 for unit in row.get(3,[]):
  if type(unit) is not bytes:raise ValueError('Returned Galactic War roster is malformed')
  decode(unit)


def _first_start(session,profile):
 """One native ResetWar and at most one confirmation read; never replay it."""
 from protocol import RpcError,field,decode,account_snapshot,finish_snapshot
 import job_control
 attempts=getattr(session,'_gw_first_start_attempts',None)
 # A confirmation read can itself return a malformed or foreign snapshot.
 # Preserve the prior account's unknown send even when that new held state
 # cannot pass identity validation; never turn uncertainty into a fresh send.
 if isinstance(attempts,dict) and isinstance(profile,dict):
  prior=next((v for key,v in attempts.items() if isinstance(key,tuple) and len(key)==2 and key[1]==str(profile.get('allyCode')) and isinstance(v,dict)),None)
  if prior:return profile,dict(prior,replayed=False,requestSent=False,crystalsSpent=0)
 identity=_startup_eligibility(session,profile)
 if attempts is None:attempts={};session._gw_first_start_attempts=attempts
 if not isinstance(attempts,dict) or len(attempts)>=8 and identity not in attempts:raise ValueError('Galactic War first-start session guard is unavailable')
 if identity in attempts:return profile,dict(attempts[identity],replayed=False,requestSent=False,crystalsSpent=0)
 import copy
 profile=copy.deepcopy(profile)
 job_control.checkpoint();before=_crystals(profile)
 record=dict(state='startup-unconfirmed',error='Galactic War first startup could not be confirmed; no automatic retry',requestSent=True,replayed=False,crystalsSpent=0)
 # Set before sending: cancellation, a failed read or a later preparation
 # boundary must never issue a second reset after a possibly accepted send.
 attempts[identity]=record
 try:
  response=session.rpc('BattleRpc','ResetWar',field(1,DEFAULT_WAR))
 except RpcError as failure:
  code=failure.code;reason='SESSIONEXPIRED; relink or renew the native session' if code==4 else 'native server rejection'
  record.update(state='startup-rejected',responseCode=code,error=f'Galactic War first startup was rejected by the server (code {code}: {reason}); no automatic retry')
  return profile,dict(record)
 except Exception as failure:
  from rpc_diagnostics import failure_context
  record.update(error=f'Galactic War first startup has an unknown result ({type(failure).__name__}); no automatic retry',**failure_context(failure))
  return profile,dict(record)
 phase='validate-response'
 try:
  if not isinstance(response,dict) or any(type(k) is not int or k not in (1,2) or type(v) is not list or any(type(raw) is not bytes for raw in v) for k,v in response.items()):raise ValueError('ResetWar response shape is malformed')
  if len(response.get(1,[]))>1 or len(response.get(2,[]))>1:raise ValueError('ResetWar response is ambiguous')
  if response.get(1):decode(response[1][0])
  if response.get(2):_validate_war(response[2][0],profile['level'])
  # Use the established compact read + final enrichment instead of projecting
  # inventory/cap deltas. There is exactly one read and never a retry loop.
  phase='confirmation-read';refreshed=account_snapshot(session);phase='validate-confirmation'
  if _identity(session,refreshed)!=identity:raise ValueError('Account identity changed while confirming Galactic War first startup')
  if not UNLOCK_LEVEL<=refreshed['level']<=85:raise ValueError('Confirmed Galactic War prerequisite level changed during first startup')
  debit=max(0,before-_crystals(refreshed));record['crystalsSpent']=debit
  profile=refreshed
  rows=session._initial.get(35,[])
  if len(rows)!=1:raise ValueError('The confirmation snapshot contains no unique native Galactic War')
  _validate_war(rows[0],refreshed['level'])
  if debit:raise ValueError('Crystals decreased during the free Galactic War first startup; stopped for review')
  phase='enrich-confirmation';profile=finish_snapshot(session,refreshed)
  record.update(state='available',error=None,warId=DEFAULT_WAR)
 except Exception as failure:
  # Keep the last confirmed profile on failure. The held snapshot may already
  # be newer, so cached uncertainty is checked before another start attempt.
  from rpc_diagnostics import failure_context
  detail=str(failure) if isinstance(failure,ValueError) and phase in ('validate-response','validate-confirmation') else type(failure).__name__
  record.update(error='Galactic War first startup could not be confirmed: '+detail+'; no automatic retry',confirmationFailure=dict(phase=phase,**failure_context(failure)))
 return profile,dict(record)


def availability(session,profile):
 """Pure read of already-held native state, never a refresh or game request."""
 from war import war_quotes
 if not isinstance(profile,dict):return dict(state='unknown-level',level=None,requiredLevel=UNLOCK_LEVEL,reason='Confirmed account profile is unavailable; no Galactic War request sent')
 level=profile.get('level')
 attempts=getattr(session,'_gw_first_start_attempts',{})
 if isinstance(attempts,dict):
  prior=next((v for key,v in attempts.items() if isinstance(key,tuple) and len(key)==2 and key[1]==str(profile.get('allyCode')) and isinstance(v,dict) and v.get('error')),None)
  if prior:return dict(state=prior['state'],level=level,requiredLevel=UNLOCK_LEVEL,reason=prior['error'])
 if type(level) is int and level<UNLOCK_LEVEL:
  return dict(state='level-required',level=level,requiredLevel=UNLOCK_LEVEL,reason=f'Galactic War requires player level 40; current level is {level}')
 try:wars=war_quotes(getattr(session,'_initial',{}),profile.get('serverTime',0))
 except (AttributeError,TypeError,ValueError,IndexError):wars=[]
 war=next((row for row in wars if row['known'] and not row['invalid']),None)
 # An existing native War is authoritative even for a legacy compact profile
 # which omits level. A known below-gate level above always fails closed.
 if war:return dict(state='available',level=level,requiredLevel=UNLOCK_LEVEL,war=war,warId=war['id'])
 if type(level) is not int:
  return dict(state='unknown-level',level=None,requiredLevel=UNLOCK_LEVEL,reason='Confirmed player level and usable Galactic War state are unavailable; no unlock or battle request sent')
 return dict(state='missing-native-war',level=level,requiredLevel=UNLOCK_LEVEL,reason=STARTUP_BLOCKER)


def describe(gate,activity='Galactic War unlock'):
 return dict(activity=activity,status='available' if gate['state']=='available' else 'waiting' if gate['state']=='level-required' else 'blocked',level=gate['level'],requiredLevel=UNLOCK_LEVEL,unlockState=gate['state'],**({'warId':gate['warId']} if gate.get('warId') else {'reason':gate['reason']}))


def prepare(session,profile,*,allow_progress=False,crystal_limit=0,max_sims=1000,progress=lambda value:None):
 """Reuse selected XP, then initialize only a verified empty native War list."""
 import job_control
 if type(allow_progress) is not bool or type(crystal_limit) is not int or not 0<=crystal_limit<=100000 or type(max_sims) is not int or not 0<=max_sims<=1000:raise ValueError('Choose valid Galactic War prerequisite limits')
 job_control.checkpoint();gate=availability(session,profile);before=profile.get('level') if isinstance(profile,dict) else None
 result=dict(results=[],sims=0,crystalsSpent=0,crystalLimit=crystal_limit,running=False,error=None,targetLevel=UNLOCK_LEVEL,levelBefore=before)
 if gate['state']=='level-required' and allow_progress and max_sims:
  import campaigns
  from operation_log import emit
  emit(f'Galactic War prerequisite · player level {before}/40 · use selected quest/campaign XP within the remaining account allowance')
  profile,value=campaigns.level_player(session,profile,dict(targetLevel=UNLOCK_LEVEL,maxSims=max_sims,batchSize=1,crystalLimit=crystal_limit),progress,enrich_result=False)
  result.update(value);result['results']=list(value.get('results',[]));job_control.checkpoint();gate=availability(session,profile)
 elif gate['state']=='level-required':
  gate=dict(gate,reason=gate['reason']+('; selected quest/campaign progression is disabled' if not allow_progress else '; the selected campaign SIM allowance is exhausted'))
 if gate['state'] in ('missing-native-war','startup-unconfirmed','startup-rejected') and not result.get('error'):
  try:
   profile,start=_first_start(session,profile);result['firstStart']=start;result['crystalsSpent']+=start.get('crystalsSpent',0)
   if start.get('error'):result['error']=start['error'];gate=dict(state=start['state'],level=profile.get('level'),reason=start['error'])
   else:gate=availability(session,profile)
  except (AttributeError,TypeError,ValueError,IndexError) as failure:gate=dict(gate,reason=str(failure)+'; no Galactic War first-start request sent')
 result.update(unlockState=gate['state'],levelBefore=before,levelAfter=profile.get('level') if isinstance(profile,dict) else None,targetLevel=UNLOCK_LEVEL)
 if not result.get('error'):
  row=describe(gate)
  if gate['state']=='level-required' and allow_progress and max_sims and result.get('reason'):row['reason']+='; '+result['reason']
  result['results'].append(row)
 else:result['results'].append(dict(activity='Galactic War unlock',status='blocked' if gate['state']=='startup-rejected' else 'unverified',reason=result['error'] if result.get('firstStart') else 'Prerequisite XP could not be confirmed; no Galactic War request sent',requiredLevel=UNLOCK_LEVEL,**({'responseCode':result['firstStart']['responseCode']} if result.get('firstStart',{}).get('responseCode') is not None else {})))
 progress(dict(result,current='Galactic War prerequisite checked',running=True))
 return profile,result
