"""Source-shaped territory receipts and deferred Smart defense verification."""
import copy,hashlib,sys,unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,text
import smart_territory_updates as updates,gac_auto_setup as setup
from test_gac_auto_setup import Session,layout

class SmartTerritoryUpdateTests(unittest.TestCase):
 def test_deploy_replaces_the_returned_map_and_preserves_other_maps(self):
  initial={50:[field(1,'tb')+field(9,1),field(1,'other-tb')],52:[field(1,'tw')],56:[field(1,'gac')]}
  new=field(1,'tb')+field(9,2)
  updates.apply(initial,('TerritoryRpc','DeployUnits'),field(1,'tb')+field(2,'zone')+field(5,9),{1:[new]})
  self.assertEqual(initial[50],[new,field(1,'other-tb')]);self.assertEqual(initial[52],[field(1,'tw')]);self.assertEqual(initial[56],[field(1,'gac')])

 def test_join_uses_response_field_three_for_tournament_status(self):
  initial={56:[field(1,'event:instance')+field(5,0)]};new=field(1,'event:instance')+field(5,1)
  updates.apply(initial,('TerritoryRpc','JoinTerritoryEvent'),field(1,'event:instance')+field(5,10),{3:[new]})
  self.assertEqual(initial[56],[new])

 def test_wrong_map_or_unknown_fields_do_not_publish_a_partial_projection(self):
  for response in ({1:[field(1,'another')]},{1:[field(1,'tb')],99:[b'unknown']},{1:[field(1,'tb'),field(1,'tb')]}):
   initial={50:[field(1,'tb')]};before=copy.deepcopy(initial)
   with self.assertRaises(ValueError):updates.apply(initial,('TerritoryRpc','DeployUnits'),field(1,'tb')+field(2,'zone'),response)
   self.assertEqual(initial,before)

 def test_empty_accepted_save_projects_only_its_complete_config(self):
  initial={76:[layout('3v3'),layout('5v5')]};new=layout('3v3',allowed=2)
  updates.apply(initial,('TerritoryRpc','SaveTerritoryDefense'),field(1,new),{})
  self.assertEqual(initial[76],[new,layout('5v5')])
  self.assertFalse(updates.verify(initial,{76:[layout('3v3'),layout('5v5')]}))
  self.assertTrue(updates.verify(initial,{76:[new,layout('5v5'),layout('server-default')]}))

 def test_defense_verification_ignores_action_normalization_but_checks_leader_and_cells(self):
  unit=field(1,'VADER')+field(2,2)+field(3,0)
  expected=layout('3v3',squad=field(1,unit)+field(3,2))
  normalized=layout('3v3',squad=field(1,unit)+field(3,1))
  changed=layout('3v3',squad=field(1,field(1,'VADER')+field(2,1)+field(3,0)))
  self.assertTrue(updates.verify({76:[expected]},{76:[normalized]}))
  self.assertFalse(updates.verify({76:[expected]},{76:[changed]}))

 def test_smart_save_uses_no_intermediate_snapshot_and_stays_provisional(self):
  session=Session(joined=True);session._smart_snapshot=SimpleNamespace(end_only=True)
  journal=session._gac_auto_setup_journal=setup.SetupJournal()
  _,result=setup.run(session)
  self.assertNotIn('GetInitialData',[method for _,method,_ in session.calls])
  rows=[row for row in result['results'] if row['status']=='pending-final-update']
  self.assertEqual(len(rows),2)
  for config in ('3v3','5v5'):
   state=journal.state(hashlib.sha256(('gac-event:instance:'+config).encode()).hexdigest())
   self.assertEqual(state['state'],'accepted');self.assertTrue(state['pendingFinalSnapshot'])
  self.assertTrue(setup.reconcile_smart_saves(session,session.initial))
  self.assertTrue(all(row['status']=='completed' for row in rows))
  for config in ('3v3','5v5'):
   state=journal.state(hashlib.sha256(('gac-event:instance:'+config).encode()).hexdigest())
   self.assertEqual(state['state'],'verified');self.assertFalse(state['pendingFinalSnapshot'])

 def test_failed_final_defense_verification_remains_uncertain_without_replay(self):
  session=Session(joined=True);session._smart_snapshot=SimpleNamespace(end_only=True)
  journal=session._gac_auto_setup_journal=setup.SetupJournal()
  _,result=setup.run(session)
  self.assertFalse(setup.reconcile_smart_saves(session,{76:[layout('3v3'),layout('5v5')]}))
  self.assertTrue(any(row['status']=='unverified' for row in result['results']))
  self.assertTrue(all(row['state']=='uncertain' for row in journal.read().values()))

if __name__=='__main__':unittest.main()
