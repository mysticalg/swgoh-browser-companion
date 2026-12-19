import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import grand_arena as ga,grand_arena_quests as quests,questcombat as qc,gac_quest_journal as ledger
from protocol import field,decode,first
from test_grand_arena_quests import Session,tournament

class Participation(unittest.TestCase):
 def test_no_quest_smart_retreat_is_verified_by_final_native_change_in_two_reads(self):
  import smart,account_updates
  from contextlib import ExitStack
  from test_gac_smart_attack import GacFixture,pack
  class Fixture(GacFixture):
   def initial(self):
    initial=super().initial()
    if self.quest:
     event=decode(initial[56][0]);match=decode(event[2][0]);away=decode(match[3][0]);zone=decode(away[3][0]);target=decode(zone[3][0]);target[8]=[1];zone[3]=[pack(target)];away[3]=[pack(zone)];match[3]=[pack(away)];event[2]=[pack(match)];initial[56]=[pack(event)]
    return initial
  s=Fixture();j=ledger.Journal()
  with ExitStack() as stack:
   for name in ('publish','publish_projection'):stack.enter_context(patch.object(account_updates,name))
   stack.enter_context(patch.object(account_updates,'operation_scope',return_value='participation-fixture'))
   stack.enter_context(patch.object(ledger,'for_session',return_value=j))
   stack.enter_context(patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3',zones={'home':0})}}))
   stack.enter_context(patch.object(qc,'conditions',return_value=[]))
   _,result=smart.run(s,dict(steps=['gac'],autoResources=False,autoUpgrades=False,crystalLimit=0),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(s.calls.count('GetInitialData'),2)
  self.assertEqual(s.calls.count('BattleStart'),1);self.assertEqual(s.calls.count('BattleFinish'),1);self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertEqual(result['details']['Grand Arena setup and attack quests']['results'][0]['status'],'participation verified')
  self.assertEqual(next(iter(j.read().values()))['attempts'][0]['state'],'verified')
 def test_native_getter_uses_own_attempt_or_away_locked_defeated(self):
  m=ga.overview(tournament(),'me',1000)[0]
  self.assertTrue(m['participationKnown']);self.assertFalse(m['hasAttacked'])
  response=tournament();pack=lambda d:b''.join(field(k,v) for k,values in d.items() for v in values)
  event=decode(response[4][0]);match=decode(event[2][0]);own=decode(match[2][0]);zone=decode(own[3][0]);zone[6]=[1];own[3]=[pack(zone)];match[2]=[pack(own)];event[2]=[pack(match)]
  self.assertTrue(ga.overview({4:[pack(event)]},'me',1000)[0]['hasAttacked'])
 def test_participation_squad_is_locked_type55_and_only_one_unused_unit(self):
  match=ga.overview(tournament(),'me',1000)[0]
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3')}}):plan,reason=quests.select_squad(match,[dict(id='@participation',gacRequirement=dict(participation=True))])
  self.assertIsNone(reason);self.assertEqual(len(plan['units']),1);self.assertEqual(first(decode(plan['squad']),4),55)
 def test_no_quest_auto_falls_back_only_on_positive_first_attack_state(self):
  s=Session();p=s.account();match=ga.overview(tournament(),'me',1000)[0]
  with patch('gac_enrollment_admission.feature_admission',return_value={'eligible':True}),patch.object(ga,'_find_match',return_value=(match,[match])),patch.object(quests,'pending',return_value=[]),patch.object(quests,'run',return_value=(p,dict(results=[],battles=1,error=None))) as run,patch.object(ga,'finish_snapshot',return_value=p):
   ga.automatic(s,{},lambda _:None);self.assertTrue(run.call_args.kwargs['participation'])
   run.reset_mock();match['hasAttacked']=True;ga.automatic(s,{},lambda _:None);run.assert_not_called()
 def test_failed_final_proof_preserves_uncertain_entry(self):
  s=Session();m=ga.overview(tournament(),'me',1000)[0];j=ledger.Journal();key=j.key('me',m);a=j.begin(key,['one'],'target','run',1,{})
  j.update(key,a,'finished');s._gac_pending_final_quests=[(j,key,a,{},[{}],dict(accountId='me',mapId='map',opponentId=m['opponentId'],participation=True,beforeMatch=m))]
  initial={1:[b'me'],56:tournament()[4]}
  with self.assertRaisesRegex(RuntimeError,'lacks changed'):quests.reconcile_smart_attacks(s,initial)
  self.assertEqual(j.state(key)['attempts'][0]['state'],'finished')

if __name__=='__main__':unittest.main()
