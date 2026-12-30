"""Read-only inspection of the last public snapshot for a saved account."""
import copy,re,sys
from urllib.parse import urlsplit,parse_qs
from web_origin import trusted

PUBLIC_FIELDS=('name','level','xp','allyCode','guild','highestGalacticPower','currencies','energy','serverTime','dailyResetAt','dailyResetVerified','dailyResetSource','dailyResetQuestIds','dailyResetReason','syncedAt','roster','rosterCount','inbox','freeClaims','dailies','connection','liveBattles','portraitId','snapshotRevision','balanceRevision','balanceSyncedAt','sessionWarning','sessionSaved','requiresExe','smartOrderVersion','smartNativeBurstVersion')
PUBLIC_FIELDS+=('snapshotSource','pendingReconciliation','guildId','guildMemberLevel','energyRefillQuotes')
DERIVED_FIELDS=('modStorage','smartBudgetVersion','smartQuestSummaryVersion','bronzium','unlocks','freeUnavailable','eraArena','coliseum','fleet','fleetProgress','shipBlueprintOffers','wars','guildActivities','farming','shopOffers','conquest','relicFarming','legendGoals','legendUpgrades','objectives','questCombat','questUpgradePreview','inventoryItems')
_state=globals().get('_state');_lock=globals().get('_lock')

def _snapshot_metadata(profile):
 # Older stored full reads omitted both markers, while their reused rendered
 # plan still carried Smart's provisional flags. Equal native revisions prove
 # this public record is a full snapshot; refill-only/projection revisions do
 # not grant that inference. This repairs held display data without an RPC.
 revision=profile.get('snapshotRevision')
 if ('pendingReconciliation' not in profile and 'snapshotSource' not in profile
     and isinstance(revision,str) and revision and not revision.startswith('smart-local:')
     and revision==profile.get('balanceRevision')):
  profile.update(pendingReconciliation=False,snapshotSource='account-snapshot')

def bind(state,lock):
 global _state,_lock
 _state,_lock=state,lock
 if state is not None and lock is not None:
  with lock:
   profile=state.get('profile') or {};session=state.get('session');code=str(profile.get('allyCode') or '').replace('-','')
   if session and re.fullmatch(r'\d{9}',code):
    record=state.get('_accountInspection',{}).get(code)
    if record is None:store(state,session,profile);record=state.get('_accountInspection',{}).get(code)
    if record and record['profile'].get('snapshotRevision')==profile.get('snapshotRevision'):
     record['rendered']={key:copy.deepcopy(profile[key]) for key in (*PUBLIC_FIELDS,*DERIVED_FIELDS) if key in profile}

def store(state,session,profile):
 """Caller holds the state lock; authenticated records are never copied."""
 code=str(profile.get('allyCode') or '').replace('-','')
 if not re.fullmatch(r'\d{9}',code):return
 public={key:copy.deepcopy(profile[key]) for key in PUBLIC_FIELDS if key in profile}
 _snapshot_metadata(public)
 snapshots=state.setdefault('_accountInspection',{});rendered=snapshots.get(code,{}).get('rendered')
 snapshots[code]=dict(profile=public,initial=copy.deepcopy(getattr(session,'_initial',{})),rendered=rendered)

def install_session(session_class):
 """Reuse normally enriched profiles; inspection does not recompute every plan."""
 if session_class.__dict__.get('_account_inspection_installed') or not hasattr(session_class,'enrich_profile'):return
 original=session_class.enrich_profile
 def enrich_profile(self,profile):
  result=original(self,profile)
  if _state is not None and _lock is not None:
   code=str(result.get('allyCode') or '').replace('-','')
   with _lock:
    record=_state.get('_accountInspection',{}).get(code)
    if record is not None and record['profile'].get('snapshotRevision')==result.get('snapshotRevision'):
     record['rendered']={key:copy.deepcopy(result[key]) for key in (*PUBLIC_FIELDS,*DERIVED_FIELDS) if key in result}
  return result
 session_class.enrich_profile=enrich_profile;session_class._account_inspection_installed=True

def read(state,lock,code,enrich=None):
 with lock:
  record=copy.deepcopy(state.get('_accountInspection',{}).get(code))
  if record is None:
   current=state.get('profile') or {};session=state.get('session')
   if str(current.get('allyCode') or '').replace('-','')==code and session:
    record=dict(profile={key:copy.deepcopy(current[key]) for key in PUBLIC_FIELDS if key in current},initial=copy.deepcopy(getattr(session,'_initial',{})),rendered={key:copy.deepcopy(current[key]) for key in (*PUBLIC_FIELDS,*DERIVED_FIELDS) if key in current})
 if record is None:
  if __import__('runtime_config').server_mode():
   with lock:cached=next((row for row in state.get('accountBalances',{}).get('accounts',[]) if str(row.get('allyCode'))==code and row.get('syncedAt')),None)
   if cached:return dict({key:copy.deepcopy(cached[key]) for key in PUBLIC_FIELDS if key in cached},inspectionCached=True,inspectionPartial=True)
  return None
 default=enrich is None;profile=record['profile'];_snapshot_metadata(profile)
 from galactic_power import attach
 attach(record.get('initial',{}),profile)
 # Old live profiles predate instance-ID projection. Resolve identities only
 # from this account's already-held matching native inventory, without a read.
 from roster_identity import attach as attach_roster_identity
 attach_roster_identity(record.get('initial',{}),profile)
 profile['smartNativeBurstVersion']=getattr(sys.modules.get('smart'),'NATIVE_BURST_VERSION',0)
 if default:
  from account_inventory import snapshot
  from activities import bronzium_quote
  from unlocks import unlock_quote
  import objectives
  if record.get('rendered'):profile={**record['rendered'],**profile}
  else:
   from actions import enrich
   enrich(record['initial'],profile)
  # Already-cached profiles can predate current activation and map checks.
  from war import war_quotes
  profile['wars']=war_quotes(record['initial'],profile['serverTime'])
  from fleet import readiness
  profile['fleetProgress']=readiness(record['initial'],profile,nodes=profile.get('farming'))
  from smart_battle_sim import forecasts
  profile['battleSimulations']=forecasts(record['initial'],profile)
  if (profile.get('modStorage') or {}).get('policyVersion')!=3:
   from modmanage import storage_summary
   profile['modStorage']=storage_summary(record['initial'],profile)
  from events import character_event_tiers
  from arena import availability as arena_availability
  profile['arenaAttempts']=arena_availability(record['initial'],profile)
  import questcombat,questera
  profile['objectives']=objectives.overview(record['initial'],profile['serverTime'],include_daily=True)
  profile['characterEvents']=character_event_tiers(record['initial'],profile)
  questera.attach_character_levels(record['initial'],profile)
  # Rebuild on fresh counters and after a catalogue update. A cached plan
  # from before the quest was added has no corresponding combat conditions.
  if any(q.get('characterQuest') for q in profile['objectives']):
   profile['questCombat']=questcombat.conditions(record['initial'],profile)
  profile['inventoryItems']=snapshot(record['initial'],profile)
  profile['bronzium']=bronzium_quote(record['initial'],profile);profile['unlocks']=unlock_quote(record['initial'],profile)
 else:enrich(record['initial'],profile)
 # Old saved-account snapshots omitted offers from their public allowlist.
 # Rebuild only the display quotes from this exact held native cap snapshot;
 # manual purchases confirm the current server price again before spending.
 if record.get('initial') and type(profile.get('serverTime')) in (int,float):
  from farming import refill_quote
  profile['energyRefillQuotes']={kind:refill_quote(record['initial'],kind,profile['serverTime'],apply_policy=False) for kind in (1,3,5,6,7)}
 with lock:
  current=state.get('_accountInspection',{}).get(code)
  if current is not None and current['profile'].get('snapshotRevision')==profile.get('snapshotRevision'):
   current['rendered']={key:copy.deepcopy(profile[key]) for key in (*PUBLIC_FIELDS,*DERIVED_FIELDS) if key in profile}
 profile['inspectionCached']=True
 from galactic_war_daily import retained_roster
 try:profile['galacticWarRoster']=retained_roster(record.get('initial',{}))
 except (ValueError,TypeError,KeyError,ArithmeticError):profile['galacticWarRosterUnavailable']=True
 return profile

def install(handler_class=None,state=None,lock=None,saved_accounts=None):
 """Upgrade the existing HTTP handler at idle without losing linked sessions."""
 if handler_class is None:
  import importlib,account_view_actions,account_selection
  importlib.reload(account_view_actions);account_view_actions.install()
  importlib.reload(account_selection);account_selection.install()
 if handler_class is None:
  server=sys.modules.get('__main__')
  if getattr(server,'PORT',None)!=__import__('runtime_config').port() or not hasattr(server,'Handler'):return
  handler_class=server.Handler;state=server.state;lock=server.lock;saved_accounts=server.saved_accounts
 if handler_class.__dict__.get('_account_inspection_installed'):return
 original=handler_class.do_GET
 def do_GET(self):
  parsed=urlsplit(self.path)
  if parsed.path!='/api/accounts/inspect':return original(self)
  if not self.allowed():return self.reply({'error':'Invalid host'},403)
  if self.headers.get('Origin') and not trusted(self.headers.get('Origin')):return self.reply({'error':'Untrusted origin'},403)
  query=parse_qs(parsed.query);codes=query.get('allyCode',[])
  if set(query)!={'allyCode'} or len(codes)!=1 or not re.fullmatch(r'\d{9}',codes[0]):return self.reply({'error':'Choose a saved account'},400)
  code=codes[0]
  if not any(str(row.get('allyCode'))==code for row in saved_accounts()):return self.reply({'error':'This account is not saved'},404)
  try:profile=read(state,lock,code)
  except Exception:return self.reply({'error':'Cached account details could not be displayed. Refresh this account when the job finishes.'},503)
  if profile is None:return self.reply({'error':'Full account details are not cached yet. They become available after this account is refreshed.'},409)
  return self.reply({'profile':profile})
 handler_class.do_GET=do_GET;handler_class._account_inspection_installed=True
