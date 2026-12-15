"""Owner-only read inspection of a GAC admission ledger; never resumes a write.

Call with the owning queue's fresh same-account compact profile, after pending
manual commands have been reconciled. No Session creation, refresh command,
join, purchase, battle start/finish or journal reset occurs here.
"""
from protocol import field,text,decode,first
import grand_arena as ga,grand_arena_quests as quests,gac_quest_journal as ledger

def retained_entry_shape(session):
 """Credential-free typed structure only; never expose raw native packets."""
 import hashlib
 raw=getattr(session,'_last_battle_start_data',None)
 if not isinstance(raw,bytes) or not raw:return dict(available=False)
 def shape(message):return {str(k):dict(count=len(v),types=sorted({'integer' if type(x) is int else 'bytes' if isinstance(x,bytes) else type(x).__name__ for x in v})) for k,v in message.items()}
 try:
  data=decode(raw);encounters=[]
  for value in data.get(4,[]):
   row=decode(value);squad=decode(first(row,1,b''))
   encounters.append(dict(fields=shape(row),squadFields=shape(squad),squadCellCount=len(squad.get(1,[])),unitStateCount=len(row.get(2,[])),encounterId=text(row,3)))
  return dict(available=True,sha256=hashlib.sha256(raw).hexdigest(),byteLength=len(raw),fields=shape(data),encounters=encounters)
 except (ValueError,TypeError,IndexError):return dict(available=True,parseable=False,byteLength=len(raw))

def target_cells(target):
 """Retain only declared native identity/type fields, never raw battle stats."""
 return [dict(definition=text(cell,2),battleStatDefinition=text(decode(first(cell,6,b'')),13),squadUnitType=first(cell,12),hasUnitId=bool(text(cell,1))) for raw in decode(target.get('squad') or b'').get(1,[]) for cell in [decode(raw)]]

def inspect(session,profile,quest_ids=()):
 response=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,10))
 match,matches=ga._find_match(response,session,profile)
 result=dict(readOnly=True,accountId=text(session._initial,1),serverTime=getattr(session,'server_time',profile['serverTime']),
             matches=ga.public_matches(matches),questState={q:quests.saved_progress(session,dict(id=q)) for q in quest_ids},
             replayAllowed=False)
 result['retainedEntryShape']=retained_entry_shape(session)
 if not match:
  result.update(reason='No current joined unexpired attack phase; no battle sent',attempts=[]);return result
 rows=quests.pending(session,profile)
 if quest_ids:rows=[row for row in rows if row['id'] in quest_ids]
 result['questPlans']=[]
 for row in rows:
  plan,reason=quests.select_squad(match,[row])
  result['questPlans'].append(dict(questId=row['id'],description=row['description'],current=row['current'],target=row['target'],eligibleSquad=bool(plan),reason=reason,unitBases=[u['base'] for u in plan['units']] if plan else []))
 result['targetEligibility']=[dict(zoneId=zone['id'],zoneState=zone['state'],attemptCompleted=zone.get('attemptCompleted',False),reportedSquadCount=zone['count'],returnedSquadStatuses=zone.get('returnedSquadStatuses',{}),targets=[dict(targetId=target['id'],ownerId=target.get('playerId'),opponentId=match.get('opponentId'),eligible=quests.attack_target(zone,target,match),reasonCodes=quests.attack_target_reasons(zone,target,match),cells=target_cells(target)) for target in zone.get('remainingSquadRows',[])]) for zone in match['targets']]
 journal=ledger.for_session(session);state=journal.state(journal.key(text(session._initial,1),match))
 native_used=set(match['usedUnitIds']);targets={t['id']:t for z in match['targets'] for t in z.get('remainingSquadRows',[])}
 result['attempts']=[dict(row,nativeConsumedUnits=sorted(set(row['units'])&native_used),targetStillAvailable=row['targetId'] in targets) for row in state['attempts']]
 result['reason']=ledger.blocked(state,100,'inspection') or 'Read inspection complete; normal admission must independently replan within the existing account allowance'
 return result
