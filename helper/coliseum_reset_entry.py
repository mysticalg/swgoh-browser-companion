"""Retire only a source-owned reset guard that never dispatched BattleStart.

Compatibility recovery for the old reset-before-transport journal incident.
No request, receipt, result, score or authentication data is replayed.
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
import coliseum_journal as journals
import coliseum_roster as roster
from protocol import account_snapshot,text

_PROOFS=globals().get('_PROOFS',{})

def state(session,profile):
 row=roster.status(session._initial,profile['serverTime'])
 if row.get('bossStatusKnown') is not True or row.get('counterKnown') is not True:raise ValueError('Explicit native boss and cap records are required')
 return dict(playerHash=sha256(text(session._initial,1).encode()).hexdigest(),
             **{k:row[k] for k in ('eraId','boss','dayIndex','closesAt','tier','used','maxAttempts','bestScore')})

def remember(session,profile,result):
 context=getattr(session,'_era_overcharge_context',None) or {};owner=context.get('owner')
 runtime=getattr(session,'_galactic_war_combat_checks',None) or {}
 reset=result.get('dailyReset') or {}
 if (owner is None or getattr(session,'_smart_snapshot',None) is not None or owner.session is not session
     or not owner.daily_reset_reached or not owner.valid or owner.stop_reason
     or owner.battle_identifier is not None or hasattr(session,'_last_battle_start_data')
     or not result.get('stoppedForDailyReset') or not reset.get('finalAccountConfirmed')
     or not reset.get('nativePeriodAdvanced') or not reset.get('reachedDuringRun')
     or result.get('stageFailures') or owner.stats.get('remoteSnapshots')!=2 or owner.stats.get('fallbacks')!=0
     or not runtime.get('owner') or runtime.get('items')):return False
 rows=journals.for_session(session)._read();pending={k:r for k,r in rows.items() if r['state'] in journals._PENDING}
 if len(pending)!=1:return False
 token,row=next(iter(pending.items()));native=state(session,profile)
 if (row['state']!='starting' or 'receiptHash' in row or 'responseCode' in row or row['runId']!=runtime['owner']
     or any(row[k]!=native[k] for k in ('playerHash','eraId','boss','dayIndex','closesAt','tier'))):return False
 _PROOFS[native['playerHash']]=dict(token=token,row=deepcopy(row),native=native)
 return True

def capture(server=None):
 server=sys.modules.get('__main__') if server is None else server
 controls=sys.modules.get('live_controls')
 if (server is None or controls is None or Path(getattr(server,'__file__','')).resolve()!=Path(__file__).with_name('server.py').resolve()):return
 with server.lock:entries=list((server.state.get('multiRun') or {}).get('accounts') or [])
 with controls._lock:pool=dict(controls._session_pool)
 for entry in entries:
  held=pool.get(str(entry.get('allyCode')));result=entry.get('result') or {}
  if held is None:continue
  try:remember(held[0],held[1],result)
  except (ValueError,TypeError,AttributeError,KeyError):continue

def fresh(session):
 session._account_read_cache=None;session._account_enriched_cache=None
 return account_snapshot(session)

def run(session,payload,progress):
 if payload:raise ValueError('Reset recovery does not accept supplied evidence')
 profile=fresh(session);report=dict(results=[],error=None,running=False,battles=0,crystalsSpent=0)
 try:
  native=state(session,profile);proof=_PROOFS.get(native['playerHash'])
  if not proof or native!=proof['native']:raise ValueError('No retained source-owned undispatched reset entry matches the current account')
  journal=journals.for_session(session);rows=journal._read();token=proof['token']
  if rows.get(token)!=proof['row'] or any(k!=token and r['state'] in journals._PENDING for k,r in rows.items()):raise ValueError('The retained reset history changed')
  profile=fresh(session)
  if state(session,profile)!=native:raise ValueError('The independent native cap or boss state changed')
  with journals._lock:
   if journal._read()!=rows:raise ValueError('The retained reset entry changed during confirmation')
   journal.update(token,'not-sent',dispatchCancelled=True)
  _PROOFS.pop(native['playerHash'],None)
  report['results'].append(dict(activity='Coliseum reset guard',status='undispatched entry retired',requestSent=False,scoreSubmitted=False))
 except ValueError as failure:report['error']=str(failure)
 return profile,report

capture()
