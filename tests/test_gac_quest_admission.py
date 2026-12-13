import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import grand_arena as ga,grand_arena_quests as gac,gac_quest_journal as ledger,job_control,questcombat as qc
from protocol import field,decode,first,text,RpcError
from test_grand_arena_quests import Session,tournament,rows

class AdmissionTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.path=Path(self.tmp.name)/'ledger.json'
  self.config=patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3',zones={'home':0})}});self.config.start();self.addCleanup(self.config.stop)
 def run_case(self,s,**kw):
  s._gac_quest_journal=ledger.Journal(self.path)
  with patch.object(qc,'conditions',side_effect=lambda initial,profile:rows(s.counts)):
   return gac.run(s,s.account(),**kw)[1]
 def test_source_exact_entry_identity_and_types_do_not_use_defender_player_id(self):
  match=ga.overview(tournament(),'me',1000)[0];zone=match['targets'][0];target=zone['remainingSquadRows'][0]
  plan,_=gac.select_squad(match,[dict(r,gacRequirement=gac.requirement(r['description'],{'HANSOLO','PADMEAMIDALA'})) for r in rows()])
  raw=ga._attack_payload(match,zone,target,plan['squad']);request=decode(raw)
  self.assertEqual(set(request),{4,6,7,8,9,11})
  self.assertEqual(text(request,6),'event');self.assertEqual(text(request,8),'enemy-squad');self.assertNotEqual(text(request,8),target['playerId'])
  self.assertEqual(text(request,11),'7');self.assertIsInstance(first(request,11),bytes);self.assertIsInstance(first(request,7),int)
  for bad in (None,'7',0):
   with self.assertRaises(ValueError):ga._attack_payload(dict(match,matchId=bad),zone,target,plan['squad'])
 def test_code3_persists_no_finish_and_prevents_reload_retry_without_auth_changes(self):
  first_session=Session(reject=3);result=self.run_case(first_session)
  self.assertEqual(result['battles'],0);detail=result['results'][-1]
  self.assertEqual(detail['request'],'BattleRpc.BattleStart');self.assertEqual(detail['responseCode'],3)
  self.assertEqual(detail['requestFieldTypes']['11'],'length-delimited');self.assertEqual(detail['squadType'],55)
  self.assertEqual(detail['accountId'],'me');self.assertEqual(len(detail['requestSha256']),64)
  second=Session();second_result=self.run_case(second)
  self.assertFalse(any(m in ('BattleStart','BattleFinish') for _,m,_ in second.calls))
  self.assertIn('rejected',second_result['results'][-1]['reason'])
  self.assertEqual(json.loads(self.path.read_text())['schema'],1)
 def test_malformed_or_empty_entry_is_ambiguous_and_never_finishes_or_replays(self):
  for response in ({},{1:[b'']},{1:[field(1,'invented-id')+field(10,1)]},{1:[field(1,42)+field(10,1)]}):
   with self.subTest(response=response):
    self.path.unlink(missing_ok=True);s=Session();original=s.rpc
    s.rpc=lambda service,method,request=b'':response if method=='BattleStart' else original(service,method,request)
    result=self.run_case(s);self.assertEqual(result['battles'],0);self.assertIsNotNone(result['error'])
    self.assertFalse(any(m=='BattleFinish' for _,m,_ in s.calls))
    again=Session();self.run_case(again);self.assertFalse(any(m=='BattleStart' for _,m,_ in again.calls))
 def test_ambiguous_start_finish_and_cancel_survive_reload(self):
  for phase,failure in [('BattleStart',TimeoutError('sensitive-token')),('BattleFinish',RpcError(3)),('BattleFinish',job_control.JobCancelled())]:
   with self.subTest(phase=phase):
    self.path.unlink(missing_ok=True);s=Session();original=s.rpc
    def rpc(service,method,request=b''):
     if method==phase:raise failure
     return original(service,method,request)
    s.rpc=rpc
    if isinstance(failure,job_control.JobCancelled):
     with self.assertRaises(job_control.JobCancelled):self.run_case(s)
    else:
     result=self.run_case(s);self.assertIsNotNone(result['error']);self.assertNotIn('sensitive-token',json.dumps(result))
    again=Session();self.run_case(again);self.assertFalse(any(m in ('BattleStart','BattleFinish') for _,m,_ in again.calls))
 def test_success_and_stale_roster_cannot_reuse_units_after_reload(self):
  result=self.run_case(Session());self.assertEqual(result['battles'],1)
  again=Session();self.run_case(again);self.assertFalse(any(m=='BattleStart' for _,m,_ in again.calls))
  state=next(iter(json.loads(self.path.read_text())['rounds'].values()));self.assertIn('han-id',state['used'])
 def test_no_progress_pauses_round_after_reload(self):
  self.assertEqual(self.run_case(Session(advance=False))['battles'],1)
  again=Session();result=self.run_case(again);self.assertFalse(any(m=='BattleStart' for _,m,_ in again.calls));self.assertIn('no saved quest',result['results'][-1]['reason'])
 def test_prior_claim_does_not_prove_new_progress(self):
  s=Session(advance=False);account=s.account
  def claimed():
   p=account();s._initial[21]=[r+field(4,1) for r in s._initial[21]];return p
  s.account=claimed;result=self.run_case(s)
  self.assertFalse(any(r['status']=='progress verified' for r in result['results']))
 def test_target_lock_fleet_attempt_completed_and_wrong_participant_are_not_eligible(self):
  match=ga.overview(tournament(),'me',1000)[0];zone=match['targets'][0];target=zone['remainingSquadRows'][0]
  self.assertTrue(gac.attack_target(zone,target,match))
  for change in (dict(lockName='other'),dict(status=2),dict(id=''),dict(playerId='wrong'),dict(squad=field(1,field(2,'CAPITALCHIMAERA:SEVEN_STAR')))):
   self.assertFalse(gac.attack_target(zone,dict(target,**change),match))
  self.assertFalse(gac.attack_target(dict(zone,attemptCompleted=True),target,match))
  self.assertFalse(gac.attack_target(dict(zone,state=1),target,match))
 def test_round_account_and_run_allowance_isolation(self):
  journal=ledger.Journal(self.path);match=ga.overview(tournament(),'me',1000)[0]
  key=journal.key('me',match);other=journal.key('other',match);next_round=journal.key('me',dict(match,round=2))
  attempt=journal.begin(key,['han-id'],'target','run',1);journal.update(key,attempt,'verified')
  self.assertIsNotNone(ledger.blocked(journal.state(key),1,'run'))
  self.assertIsNone(ledger.blocked(journal.state(other),1,'run'));self.assertIsNone(ledger.blocked(journal.state(next_round),1,'run'))
  with self.assertRaises(RuntimeError):journal.begin(key,['han-id'],'another','new-run',20)
 def test_corrupt_journal_cannot_reset_admission_and_zero_allowance_sends_nothing(self):
  self.path.write_text('{bad')
  with self.assertRaises(RuntimeError):ledger.Journal(self.path).state('round')
  s=Session();result=gac.run(s,s.account(),maximum=0)[1];self.assertEqual(result['battles'],0);self.assertEqual(s.calls,[])
 def test_read_reconciliation_never_resets_uncertainty_or_sends_mutations(self):
  import gac_quest_reconcile
  s=Session(reject=3);self.run_case(s);before=self.path.read_bytes();s.calls=[]
  result=gac_quest_reconcile.inspect(s,s.account(),['han'])
  self.assertEqual([m for _,m,_ in s.calls],['GetTerritoryMapStatuses'])
  self.assertFalse(result['replayAllowed']);self.assertEqual(self.path.read_bytes(),before)
  self.assertEqual(result['attempts'][0]['nativeConsumedUnits'],[])
 def test_locked_provider_skill_and_defense_state_are_required(self):
  match=ga.overview(tournament(),'me',1000)[0]
  shield=dict(rows()[1],gacRequirement=gac.requirement(rows()[1]['description'],set()))
  plan,_=gac.select_squad(match,[shield]);self.assertIsNotNone(plan)
  for u in match['frozenRoster']:u['skills']={}
  plan,reason=gac.select_squad(match,[shield]);self.assertIsNone(plan)
  han=dict(rows()[0],gacRequirement=gac.requirement(rows()[0]['description'],{'HANSOLO'}))
  plan,reason=gac.select_squad(dict(match,defenses=[]),[han]);self.assertIsNone(plan)
 def test_phase_freshness_and_response_match_identity(self):
  s=Session();s.server_time=2001
  match,_=ga._find_match(tournament(),s,s.account());self.assertIsNone(match)
  match=ga.overview(tournament(),'me',1000)[0]
  response=s.rpc('BattleRpc','BattleStart',b'');response[7]=[field(1,'map')+field(8,8)]
  with self.assertRaises(RuntimeError):gac.entry_data(response,match)
 def test_every_friendly_defense_state_excludes_its_units(self):
  pack=lambda d:b''.join(field(k,v) for k,values in d.items() for v in values)
  for squad_status in (1,2,3):
   response=tournament();event=decode(response[4][0]);match=decode(event[2][0]);own=decode(match[2][0]);zone=decode(own[3][0])
   zone[3]=[field(5,'friendly-defense')+field(6,squad_status)+field(4,field(1,field(1,'han-id')+field(2,'HANSOLO:SEVEN_STAR')))]
   own[3]=[pack(zone)];match[2]=[pack(own)];event[2]=[pack(match)]
   selected=ga.overview({4:[pack(event)]},'me',1000)[0]
   self.assertNotIn('han-id',[u['id'] for u in gac.eligible_roster(selected)])
 def test_post_finish_confirmation_bypasses_cached_planning_state(self):
  class CachedSession(Session):
   def account(self):
    if getattr(self,'_account_read_cache',None):return self._account_read_cache
    profile=super().account();self._account_read_cache=profile;return profile
  result=self.run_case(CachedSession())
  self.assertEqual([(r['questId'],r['current']) for r in result['results'] if r['status']=='progress verified'],[('han',1),('shield',10)])
 def test_queue_inspection_reports_exact_target_and_squad_admission_without_writes(self):
  s=Session();s._gac_quest_journal=ledger.Journal(self.path)
  with patch.object(qc,'conditions',return_value=rows()):
   _,result=ga.run(s,dict(inspectOnly=True,questId='shield'),lambda _:None)
  self.assertTrue(result['readOnly']);self.assertEqual(result['battles'],0)
  self.assertEqual([m for _,m,_ in s.calls],['GetTerritoryMapStatuses'])
  self.assertFalse(self.path.exists());self.assertEqual([r['questId'] for r in result['questPlans']],['shield'])
  self.assertTrue(result['questPlans'][0]['eligibleSquad'])
  target=result['targetEligibility'][0]['targets'][0]
  self.assertTrue(target['eligible']);self.assertEqual(target['reasonCodes'],[])
  self.assertEqual(result['targetEligibility'][0]['returnedSquadStatuses'],{'1':1,'2':0,'3':0})
 def test_target_rejection_diagnostics_preserve_strict_identity_and_cell_guards(self):
  match=ga.overview(tournament(),'me',1000)[0];zone=match['targets'][0];target=zone['remainingSquadRows'][0]
  rejected=dict(target,playerId='',squad=b'')
  self.assertEqual(gac.attack_target_reasons(zone,rejected,match),['squad-owner-mismatch','squad-cells-not-returned'])
  self.assertFalse(gac.attack_target(zone,rejected,match))
  self.assertIn('squad-lock-present',gac.attack_target_reasons(zone,dict(target,lockName='held'),match))
 def test_native_encounter_index_must_address_a_returned_encounter(self):
  s=Session();response=s.rpc('BattleRpc','BattleStart',b'');data=decode(first(response,1))
  self.assertTrue(gac.entry_data(response))
  data[10]=[1]
  malformed={1:[b''.join(field(k,v) for k,values in data.items() for v in values)]}
  with self.assertRaises(RuntimeError):gac.entry_data(malformed)
 def test_native_nested_target_definitions_support_characters_and_reject_fleets_or_conflicts(self):
  nested=lambda definition:field(1,field(1,'enemy-unit')+field(6,field(13,definition)))
  self.assertTrue(gac.character_target(dict(squad=nested('VADER:SEVEN_STAR'))))
  self.assertFalse(gac.character_target(dict(squad=nested('CAPITALCHIMAERA:SEVEN_STAR'))))
  self.assertFalse(gac.character_target(dict(squad=field(1,field(2,'VADER:SEVEN_STAR')+field(6,field(13,'CAPITALCHIMAERA:SEVEN_STAR'))))))
  self.assertFalse(gac.character_target(dict(squad=field(1,field(1,'only-instance')))))

if __name__=='__main__':unittest.main()
