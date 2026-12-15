"""Finish one positively reconciled retained entry; never replay BattleStart.

This owner-only recovery is for the optional-PvP-encounter-ID guard incident.
The ledger must still be 'starting', proving this caller never sent a finish.
All attacker identities must be consumed, the exact target natively locked,
and the retained enemy cells must match that target. Any ambiguity blocks.
"""
import hashlib,re,sys,time
from protocol import decode,first,text,field,account_snapshot,ALLOWED_METHODS
from free_rewards import seconds
import smart_snapshot,grand_arena as ga,grand_arena_quests as quests,gac_quest_journal as ledger
from battles import win_payload
from rewards import RewardTotals
import account_updates
ALLOWED_METHODS.add(('TerritoryRpc','GetTournamentMatchAwayStatus'))
account_updates.READ_ONLY_RPC.add(('TerritoryRpc','GetTournamentMatchAwayStatus'))

def participant_target(opponent,target_id):
 for raw_zone in opponent.get(3,[]):
  duel=decode(raw_zone);status=decode(first(duel,1,b''));zone=dict(id=text(status,1),state=first(status,2,1),attemptCompleted=bool(first(duel,6)))
  for raw_target in duel.get(3,[]):
   target=decode(raw_target)
   if text(target,5)==target_id:
    return zone,dict(id=text(target,5),playerId=text(target,1) or text(opponent,1),status=first(target,6,1),lockName=text(target,7),squad=first(target,4,b''),successfulDefends=first(target,8))
 return None,None

def locked_target(response,match,target_id):
 for raw_event in response.get(4,[]):
  event=decode(raw_event)
  if text(event,1)!=match['eventId']:continue
  for raw_match in event.get(2,[]):
   current=decode(raw_match)
   if first(current,8)!=match['matchId']:continue
   participants=[decode(first(current,n,b'')) for n in (2,3)]
   opponent=next((p for p in participants if text(p,1)==match['opponentId']),{})
   return participant_target(opponent,target_id)
 return None,None

def cells(raw):
 rows=[decode(r) for r in decode(raw).get(1,[])]
 values=[(text(r,1),text(r,2) or text(decode(first(r,6,b'')),13)) for r in rows]
 return sorted(values) if values and all(uid and definition for uid,definition in values) else None

def recorded_failure(session,attempt_id):
 """Bind recovery to this Session's retained, non-transport guard failure."""
 server=sys.modules.get('__main__');state=getattr(server,'state',{})
 if state.get('session') is not session:return None
 result=state.get('actionResults',{}).get('smart.run',{})
 if result.get('snapshotStats',{}).get('fallbacks')!=0:return None
 detail=result.get('details',{}).get('Grand Arena setup and attack quests',{})
 return next((r for r in detail.get('results',[]) if r.get('attemptId')==attempt_id and r.get('failureType')=='RuntimeError' and r.get('requestPhase')=='BattleStart' and r.get('battleEntryConfirmed') is False),None)

def prior_defend_count(session,attempt,match,zone,target_id):
 """Only this Session's earlier native official-attack verification is proof."""
 server=sys.modules.get('__main__');state=getattr(server,'state',{})
 if state.get('session') is not session:return None
 result=state.get('actionResults',{}).get('grandArena.attack-status',{})
 if not result.get('officialClient') or result.get('accountId')!=text(session._initial,1) or not 0<result.get('serverTime',0)<=attempt['startedAt']:return None
 for previous in result.get('matches',[]):
  if any(previous.get(k)!=match[k] for k in ('eventId','mapId','matchId','round','endsAt','opponentId')):continue
  for old_zone in previous.get('targets',[]):
   if old_zone.get('id')!=zone['id']:continue
   for old in old_zone.get('remainingSquadRows',[]):
    if old.get('id')==target_id and type(old.get('successfulDefends')) is int:return old['successfulDefends']
 return None

def phase_is_open(match,event_deadline,observed,sampled,session):
 now=max(getattr(session,'server_time',0),observed+max(0,time.monotonic()-sampled))
 return match['joined'] and match['phaseCode']==2 and match['startsAt']<=now<match['endsAt'] and (not event_deadline or now<event_deadline)

@smart_snapshot.tracked(end_only=True)
def run(session,payload,progress):
 if set(payload)!={'attemptId','entrySha256','requestSha256'} or not re.fullmatch('[a-f0-9]{32}',payload.get('attemptId','')) or any(not re.fullmatch('[a-f0-9]{64}',payload.get(k,'')) for k in ('entrySha256','requestSha256')):
  raise ValueError('Choose the exact retained Grand Arena attempt and receipt hashes')
 profile=account_snapshot(session);player=text(session._initial,1)
 response=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,10));match,_=ga._find_match(response,session,profile)
 if not match:raise RuntimeError('No current joined attack phase; retained entry was not resumed')
 observed=max(profile['serverTime'],getattr(session,'server_time',0));sampled=time.monotonic()
 event_deadline=next((seconds(first(decode(r),4)) for r in response.get(4,[]) if text(decode(r),1)==match['eventId']),0)
 journal=ledger.for_session(session);key=journal.key(player,match);state=journal.state(key)
 attempts=[a for a in state['attempts'] if a['id']==payload['attemptId']]
 if len(attempts)!=1 or attempts[0]['state']!='starting':raise RuntimeError('This attempt is not a retained unfinished entry; no finish replayed')
 attempt=attempts[0];unit_ids=attempt['units']
 failure=recorded_failure(session,attempt['id'])
 if not failure or failure.get('accountId')!=player or failure.get('runId')!=attempt['runId'] or failure.get('requestSha256')!=payload['requestSha256'] or getattr(session,'_gac_failed_run_key',None)!=attempt['runId']:
  raise RuntimeError('The original same-session entry guard failure is unavailable; no finish sent')
 if not unit_ids or len(unit_ids)!=len(set(unit_ids)) or not set(unit_ids)<=set(match['usedUnitIds']):raise RuntimeError('Exact native consumed-attacker evidence is incomplete; no finish sent')
 defended={text(decode(cell),1) for z in match['defenses'] for target in z['remainingSquadRows'] for cell in decode(target.get('squad') or b'').get(1,[])}
 if set(unit_ids)&defended:raise RuntimeError('Retained attackers conflict with friendly defenses; no finish sent')
 zone,target=locked_target(response,match,attempt['targetId'])
 if not target or target['status']==2 and not cells(target.get('squad') or b''):
  # Native request: territory_map_id field2, integer match_id field3.
  away=session.rpc('TerritoryRpc','GetTournamentMatchAwayStatus',field(2,match['eventId'])+field(3,match['matchId']))
  participant=decode(first(away,1,b''))
  if text(participant,1)!=match['opponentId']:raise RuntimeError('Native away-status participant differs; no finish sent')
  zone,target=participant_target(participant,attempt['targetId'])
 if not target:raise RuntimeError('Fresh native status omitted the exact retained target; no finish sent')
 if target['status'] not in (1,2):raise RuntimeError(f"Retained target is native status {target['status']}; no finish sent")
 if target['playerId']!=match['opponentId'] or zone['state'] not in (2,3):raise RuntimeError('The locked target owner/zone changed; no finish sent')
 target_cells=cells(target['squad'])
 if not target_cells or any(quests.ROSTER_UNITS.get(definition.split(':')[0],{}).get('type')!=1 for _,definition in target_cells):raise RuntimeError('The locked target has no complete native character identities; no finish sent')
 if any(failure.get(k)!=match[k] for k in ('eventId','mapId','matchId','round','endsAt','opponentId','phaseCode')) or failure.get('zoneId')!=zone['id'] or failure.get('targetId')!=target['id'] or failure.get('unitIds')!=unit_ids:
  raise RuntimeError('Captured entry admission differs from the current native context; no finish sent')
 data=getattr(session,'_last_battle_start_data',None)
 if not isinstance(data,bytes) or hashlib.sha256(data).hexdigest()!=payload['entrySha256']:raise RuntimeError('Retained entry receipt changed; no finish sent')
 data=quests.entry_data({1:[data]},match);encounters=decode(data).get(4,[])
 expected_cells=cells(target['squad'])
 if len(encounters)!=1 or not expected_cells or cells(first(decode(encounters[0]),1,b''))!=expected_cells:raise RuntimeError('Retained enemy identities do not match the locked target; no finish sent')
 if text(decode(encounters[0]),3):raise RuntimeError('This is not the optional-PvP-encounter-ID guard case; no finish sent')
 shadow=dict(match,usedUnitIds=[u for u in match['usedUnitIds'] if u not in unit_ids])
 excluded=[u['id'] for u in match['frozenRoster'] if u['id'] not in unit_ids]
 rows=[r for r in quests.pending(session,profile) if not r['gacRequirement'].get('unitDefinition') or r['gacRequirement'].get('owned')]
 plan,reason=quests.select_squad(shadow,rows,excluded)
 if not plan or [u['id'] for u in plan['units']]!=unit_ids:raise RuntimeError('The original frozen squad/quest plan is unavailable; no finish sent')
 request=ga._attack_payload(match,zone,target,plan['squad'])
 if hashlib.sha256(request).hexdigest()!=payload['requestSha256']:raise RuntimeError('The exact admitted start context changed; no finish sent')
 before={r['id']:quests.saved_progress(session,r) for r in plan['targets']}
 evidence=dict(battleDataSha256=payload['entrySha256'],nativeLockedTarget=target['status']==2,nativeConsumedAttackerCount=len(unit_ids),optionalEncounterIdOmitted=not text(decode(encounters[0]),3))
 if not phase_is_open(match,event_deadline,observed,sampled,session):raise RuntimeError('The known native attack deadline passed before recovery dispatch; no finish sent')
 if target['status']==1:
  prior=prior_defend_count(session,attempt,match,zone,target['id'])
  if prior is None or target['successfulDefends']<=prior:raise RuntimeError('Unlocked target has no positive native outcome delta against a retained pre-entry observation; no finish sent')
  proof=dict(successfulDefendsBefore=prior,successfulDefendsAfter=target['successfulDefends'],targetId=target['id'],zoneId=zone['id'])
  journal.update(key,attempt['id'],'native-finalized',entryEvidence=evidence,nativeOutcome='loss',nativeOutcomeProof=proof,finishSent=False)
  return profile,dict(results=[dict(activity='Retained Grand Arena entry',status='native loss verified',reason='Exact consumed attackers and increased native successful-defenses counter confirm a closed entry; no late finish sent',nativeOutcomeProof=proof)],battlesStarted=0,battlesFinished=0,nativeClosedBattles=1,error=None,running=False)
 journal.update(key,attempt['id'],'started',entryEvidence=evidence,reconciledFromRetainedEntry=True)
 finish=decode(win_payload(data,battle_type=9,stars=1));finish.pop(11,None)
 request=b''.join(field(n,v) for n,values in finish.items() for v in values)+field(10,quests.criteria(plan['targets'],plan['squad'],plan['maxSize']))
 local=getattr(session,'_smart_snapshot',None)
 if local is not None:local.gac_battle_context=(match['eventId'],match['matchId']);local.battle_type=9
 journal.update(key,attempt['id'],'finishing')
 if not phase_is_open(match,event_deadline,observed,sampled,session):raise RuntimeError('The known native attack deadline passed before finish dispatch; uncertainty retained')
 receipt=session.rpc('BattleRpc','BattleFinish',request);journal.update(key,attempt['id'],'finished')
 totals=RewardTotals();totals.receive(receipt)
 result_rows=[dict(activity=r['description'],questId=r['id'],status='pending final account verification',before=r['current'],current=r['current'],savedBefore=before[r['id']],savedAfter=None,pendingFinalSnapshot=True,attemptId=attempt['id'],matchId=match['matchId'],targetId=target['id'],method='client-reported Grand Arena result; resumed exact retained entry',entryEvidence=evidence) for r in plan['targets']]
 context=dict(accountId=player,mapId=match['mapId'],opponentId=match['opponentId'])
 pending=getattr(session,'_gac_pending_final_quests',[]);pending.append((journal,key,attempt['id'],before,result_rows,context));session._gac_pending_final_quests=pending
 return profile,dict(results=result_rows,battlesStarted=0,battlesFinished=1,resumedEntry=True,running=False,error=None,**totals.snapshot())
