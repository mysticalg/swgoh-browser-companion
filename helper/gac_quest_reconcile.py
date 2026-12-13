"""Owner-only read inspection of a GAC admission ledger; never resumes a write.

Call with the owning queue's fresh same-account compact profile, after pending
manual commands have been reconciled. No Session creation, refresh command,
join, purchase, battle start/finish or journal reset occurs here.
"""
from protocol import field,text
import grand_arena as ga,grand_arena_quests as quests,gac_quest_journal as ledger

def inspect(session,profile,quest_ids=()):
 response=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,10))
 match,matches=ga._find_match(response,session,profile)
 result=dict(readOnly=True,accountId=text(session._initial,1),serverTime=getattr(session,'server_time',profile['serverTime']),
             matches=ga.public_matches(matches),questState={q:quests.saved_progress(session,dict(id=q)) for q in quest_ids},
             replayAllowed=False)
 if not match:
  result.update(reason='No current joined unexpired attack phase; no battle sent',attempts=[]);return result
 journal=ledger.for_session(session);state=journal.state(journal.key(text(session._initial,1),match))
 native_used=set(match['usedUnitIds']);targets={t['id']:t for z in match['targets'] for t in z.get('remainingSquadRows',[])}
 result['attempts']=[dict(row,nativeConsumedUnits=sorted(set(row['units'])&native_used),targetStillAvailable=row['targetId'] in targets) for row in state['attempts']]
 result['reason']=ledger.blocked(state,100,'inspection') or 'Read inspection complete; normal admission must independently replan within the existing account allowance'
 return result
