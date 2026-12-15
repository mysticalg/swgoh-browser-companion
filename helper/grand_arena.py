"""Native Grand Arena status, participation and defense inspection.

The participation path deliberately records only a real server-side attack
attempt and retreats it.  It never submits a fabricated win, feat counter or
banner result.  A fresh tournament-status read is required before the attempt
is reported as confirmed.
"""
from protocol import decode,first,text,field,ALLOWED_METHODS,account_snapshot,finish_snapshot,RpcError
from battles import retreat_payload
from free_rewards import seconds
from operation_log import emit
import gzip,json
import importlib,sys
# Feature reload must refresh this already-imported dependency as well as the
# action facade. Normal actions never reload a module while a job is running.
if 'gac_auto_setup' in sys.modules:
 importlib.reload(sys.modules['gac_auto_setup'])
if 'gac_attack_status' in sys.modules:
 importlib.reload(sys.modules['gac_attack_status'])
if 'gac_entry_resume' in sys.modules:
 importlib.reload(sys.modules['gac_entry_resume'])
from pathlib import Path
with gzip.open(Path(__file__).with_name('grand-arena-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
ALLOWED_METHODS.add(('TerritoryRpc','GetTerritoryMapStatuses'))
ALLOWED_METHODS.add(('TerritoryRpc','SaveTerritoryDefense'))
PHASES={1:'Defense setup',2:'Attack',3:'Complete',4:'Created',5:'Complete',6:'Complete',7:'Complete',8:'Complete',9:'Bye complete',10:'Complete without activity'}

def overview(response,player_id,now):
 rows=[]
 for raw in response.get(4,[]):
  event=decode(raw);current=first(event,3)
  for value in event.get(2,[]):
   match=decode(value)
   if first(match,8)!=current:continue
   state=first(match,11,1);ends=seconds(first(match,6));home=decode(first(match,2,b''));away=decode(first(match,3,b''))
   own,opponent=(home,away) if text(home,1)==player_id else (away,home) if text(away,1)==player_id else ({},{})
   defenses=[];targets=[]
   for participant,destination in ((own,defenses),(opponent,targets)):
    for zone_raw in participant.get(3,[]):
     duel=decode(zone_raw);zone=decode(first(duel,1,b''));squads=[decode(r) for r in duel.get(3,[])]
     remaining=[dict(id=text(s,5),playerId=text(s,1),playerName=text(s,2),power=first(s,3),squad=first(s,4,b''),status=first(s,6,1),lockName=text(s,7),successfulDefends=first(s,8)) for s in squads if first(s,6,1)==1]
     destination.append(dict(id=text(zone,1),state=first(zone,2,1),score=first(zone,3),capacity=first(duel,2),count=first(duel,4),missing=max(0,first(duel,2)-first(duel,4)),remainingSquads=[row['id'] for row in remaining],remainingSquadRows=remaining,defeated=first(duel,5),attemptCompleted=bool(first(duel,6)),returnedSquadStatuses={str(status):sum(first(s,6,1)==status for s in squads) for status in (1,2,3)}))
   active=bool(first(event,5)) and bool(own) and state in (1,2) and seconds(first(match,15))<=now and ends>now and (not first(event,4) or seconds(first(event,4))>now)
   player_status=decode(first(event,8,b''));used={text(decode(raw),1) for raw in player_status.get(2,[]) if text(decode(raw),2)}
   frozen=[]
   for raw in player_status.get(3,[]):
    unit=decode(raw);unit_id=text(unit,14);definition=text(unit,13)
    if unit_id and definition:frozen.append(dict(id=unit_id,definition=definition,level=first(unit,8),gear=first(unit,9),skills={text(decode(r),1):first(decode(r),2) for r in unit.get(11,[]) if text(decode(r),1)}))
   for raw_zone in own.get(3,[]):
    for raw_squad in decode(raw_zone).get(3,[]):
     for cell in decode(first(decode(raw_squad),4,b'')).get(1,[]):
      if text(decode(cell),1):used.add(text(decode(cell),1))
   # Native IsFirstAttackByPlayer RVA 1ea7700: HOME attempt-completed,
   # or an AWAY squad LOCKED/DEFEATED, proves participation already exists.
   participation_known=bool(own and opponent and defenses and targets) and all(len(zones)==len({z['id'] for z in zones}) and all(z['id'] for z in zones) for zones in (defenses,targets)) and all(z['state']==1 or sum(z['returnedSquadStatuses'].values())==z['count'] for z in targets)
   attacked=any(z['attemptCompleted'] for z in defenses) or any(z['returnedSquadStatuses'].get(str(s),0) for z in targets for s in (2,3))
   rows.append(dict(participationKnown=participation_known,hasAttacked=attacked if participation_known else None,usedUnitIds=sorted(used),frozenRoster=frozen,eventId=text(event,1),mapId=text(match,1),matchId=current,round=first(match,5),startsAt=seconds(first(match,15)),opponentId=text(opponent,1),phase=PHASES.get(state,'Unknown'),phaseCode=state,endsAt=ends,joined=bool(first(event,5)),active=active,defenses=defenses,missingDefenses=sum(z['missing'] for z in defenses),targets=targets))
 return rows

def assess_defenses(initial,match):
 """During setup native persistent layouts can exist before match deployment."""
 definition=DATA['maps'].get(match['mapId']);zones=match['defenses']
 if not zones:return dict(known=False,reason='Current defense zones were not returned')
 if match['phaseCode']!=1:return dict(known=True,missing=sum(z['missing'] for z in zones),source='current match')
 if not definition or not definition.get('configId'):return dict(known=False,reason='Native saved-defense configuration for this map is not available')
 layout=next((decode(raw) for raw in initial.get(76,[]) if text(decode(raw),1)==definition['configId']),{})
 saved={first(decode(raw),1):sum(bool(decode(s).get(1)) and first(decode(s),3,1)!=4 for s in decode(raw).get(2,[])) for raw in layout.get(2,[])}
 missing=0;counts=[]
 for zone in zones:
  number=definition['zones'].get(zone['id'])
  if number is None:return dict(known=False,reason='Native saved-defense zone mapping is missing')
  count=max(zone['count'],saved.get(number,0));missing+=max(0,zone['capacity']-count)
  counts.append(dict(zoneId=zone['id'],savedZone=number,capacity=zone['capacity'],savedSquads=saved.get(number,0),matchSquads=zone['count']))
 return dict(known=True,missing=missing,source='saved defense layout and current match',configId=definition['configId'],zones=counts)

def public_matches(matches):
 return [dict(match,**{key:[dict(zone,remainingSquadRows=[{k:v for k,v in squad.items() if k!='squad'} for squad in zone.get('remainingSquadRows',[])]) for zone in match.get(key,[])] for key in ('defenses','targets')}) for match in matches]

def _arena_squad(session):
 """Use a client-saved character squad, falling back to owned roster cells."""
 try:
  response=session.rpc('PlayerRpc','GetPlayerArenaProfile',field(1,text(session._initial,1)))
  for raw in response.get(5,[]):
   tab=decode(raw)
   if first(tab,1,1)==1:
    squad=first(tab,3,b'')
    if squad and decode(squad).get(1):return squad
 except RpcError:
  pass
 inventory=decode(first(session._initial,5,b''));cells=[]
 for slot,raw in enumerate(inventory.get(1,[])[:5]):
  unit=decode(raw);unit_id=text(unit,1);definition=text(unit,2)
  if unit_id and definition:
   cells.append(field(1,field(1,unit_id)+field(2,definition)+field(3,slot)+field(12,2 if slot==0 else 1)))
 return b''.join(cells)+field(4,1) if len(cells)>=3 else b''

def _attack_payload(match,zone,target,squad):
 """Build BattleStart fields from the native tournament status identifiers."""
 # Native module RVA 0x199E8B0: opponentId is TournamentSquadID;
 # eventId is null, eventInstanceId is TournamentEventInstanceID. See audit.
 if not all(isinstance(v,str) and v for v in (match.get('eventId'),zone.get('id'),target.get('id'))):
  raise ValueError('Grand Arena entry requires native event, zone and defense squad identities')
 if type(match.get('matchId')) is not int or match['matchId']<=0:
  raise ValueError('Grand Arena entry requires the current native integer match ID')
 payload=field(4,squad)+field(6,match['eventId'])+field(7,9)+field(8,target['id'])+field(9,zone['id'])+field(11,str(match['matchId']))
 return payload

def _target_count(matches):
 return sum(len(zone.get('remainingSquadRows',[])) for match in matches for zone in match.get('targets',[]) if zone.get('state') in (2,3))

def _record_loss(session,match,zone,target,squad):
 """Start one native GAC battle and submit a retreat (server-side loss)."""
 response=session.rpc('BattleRpc','BattleStart',_attack_payload(match,zone,target,squad))
 data=first(response,1,b'')
 if not data:raise RuntimeError('Grand Arena BattleStart returned no battle data; no outcome was submitted')
 session.rpc('BattleRpc','BattleFinish',retreat_payload(data,9))

def _find_match(response,session,profile,*,_now=None):
 now=max(profile['serverTime'],getattr(session,'server_time',0),_now if _now is not None else 0)
 rows=overview(response,text(session._initial,1),now)
 return next((row for row in rows if row['active'] and row['phaseCode']==2),None),rows

def auto_setup(session,payload,progress):
 if payload.get('inspectOnly') is True and set(payload)=={'inspectOnly'}:
  import gac_auto_setup
  return gac_auto_setup.preview(session)
 if payload:raise ValueError('Grand Arena setup does not accept battle or spending options')
 import gac_auto_setup
 profile,result=gac_auto_setup.run(session,progress)
 return finish_snapshot(session,profile),dict(result,running=False)

def attack_status(session,payload,progress):
 import gac_attack_status
 return gac_attack_status.run(session,payload,progress)

def resume_entry(session,payload,progress):
 import gac_entry_resume
 return gac_entry_resume.run(session,payload,progress)

def automatic(session,payload,progress):
 """Phase-dispatched Smart stage; bound existing quest attacks to one entry."""
 if payload:raise ValueError('Automatic Grand Arena does not accept outcome or spending overrides')
 import grand_arena_quests as quests
 profile=account_snapshot(session)
 import gac_enrollment_admission as enrollment
 if not enrollment.feature_admission(session._initial,profile)['eligible']:return auto_setup(session,{},progress)
 response=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,10))
 import gac_fresh_status as fresh_status
 clock=fresh_status._server_clock(session,profile)
 match,matches=_find_match(response,session,profile,_now=clock())
 if not match:return auto_setup(session,{},progress)
 fresh=fresh_status._capture(session,profile,response,match,clock)
 rows=quests.pending(session,profile)
 if rows:
  profile,result=quests.run(session,profile,maximum=1,progress=progress,_fresh_status=fresh)
  result['automaticPhase']='Attack';result['battleLimit']=1
 else:result=dict(results=[],automaticPhase='Attack',battleLimit=1,battles=0,error=None)
 if not result.get('battles') and not result.get('error') and not result.get('admissionChanged'):
  if match.get('hasAttacked') is False:
   profile,participation=quests.run(session,profile,maximum=1,progress=progress,participation=True,_fresh_status=fresh)
   result['results']+=participation['results'];result.update(battles=participation['battles'],error=participation.get('error'))
   if participation.get('admissionChanged'):result['admissionChanged']=True
   from rewards import RewardTotals
   combined=RewardTotals();combined.restore(result);previous_receipts=combined.receipts;combined.restore(participation);combined.receipts+=previous_receipts;result.update(combined.snapshot())
  else:result['results'].append(dict(activity='Grand Arena participation',status='already recorded' if match.get('hasAttacked') else 'waiting',reason='Native current-round attack record already exists; no extra participation retreat sent' if match.get('hasAttacked') else 'Native participation state is incomplete; no speculative attack sent'))
 result['phaseEvidence']={k:match[k] for k in ('eventId','mapId','matchId','round','startsAt','endsAt','opponentId','phaseCode','joined','active')}
 if not result.get('error') and not result.get('admissionChanged'):
  import objectives,free_rewards
  keys={'objective:'+r['id'] for r in objectives.overview(session._initial,profile['serverTime'],include_daily=True) if r['ready'] and quests.related_reward(r)}
  if keys:
   profile,claims=free_rewards.claim_all_free(session,enrich_result=False,keys=keys)
   result['rewardClaims']=claims
   from rewards import RewardTotals
   combined=RewardTotals();combined.restore(result);previous_receipts=combined.receipts;combined.restore(claims);combined.receipts+=previous_receipts
   result.update(combined.snapshot())
   if claims.get('error'):result['error']=claims['error']
 return finish_snapshot(session,profile),dict(result,running=False)

def run(session,payload,progress):
 if 'autoSetup' in payload:
  if set(payload)!={'autoSetup'} or payload['autoSetup'] is not True:
   raise ValueError('Grand Arena automatic setup requires autoSetup=true and no other options')
  return auto_setup(session,{},progress)
 if 'inspectOnly' in payload:
  if set(payload)-{'inspectOnly','questId'} or payload['inspectOnly'] is not True:raise ValueError('Grand Arena inspection requires inspectOnly=true and an optional questId')
  quest_id=payload.get('questId')
  if quest_id is not None and (not isinstance(quest_id,str) or not 1<=len(quest_id)<=300):raise ValueError('Choose a valid Grand Arena quest ID')
  import grand_arena_quests,gac_quest_reconcile
  profile=grand_arena_quests.fresh_account_snapshot(session)
  result=gac_quest_reconcile.inspect(session,profile,[quest_id] if quest_id else ())
  return profile,dict(result,battles=0,error=None,running=False)
 # Explicit verification uses the existing action/account queue, but never
 # falls through to participation losses when the requested quest is absent.
 if {'questId','maxQuestBattles'}&set(payload):
  if set(payload)!={'questId','maxQuestBattles'}:raise ValueError('Choose questId and maxQuestBattles only for a bounded Grand Arena quest check')
  quest_id=payload['questId'];maximum=payload['maxQuestBattles']
  if not isinstance(quest_id,str) or not 1<=len(quest_id)<=300:raise ValueError('Choose a valid Grand Arena quest ID')
  if type(maximum) is not int or maximum!=1:raise ValueError('A bounded Grand Arena quest check permits exactly one battle')
  import grand_arena_quests
  profile=account_snapshot(session)
  if not grand_arena_quests.pending(session,profile,quest_id):
   result=dict(results=[dict(activity='Grand Arena quest check',questId=quest_id,status='waiting',reason='No supported pending Grand Arena quest matches this quest ID; no battle sent')],battles=0,error=None)
  else:profile,result=grand_arena_quests.run(session,profile,maximum=maximum,quest_id=quest_id,progress=progress)
  return finish_snapshot(session,profile),dict(result,running=False)
 if set(payload)-{'maxLosses'}:raise ValueError('Unknown Grand Arena option')
 maximum=payload.get('maxLosses',1)
 if type(maximum)!=int or not 0<=maximum<=10:raise ValueError('Choose 0–10 native loss attempts')
 profile=account_snapshot(session)
 if 'maxLosses' not in payload:
  import grand_arena_quests
  if grand_arena_quests.pending(session,profile):
   profile,result=grand_arena_quests.run(session,profile,progress=progress)
   return finish_snapshot(session,profile),dict(result,running=False)
 response=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,10))
 matches=overview(response,text(session._initial,1),max(profile['serverTime'],getattr(session,'server_time',0)));results=[]
 for match in matches:
  if not match['active']:
   results.append(dict(activity='Grand Arena',status='skipped',reason=f"{match['phase']}: not joined, no active phase, or phase deadline passed"));continue
  assessment=assess_defenses(session._initial,match);match['defenseAssessment']=assessment
  if not assessment['known']:
   results.append(dict(activity='Grand Arena defenses',status='blocked',reason=assessment['reason']+'; existing defenses preserved'))
  elif assessment['missing']==0:
   results.append(dict(activity='Grand Arena defenses',status='complete',reason='All returned defense slots are filled; existing defenses preserved'))
  else:
   results.append(dict(activity='Grand Arena defenses',status='blocked',reason=f"{assessment['missing']} empty slots after checking {assessment['source']}; native saved-defense repair is not yet implemented. Existing defenses preserved"))
  if match['phaseCode']==2:
   remaining=sum(len(z['remainingSquads']) for z in match['targets'] if z['state'] in (2,3))
   if not remaining:
    results.append(dict(activity='Grand Arena attacks',status='complete',reason='No available enemy squads returned; participation is already recorded or the opponent map is empty'))
   elif maximum==0:
    results.append(dict(activity='Grand Arena attacks',status='skipped',reason=f'{remaining} available enemy squads; loss recording disabled'))
   else:
    squad=_arena_squad(session)
    if not squad:
     results.append(dict(activity='Grand Arena attacks',status='blocked',reason=f'{remaining} available enemy squads; no saved or owned character squad could be serialized'))
    else:
     attempted=0;before_count=remaining;stopped=False
     for zone in match['targets']:
      if stopped or attempted>=maximum or zone['state'] not in (2,3):continue
      for target in zone.get('remainingSquadRows',[]):
       if stopped or attempted>=maximum:break
       try:
        emit(f"Grand Arena attack attempt: {zone['id']} · {target.get('playerName') or target.get('id')}")
        _record_loss(session,match,zone,target,squad);attempted+=1
       except RpcError as failure:
        results.append(dict(activity='Grand Arena attacks',status='blocked',reason=f'Native loss attempt was rejected by the server (code {failure.code}); stopped without retrying',attempts=attempted));stopped=True;break
       except Exception as failure:
        results.append(dict(activity='Grand Arena attacks',status='blocked',reason=str(failure),attempts=attempted));stopped=True;break
     if attempted:
      check=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,10));updated,checked=_find_match(check,session,profile);after_count=_target_count(checked)
      from gac_attack_status import compare,identity
      player=text(session._initial,1)
      before=dict(identity=identity(player,match),match=match,quests={})
      after=dict(identity=identity(player,updated),match=updated,quests={}) if updated else None
      confirmed=bool(compare(before,after)['evidence'])
      results.append(dict(activity='Grand Arena attacks',status='attempted' if confirmed else 'unverified',attempts=attempted,remainingBefore=before_count,remainingAfter=after_count,reason='Native loss/retreat receipt and changed tournament battle record confirmed participation' if confirmed else 'Battle receipts returned but refreshed tournament status could not confirm participation; stopped without retrying'))
  else:results.append(dict(activity='Grand Arena attacks',status='skipped',reason='Attack phase is not open'))
 if not results:results.append(dict(activity='Grand Arena',status='skipped',reason='No current match returned'))
 for row in results:emit(f"{row['activity']}: {row['status']} · {row['reason']}",'warning' if row['status']=='blocked' else 'success' if row['status']=='complete' else 'info')
 return finish_snapshot(session,profile),dict(results=results,matches=public_matches(matches),running=False,error=None)
