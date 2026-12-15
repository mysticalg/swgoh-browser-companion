import copy,hashlib,sys,unittest
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
from test_gac_smart_attack import GacFixture,current_tournament,NOW,pack
from test_grand_arena_quests import rows
import grand_arena as ga,grand_arena_quests as quests,gac_entry_resume as resume,gac_quest_journal as ledger,questcombat as qc,account_updates

class ResumeFixture(GacFixture):
 used=()
 def status(self,complete=False):
  response=current_tournament();event=decode(response[4][0]);match=decode(event[2][0]);away=decode(match[3][0]);zone=decode(away[3][0]);target=decode(zone[3][0]);target[6]=[1 if self.options.get('closed') else 2];target[8]=[2]
  if self.options.get('omitLockedCells') and not complete:target.pop(4,None)
  zone[3]=[pack(target)];away[3]=[pack(zone)];match[3]=[pack(away)];event[2]=[pack(match)]
  player=decode(event[8][0]);player[2]=[field(1,u)+field(2,'battle') for u in self.used];event[8]=[pack(player)]
  return {4:[pack(event)]}
 def initial(self):
  value=super().initial();value[56]=self.status()[4];return value
 def rpc(self,service,method,payload=b''):
  if method=='GetTournamentMatchAwayStatus':
   self.calls.append(method);self._last_rpc_updates=[]
   assert text(decode(payload),2)=='event' and first(decode(payload),3)==7
   return {1:decode(decode(self.status(complete=True)[4][0])[2][0])[3]}
  if method=='GetTerritoryMapStatuses':self.calls.append(method);self._last_rpc_updates=[];return self.status()
  return super().rpc(service,method,payload)

class ResumeTests(unittest.TestCase):
 def run_case(self,mode=None):
  session=ResumeFixture();journal=ledger.Journal()
  with ExitStack() as stack:
   stack.enter_context(patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3',zones={'home':0})}}))
   source=ga.overview(current_tournament(),'me',NOW)[0]
   requirements=[dict(r,gacRequirement=quests.requirement(r['description'],set())) for r in rows() if r['id']=='shield']
   plan,_=quests.select_squad(source,requirements);session.used=[u['id'] for u in plan['units']]
   zone=source['targets'][0];target=zone['remainingSquadRows'][0]
   start=ga._attack_payload(source,zone,target,plan['squad']);start_hash=hashlib.sha256(start).hexdigest()
   data=field(1,123)+field(10,0)+field(4,field(1,target['squad']))
   session._last_battle_start_data=data;session._gac_failed_run_key='old-run'
   key=journal.key('me',source);attempt_id=journal.begin(key,session.used,target['id'],'old-run',1)
   failure=dict(accountId='me',runId='old-run',requestSha256=start_hash,zoneId=zone['id'],targetId=target['id'],unitIds=session.used,**{k:source[k] for k in ('eventId','mapId','matchId','round','endsAt','opponentId','phaseCode')})
   payload=dict(attemptId=attempt_id,entrySha256=hashlib.sha256(data).hexdigest(),requestSha256=start_hash)
   if mode=='missing-used':session.used=session.used[:-1]
   if mode=='different-receipt':payload['entrySha256']='0'*64
   if mode=='already-finishing':journal.update(key,attempt_id,'finishing')
   if mode=='wrong-context':failure['accountId']='other'
   if mode=='wrong-opponent':failure['opponentId']='other'
   if mode=='missing-locked-cells':session.options['omitLockedCells']=True
   if mode in ('closed','closed-no-proof'):session.options['closed']=True
   if mode=='deadline-passed':stack.enter_context(patch.object(resume,'phase_is_open',return_value=False))
   stack.enter_context(patch.object(ledger,'for_session',return_value=journal))
   stack.enter_context(patch.object(resume,'recorded_failure',return_value=failure))
   stack.enter_context(patch.object(resume,'prior_defend_count',return_value=None if mode=='closed-no-proof' else 1))
   stack.enter_context(patch.object(qc,'conditions',side_effect=lambda initial,profile:rows({'shield':session.quest})))
   stack.enter_context(patch.object(account_updates,'operation_scope',return_value='resume-fixture'))
   for name in ('publish','publish_projection'):stack.enter_context(patch.object(account_updates,name))
   _,result=resume.run(session,payload,lambda _:None)
  return session,result,journal,key
 def test_finishes_the_retained_entry_once_without_new_start_or_extra_account_read(self):
  session,result,journal,key=self.run_case()
  self.assertIsNone(result['error'],result);self.assertNotIn('BattleStart',session.calls);self.assertEqual(session.calls.count('BattleFinish'),1)
  self.assertEqual(session.calls.count('GetInitialData'),2);self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertEqual(result['results'][0]['status'],'progress verified');self.assertEqual(journal.state(key)['attempts'][0]['state'],'verified')
 def test_missing_or_conflicting_positive_evidence_never_sends_a_finish(self):
  for mode in ('missing-used','different-receipt','already-finishing','wrong-context','wrong-opponent','deadline-passed','closed-no-proof'):
   session,result,journal,key=self.run_case(mode)
   self.assertTrue(result['error']);self.assertNotIn('BattleStart',session.calls);self.assertNotIn('BattleFinish',session.calls)
 def test_native_optional_encounter_id_is_not_replaced_with_an_invented_id(self):
  raw=field(1,123)+field(10,0)+field(4,field(1,field(1,field(1,'enemy')+field(2,'VADER:SEVEN_STAR'))))
  self.assertEqual(quests.entry_data({1:[raw]}),raw)
  bad=field(1,123)+field(10,0)+field(4,field(1,field(1,field(1,'enemy')+field(2,'VADER:SEVEN_STAR')))+field(3,123))
  with self.assertRaises(RuntimeError):quests.entry_data({1:[bad]})
 def test_partial_locked_status_uses_typed_native_away_read_without_reentering(self):
  session,result,journal,key=self.run_case('missing-locked-cells')
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls.count('GetTournamentMatchAwayStatus'),1)
  self.assertNotIn('BattleStart',session.calls);self.assertEqual(session.calls.count('BattleFinish'),1);self.assertEqual(session.calls.count('GetInitialData'),2)
 def test_positive_closed_native_loss_retires_entry_without_replay_and_keeps_units_consumed(self):
  session,result,journal,key=self.run_case('closed')
  self.assertIsNone(result['error'],result);self.assertNotIn('BattleStart',session.calls);self.assertNotIn('BattleFinish',session.calls)
  self.assertEqual(journal.state(key)['attempts'][0]['state'],'native-finalized');self.assertEqual(set(journal.state(key)['used']),set(session.used))
  self.assertIsNone(ledger.blocked(journal.state(key),1,'new-run'))

if __name__=='__main__':unittest.main()
