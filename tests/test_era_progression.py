"""Current owned Era units use dedicated resources through native receipt checks."""
import unittest
from test_coliseum_upgrades import Squad,setUpModule
import era_progression,smart_snapshot
from protocol import account_snapshot


@smart_snapshot.tracked(end_only=True)
def perform(session):
 return era_progression.run(session,{},lambda _:None)


class EraProgressionTests(unittest.TestCase):
 def test_spends_available_era_currency_on_owned_nonquest_units(self):
  session=Squad();_,report=perform(session)
  self.assertIsNone(report['error'],report)
  self.assertEqual(session.requests,[('MOROFF',2),('EDRIOTWOTUBES',2)])
  self.assertEqual(report['spent'],{50:600});self.assertEqual(report['crystalsSpent'],0)
  self.assertEqual(session.calls,['GetInitialData','LevelUpEraUnit','LevelUpEraUnit','GetInitialData'])

 def test_moroff_gets_coliseum_priority_before_other_owned_units(self):
  session=Squad(600,15);_,report=perform(session)
  self.assertIsNone(report['error']);self.assertEqual(session.requests,[('MOROFF',2)])

 def test_loaned_variants_and_unreleased_units_are_not_upgraded(self):
  session=Squad(bases=['SAWGERRERA:LOANED','BAILORGANA','JYNERSOUNDERCOVER'])
  _,report=perform(session)
  self.assertIsNone(report['error']);self.assertEqual(session.requests,[])

 def test_unspent_currency_explains_missing_recipe_materials(self):
  session=Squad(50000,0);_,report=perform(session)
  self.assertEqual(session.requests,[])
  self.assertTrue(all(not row['available'] and row['shortfalls'] for row in report['remaining']))

 def test_lost_upgrade_reply_stops_without_attempting_another_unit(self):
  session=Squad();session.bad='lost';_,report=perform(session)
  self.assertTrue(report['error']);self.assertEqual(len(session.requests),1)

 def test_read_only_preview_reports_current_levels_without_a_mutation(self):
  session=Squad();profile=account_snapshot(session);rows=era_progression.preview(session._initial,profile)
  self.assertEqual([row['base'] for row in rows],['MOROFF','EDRIOTWOTUBES'])
  self.assertTrue(all(row['available'] for row in rows));self.assertEqual(session.requests,[])

 def test_module_purchase_targets_only_current_missing_native_next_level_inputs(self):
  session=Squad(50000,0);profile=account_snapshot(session)
  needs=era_progression.module_needs(session._initial,profile)
  self.assertEqual(needs,{'era_upgrade_basic_1':10})
  session=Squad(50000,100);profile=account_snapshot(session)
  self.assertEqual(era_progression.module_needs(session._initial,profile),{})


if __name__=='__main__':unittest.main()
