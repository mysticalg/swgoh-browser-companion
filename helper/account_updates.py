"""Publish confirmed resources without another RPC; reuse adjacent read snapshots.

The existing Session class is patched in place so a linked session survives an
idle feature reload. No authenticated request, payload or credential is stored
in the public progress state.
"""
import copy,functools,sys,time,uuid,importlib
import account_inspection
importlib.reload(account_inspection)
import account_planning
import daily_training_recovery
importlib.reload(daily_training_recovery)

_state=None
_lock=None
_INSTALL_VERSION=14
RESOURCE_FIELDS=('currencies','energy','energyRefillQuotes','serverTime','dailyResetAt','dailyResetVerified','dailyResetSource','dailyResetQuestIds','dailyResetReason','balanceSyncedAt','balanceRevision','portraitId','level','xp','name','guild','guildId','guildMemberLevel','highestGalacticPower','roster','rosterCount')
READ_ONLY_RPC={('AuthRpc','IsSessionActive'),('BattleRpc','GetEvents'),('PlayerRpc','GetPlayerArenaProfile'),('LeaderboardRpc','GetLeaderboard'),('MatchMakingRpc','FindPlayer'),('TerritoryRpc','GetTerritoryMapStatuses'),('ContentRpc','GetMetadata'),('GameRpc','GetGameData'),('PlayerRpc','GetPlayerProfile')}
# Native Conquest previews have no inventory receipt or purchase.
# Dynamic envelope messages still pass through LocalSnapshot.apply_push below.
READ_ONLY_RPC.add(('ConquestRpc','GetConquestDynamicPreview'))
READ_ONLY_RPC.update({('GuildRpc','GetGuild'),('GuildRpc','GetGuildInvites'),('AllyListRpc','GetAllyList')})
READ_ONLY_RPC.add(('GuildRpc','GetGuildRaidStatuses'))
READ_ONLY_RPC.add(('PlayerRpc','GetBatchNucleusPlayerPreview'))

def read_only_rpc(pair,payload=b''):
 if pair in READ_ONLY_RPC:return True
 if pair!=('SagaRpc','EraArenaMatchmaking') or not isinstance(payload,(bytes,bytearray)):return False
 # A normal opponent lookup has reroll=false (including an omitted default).
 # Rerolls change the account's allowance and must keep mutation handling.
 from protocol import decode
 try:request=decode(payload)
 except (ValueError,TypeError,IndexError):return False
 values=request.get(1,[])
 return set(request)<={1} and (not values or len(values)==1 and type(values[0]) is int and values[0]==0)

def rejected_free_tw_join(pair,payload,failure):
 """A native code9 rejection precedes all reply/push application in Session.rpc.

 Only this explicit free TW opt-in may preserve Smart's unchanged projection;
 other rejected mutations and uncertain/transport failures retain stop policy.
 """
 from protocol import decode,text,first,RpcError
 if pair!=('TerritoryRpc','JoinTerritoryEvent') or not isinstance(failure,RpcError) or failure.code!=9:return False
 if (getattr(failure,'rpc_service',None),getattr(failure,'rpc_method',None))!=pair:return False
 if not isinstance(payload,(bytes,bytearray)):return False
 try:request=decode(payload)
 except (ValueError,TypeError,IndexError):return False
 try:return set(request)=={1,5} and len(request[1])==len(request[5])==1 and bool(text(request,1)) and type(first(request,5)) is int and first(request,5)==8
 except (ValueError,TypeError,IndexError,UnicodeError):return False
_last_resource_balances=globals().get('_last_resource_balances',{})
_CURRENCY_NAMES={1:'Credits',2:'Crystals',4:'Ally points',8:'Galactic Conquest keycards',9:'Episode keycards',10:'Squad Arena tokens',11:'Cantina tokens',12:'Fleet Arena tokens',14:'Galactic War tokens',15:'Sim tickets',16:'Shard Shop currency',17:'Guild tokens',18:'Guild bank currency',19:'Ship building materials',20:'Raid currency Mk I',21:'Raid currency Mk II',22:'Raid currency Mk III',23:'Raid currency Mk IV',24:'Raid currency Mk V',25:'Raid currency Mk VI',26:'Raid currency Mk VII',27:'Raid currency Mk VIII',28:'Raid currency Mk IX',29:'Raid currency Mk X',30:'Raid currency Mk XI',31:'Raid currency Mk XII',32:'Territory Battle currency',33:'Season currency',34:'Territory Battle currency II',35:'Galactic Bundle currency',36:'Light Side currency',37:'Dark Side currency',38:'Galactic Challenge currency',39:'Conquest credits',40:'Datacron currency',41:'Mod reroll currency',42:'Territory Battle currency III',43:'Raid currency Mk I',44:'Raid currency Mk II',45:'Raid currency Mk III',46:'Raid currency Mk IV',47:'Galactic Legend event currency',48:'Episode currency',49:'Era currency',50:'Era upgrade currency',51:'Arena currency'}
_ENERGY_NAMES={1:'Regular energy',3:'Fleet energy',4:'Ship challenge energy',5:'Cantina energy',6:'Mod energy',7:'Conquest energy'}
_CURRENCY_ICONS={1:'goldcreditbar',2:'crystals',10:'icon_pvp_credit',11:'icon_force_pts',12:'icon_pvp_credit_ship',14:'icon_galactic_currency',15:'grind_ticket',16:'icon_fragments',17:'icon_guild_raid_points',19:'icon_ship_currency_lg',32:'icon_territory_credit',33:'icon_seasons_currency',34:'icon_territory_geonosis_credit',35:'icon_galactic_bundle_currency',36:'icon_light_currency',37:'icon_dark_currency',38:'icon_currency_galacticchallenge',39:'icon_currency_pathofconquest',40:'icon_currency_datacron',41:'icon_currency_modreroll',42:'icon_territory_iii_credit',47:'icon_currency_galacticlegends',48:'icon_currency_episode',49:'icon_currency_eralevels',50:'icon_currency_eralevels',51:'icon_currency_arena'}
_ENERGY_ICONS={1:'icon_energy_pve',3:'icon_energy_ship_pve',4:'icon_energy_ship_pve',5:'icon_energy_cantina',6:'icon_energy_mod',7:'icon_energy_pathofconquest'}
PROJECTION_FIELDS=RESOURCE_FIELDS+('allyCode','dailies','inbox','freeClaims','snapshotRevision','snapshotSource','pendingReconciliation')

def publish_projection(session,profile):
 """Publish Smart's held state for display without confirming or fetching it.

 Do not advance confirmed reward/history baselines, emit gains, enrich plans,
 or turn this provisional profile into a reusable full account-read cache.
 """
 if _state is None or _lock is None:return False
 code=str(profile.get('allyCode') or '').replace('-','')
 if not code:return False
 values={key:copy.deepcopy(profile[key]) for key in PROJECTION_FIELDS if key in profile}
 values.update(snapshotSource='action-updates',pendingReconciliation=True,
               balanceRevision=profile.get('snapshotRevision'),balanceSyncedAt=time.time())
 from farming import refill_quote
 values['energyRefillQuotes']={kind:refill_quote(getattr(session,'_initial',{}),kind,profile.get('serverTime',time.time()),apply_policy=False) for kind in (1,3,5,6,7)}
 with _lock:
  account_inspection.store(_state,session,{**profile,**values})
  current=_state.get('profile')
  if current and str(current.get('allyCode') or '').replace('-','')==code:
   _state['profile']={**current,**values};_state['session']=session
  batch=_state.get('multiRun')
  if isinstance(batch,dict):
   row=next((item for item in batch.get('accounts',[]) if str(item.get('allyCode') or '').replace('-','')==code),None)
   if row is not None:row.update(copy.deepcopy(values))
  balances=_state.setdefault('accountBalances',{'running':False,'accounts':[]})
  rows=balances.setdefault('accounts',[])
  row=next((item for item in rows if str(item.get('allyCode') or '').replace('-','')==code),None)
  if row is None:row=dict(allyCode=code);rows.append(row)
  row.update(copy.deepcopy(values))
 return True

def bind(state,lock):
 global _state,_lock
 _state,_lock=state,lock
 account_inspection.bind(state,lock)
 # A linked foreground account can still own a pre-reload Session class.
 # Upgrade its methods too, instead of only patching newly created alt sessions.
 session=(state or {}).get('session')
 if session is not None and hasattr(session,'account') and hasattr(session,'rpc'):install(type(session))
 if state is None or lock is None:return
 # Recompute manual offers from held native caps after a feature reload.
 # This updates old disabled tiles without refreshing any game account.
 from farming import refill_quote
 from guild_identity import membership as guild_membership
 with lock:
  for code,record in state.get('_accountInspection',{}).items():
   initial=record.get('initial',{});profile=record.get('profile',{})
   if not initial or str(profile.get('allyCode') or '')!=str(code):continue
   quotes={kind:refill_quote(initial,kind,profile.get('serverTime',time.time()),apply_policy=False) for kind in (1,3,5,6,7)}
   membership=guild_membership(initial)
   candidates=[profile,record.get('rendered'),state.get('profile'),*state.get('accountBalances',{}).get('accounts',[])]
   for candidate in candidates:
    if isinstance(candidate,dict) and str(candidate.get('allyCode') or '')==str(code):
     candidate['energyRefillQuotes']=copy.deepcopy(quotes)
     if 'guild' in profile:candidate['guild']=profile['guild']
     candidate.update(membership)

def publish(session,profile,*,confirmation='snapshot'):
 initial=getattr(session,'_initial',{})
 if confirmation!='response':
  from protocol import decode,first
  native_code=first(decode(first(initial,2,b'')),19,None)
  if native_code is not None and str(native_code)!=str(profile.get('allyCode') or '').replace('-',''):
   raise ValueError('The account snapshot identity does not match its public profile')
  # This describes the fresh native state, independently of whether Smart's
  # earlier projected actions matched it or its activity finished successfully.
  # Store explicit markers so a cached rendered plan cannot restore old flags.
  profile.update(pendingReconciliation=False,snapshotSource='account-snapshot')
  import bonus_energy_watcher
  bonus_energy_watcher.note_snapshot(session,profile)
  import cantina_dashboard
  cantina_dashboard.note_snapshot(session,profile)
 # A validated refill response updates only energy, currencies and refill caps.
 # Its profile already carries the unchanged roster/GP/quest/unlock evidence.
 # Recalculating every character's power and all objectives here delayed the
 # balance publication even after the game had confirmed the purchase.
 if confirmation!='response':
  import quest_toast_feed
  quest_toast_feed.attach(session,profile)
  import cantina_unlock_history
  history=cantina_unlock_history.record_snapshot(profile)
  if history is not None:profile['cantinaUnlockHistory']=history
  if initial.get(5) and profile.get('roster'):
   from galactic_power import attach
   attach(initial,profile)
   cached=getattr(session,'_account_read_cache',None)
   if cached:session._account_read_cache=(cached[0],cached[1],copy.deepcopy(profile))
 if _state is None or _lock is None:return
 code=str(profile.get('allyCode') or '').replace('-','')
 if not code:return
 profile_values={key:copy.deepcopy(profile[key]) for key in RESOURCE_FIELDS if key in profile}
 if confirmation!='response':profile_values.update(pendingReconciliation=False,snapshotSource='account-snapshot')
 for key in ('dailies','inbox','freeClaims'):
  if key in profile:profile_values[key]=copy.deepcopy(profile[key])
 if 'cantinaUnlockHistory' in profile:profile_values['cantinaUnlockHistory']=copy.deepcopy(profile['cantinaUnlockHistory'])
 if 'questToasts' in profile:profile_values['questToasts']=copy.deepcopy(profile['questToasts'])
 from farming import refill_quote
 profile_values['energyRefillQuotes']={kind:refill_quote(initial,kind,profile.get('serverTime',time.time()),apply_policy=False) for kind in (1,3,5,6,7)}
 # Clear an expired/missing boundary instead of leaving a stale countdown in
 # the saved-alt balance row after the next server snapshot.
 profile_values['dailyResetAt']=int(profile.get('dailyResetAt') or 0)
 profile_values['syncedAt']=profile.get('syncedAt') or int(time.time())
 profile_values['balanceSyncedAt']=profile.get('balanceSyncedAt') or profile_values['syncedAt']
 gained=[];spent=[]
 with _lock:
  def clear_projection(target):
   if confirmation!='response' and isinstance(target,dict) and target.get('pendingReconciliation'):
    target.update(pendingReconciliation=False,snapshotSource='account-snapshot')
    if profile.get('snapshotRevision'):target['snapshotRevision']=profile['snapshotRevision']
  account_inspection.store(_state,session,profile)
  currencies={str(item.get('type')):int(item.get('quantity') or 0)+int(item.get('bonus') or 0) for item in profile.get('currencies',[]) if isinstance(item,dict)}
  energy={str(item.get('type')):int(item.get('current') or 0) for item in profile.get('energy',[]) if isinstance(item,dict)}
  current_balances={'currencies':currencies,'energy':energy}
  previous=_last_resource_balances.get(code)
  if previous is None:
   _last_resource_balances[code]=current_balances
  else:
   for kind,balance_values,names,icons in (('currencies',currencies,_CURRENCY_NAMES,_CURRENCY_ICONS),('energy',energy,_ENERGY_NAMES,_ENERGY_ICONS)):
    prior=previous.get(kind,{})
    for item_id in set(prior)|set(balance_values):
     before=int(prior.get(item_id,0));after=int(balance_values.get(item_id,0));delta=after-before
     if not delta:continue
     label=names.get(int(item_id),f"{'Currency' if kind=='currencies' else 'Energy'} {item_id}")
     row=dict(category='Currencies' if kind=='currencies' else 'Energy',id=item_id,name=label,quantity=abs(delta),balance=after,direction='gained' if delta>0 else 'spent',detail=f"Current balance: {after:,}")
     if icons.get(int(item_id)):row['icon']=icons[int(item_id)]
     (gained if delta>0 else spent).append(row)
   _last_resource_balances[code]=current_balances
  current=_state.get('profile')
  if current and str(current.get('allyCode') or '').replace('-','')==code:
   clear_projection(current)
   _state['profile']={**current,**profile_values}
   # A saved-alt worker uses a separate Session and receives the current RPC
   # request token. Keep that verified session for the selected account too;
   # reusing the older foreground session afterward can produce server code 5.
   _state['session']=session
  batch=_state.get('multiRun')
  if isinstance(batch,dict):
   row=next((item for item in batch.get('accounts',[]) if str(item.get('allyCode') or '').replace('-','')==code),None)
   if row is not None:clear_projection(row);row.update(profile_values)
  balances=_state.setdefault('accountBalances',{'running':False,'accounts':[]})
  rows=balances.setdefault('accounts',[])
  row=next((item for item in rows if str(item.get('allyCode') or '').replace('-','')==code),None)
  if row is None:
   row=dict(allyCode=code);rows.append(row)
  clear_projection(row)
  row.update(profile_values)
  # A new account snapshot supersedes an earlier balance-read failure. Keep
  # activity errors on multiRun: a successful refresh does not retry that run.
  if confirmation!='response':row.pop('error',None)
  balances['syncedAt']=max(int(balances.get('syncedAt') or 0),int(profile_values['syncedAt']))
 import telemetry_history
 telemetry_history.record_snapshot(profile)
 # Keep the actual latest Session privately, including non-foreground alts.
 # The owner queue validates its cache before reuse; public snapshots contain
 # no credentials and must never be used to reconstruct a Session.
 controls=sys.modules.get('live_controls')
 if controls is not None and callable(getattr(controls,'remember_session',None)):
  controls.remember_session(session,profile)
 if gained or spent:
  import operation_log
  evidence='confirmed by refill response' if confirmation=='response' else 'confirmed after refresh'
  if gained:operation_log.emit('Account balance increased · '+evidence,'success',gained,'Rewards')
  if spent:operation_log.emit('Account balance decreased · '+evidence,'info',spent,'Resources')

def operation_scope():
 import operation_progress
 run=getattr(operation_progress._local,'run',None)
 return run['id'] if run else None

def ensure_running_binding():
 # Feature reloads retain the server state but recreate this module's globals.
 # Rebind before an account worker publishes its initial/final snapshots.
 if _state is not None:return
 server=sys.modules.get('__main__')
 if getattr(server,'PORT',None)==__import__('runtime_config').port() and hasattr(server,'state') and hasattr(server,'lock'):
  bind(server.state,server.lock)

def pin_smart_batch_display():
 # If the selected worker fails before publishing a final snapshot, the
 # parent's repaint must not fall back to downloading that account again.
 scope=operation_scope()
 if not scope or _state is None or _lock is None:return
 with _lock:
  session=_state.get('session')
  if session is not None:session._smart_final_scope=scope

def enriched_snapshot(session,profile,scope):
 # Building every Legend/quest/resource preview is CPU work, not another
 # server read. Reuse it too when the same job asks for the identical snapshot.
 key=(scope,profile.get('snapshotRevision'),profile.get('balanceRevision'),repr(getattr(session,'_quest_paused',{})),repr(getattr(session,'_free_declined',{})))
 reusable=bool(scope and profile.get('snapshotRevision') and profile.get('balanceRevision'))
 cached=getattr(session,'_account_enriched_cache',None)
 if reusable and cached and cached[0]==key:
  account_planning.record(session,'previewCacheHits');return copy.deepcopy(cached[1])
 started=time.perf_counter()
 import preview_profile
 result=preview_profile.run(session.enrich_profile,profile)
 account_planning.record(session,'previewBuilds');account_planning.record(session,'previewBuildSeconds',time.perf_counter()-started)
 import telemetry_history
 telemetry_history.record_snapshot(result)
 session._account_enriched_cache=(key,copy.deepcopy(result)) if reusable else None
 return result

def install(session_class=None):
 # Balance refresh summaries otherwise replace the published row with a
 # currency-only object. Carry the same confirmed roster/history forward;
 # this is serialization of this read, never another account request.
 import account_balances
 if not getattr(account_balances.summary,'_cantina_roster_summary',False):
  base_summary=account_balances.summary
  @functools.wraps(base_summary)
  def summary(profile):
   result=base_summary(profile)
   for key in ('roster','rosterCount','snapshotRevision','cantinaUnlockHistory','questToasts'):
    if key in profile:result[key]=copy.deepcopy(profile[key])
   return result
  summary._cantina_roster_summary=True
  account_balances.summary=summary
 if session_class is None:
  from protocol import Session
  session_class=Session
 account_inspection.install_session(session_class)
 if session_class.__dict__.get('_account_updates_version')==_INSTALL_VERSION and getattr(session_class.account,'_account_updates_wrapper_version',None)==_INSTALL_VERSION and getattr(session_class.rpc,'_account_updates_wrapper_version',None)==_INSTALL_VERSION:return
 installed=session_class.__dict__.get('_account_updates_installed')
 current_account=session_class.account
 # Idle protocol reload replaces methods in-place but retains class flags.
 # Adopt the new base method; never let an old flag suppress its observer.
 was_wrapper=getattr(current_account,'__globals__',{}).get('__name__')==__name__ or hasattr(current_account,'_account_updates_wrapper_version')
 original_account=session_class.__dict__.get('_account_updates_base_account') if was_wrapper else getattr(current_account,'__wrapped__',current_account)
 if original_account is None:
  original_account=getattr(current_account,'__wrapped__',current_account)
 # Retain outer cancellation/transport guards on an older linked class.
 original_rpc=session_class.rpc
 while getattr(original_rpc,'__globals__',{}).get('__name__')==__name__ and hasattr(original_rpc,'_account_updates_wrapper_version'):
  original_rpc=original_rpc.__wrapped__

 @functools.wraps(original_rpc)
 def rpc(self,*args,**kwargs):
  if getattr(self,'_account_updates_rpc_depth',0):return original_rpc(self,*args,**kwargs)
  # Read-only lookups do not invalidate an adjacent snapshot. Any mutation,
  # including a failed/uncertain write, forces a fresh server verification.
  pair=tuple(args[:2]);payload=args[2] if len(args)>2 else kwargs.get('payload',b'');read_only=read_only_rpc(pair,payload);local=getattr(self,'_smart_snapshot',None)
  if local is not None:
   try:local.before_rpc(*pair)
   except BaseException as failure:
    import smart_reset_periods
    if isinstance(failure,smart_reset_periods.DailyResetReached):
     failure.rpc_service,failure.rpc_method=pair;failure.rpc_request_sent=False
    raise
  daily_training_recovery.dispatched(self,pair,payload)
  if not read_only:
   self._account_read_cache=None;self._account_enriched_cache=None
   if pair!=('PlayerRpc','GetInitialData'):self._smart_final_scope=None
   if local is not None and pair!=('PlayerRpc','GetInitialData'):local.write_attempted=True
  measured=pair==('PlayerRpc','GetInitialData')
  if measured:account_planning.record(self,'fullAccountReads')
  started=time.perf_counter()
  self._account_updates_rpc_depth=1
  try:response=original_rpc(self,*args,**kwargs)
  except BaseException as failure:
   # A failed pure lookup cannot have spent or changed account values. Its
   # exception still reaches task/session failure policy; only an attempted
   # mutation makes the held projection uncertain.
   if (local is not None and not read_only and not rejected_free_tw_join(pair,payload,failure)
       and not daily_training_recovery.retain_rejected(self,pair,payload,failure)):
    code=getattr(failure,'code',None)
    reason=f'{pair[0]}.{pair[1]}: server response code {code}' if type(code) is int else f'{pair[0]}.{pair[1]}: request could not be confirmed ({type(failure).__name__})'
    local.unavailable(reason);self._account_read_cache=None;self._account_enriched_cache=None
   raise
  finally:
   self._account_updates_rpc_depth=0
   if measured:account_planning.record(self,'accountReadSeconds',time.perf_counter()-started)
  if local is not None and not read_only and pair!=('PlayerRpc','GetInitialData'):
   local.apply(*pair,payload,response)
  elif local is not None and read_only:
   local.apply_push()
  import cantina_dashboard
  cantina_dashboard.capture_reply(self,pair,payload,response)
  return response

 @functools.wraps(original_account)
 def account(self,compact=False):
  local=getattr(self,'_smart_snapshot',None)
  if local is not None:
   projected=local.read(compact or account_planning.deferred(self))
   if projected is not None:return projected
  scope=operation_scope();cached=getattr(self,'_account_read_cache',None) if local is None or local.valid else None
  final_in_scope=local is None and scope and getattr(self,'_smart_final_scope',None)==scope
  if final_in_scope and (not cached or cached[0]!=scope or cached[2].get('pendingReconciliation')):
   raise RuntimeError('The final Smart snapshot is unavailable; no additional account request was sent')
  # An unchanged snapshot does not become invalid just because local planning
  # took five seconds. Every write still invalidates it, including uncertain
  # writes. Bound idle reuse to five minutes for time-based server changes;
  # never carry it across jobs or manual Refresh actions.
  complete=bool(cached) and (not cached[2].get('snapshotRevision') or cached[2].get('snapshotRevision')==cached[2].get('balanceRevision'))
  if scope and cached and complete and cached[0]==scope and (final_in_scope or 0<=time.monotonic()-cached[1]<300):
   account_planning.record(self,'accountCacheHits')
   profile=copy.deepcopy(cached[2])
   return profile if compact or account_planning.deferred(self) else enriched_snapshot(self,profile,scope)
  profile=original_account(self,compact=True)
  if not hasattr(self,'_account_revision_epoch'):
   self._account_revision_epoch=uuid.uuid4().hex;self._account_revision=0
  self._account_revision+=1
  revision=f'{self._account_revision_epoch}:{self._account_revision}'
  profile.update(snapshotRevision=revision,balanceRevision=revision,balanceSyncedAt=profile.get('syncedAt',time.time()))
  self._account_read_cache=(scope,time.monotonic(),copy.deepcopy(profile)) if scope else None
  publish(self,profile)
  if local is not None:local.observe(profile)
  self._account_read_cache=(scope,time.monotonic(),copy.deepcopy(profile)) if scope else None
  return profile if compact or account_planning.deferred(self) else enriched_snapshot(self,profile,scope)

 rpc._account_updates_wrapper_version=_INSTALL_VERSION;account._account_updates_wrapper_version=_INSTALL_VERSION
 session_class.rpc=rpc;session_class.account=account
 session_class._account_updates_installed=True
 session_class._account_updates_base_account=original_account
 session_class._account_updates_version=_INSTALL_VERSION

def refresh():
 install()
 server=sys.modules.get('__main__')
 if getattr(server,'PORT',None)==__import__('runtime_config').port() and hasattr(server,'state') and hasattr(server,'lock'):bind(server.state,server.lock)
 account_inspection.install()
