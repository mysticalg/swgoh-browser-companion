"""Known closed entries remain blocked without inventing uncertain spending."""
import unittest
from unittest.mock import patch
import test_coliseum_combat_driver as fixture
import coliseum_combat_driver as driver
import coliseum_journal as journals
import test_coliseum_daily as daily_fixture
import coliseum
import smart
import test_smart_daily_first as smart_fixture

class SettledBlocks(unittest.TestCase):
 def run_block(self,reason):
  account=fixture.Account()
  with fixture.CombatDriverTests().mocked(),patch.object(journals.Journal,'blocked',return_value=reason):
   _,report=driver.run(account,{'serverTime':fixture.NOW},maximum=1,upgrade=True,progress=lambda _:None)
  self.assertEqual(account.calls,[]);self.assertEqual(report['battles'],0);self.assertEqual(report['crystalsSpent'],0)
  return report
 def test_saved_closed_entry_is_blocked_without_spending_failure(self):
  reason='This Coliseum entry was accepted and closed; identical unverified criteria will not be repeated.'
  report=self.run_block(reason)
  self.assertIsNone(report['error']);self.assertEqual(report['blockedReason'],reason)
  self.assertEqual(report['results'][0]['status'],'blocked')
 def test_unconfirmed_previous_entry_keeps_its_error(self):
  reason='An earlier Coliseum attempt awaits confirmation. No repeat sent.'
  self.assertEqual(self.run_block(reason)['error'],reason)
 def test_daily_uses_the_established_participation_route_directly(self):
  account=daily_fixture.DailyAccount()
  with daily_fixture.ColiseumDaily().mocks(),patch.object(coliseum,'run',side_effect=lambda session,options,progress:(session.account(),dict(results=[],error=None,battles=1,crystalsSpent=0))) as run:
   _,report=coliseum.daily(account)
  self.assertEqual([call.args[1]['properCombat'] for call in run.call_args_list],[False])
  self.assertEqual(report['battles'],1)
 def test_optional_score_combat_waits_for_the_accepted_daily_entry(self):
  account=smart_fixture.Session();account._coliseum_pending=[dict(report=dict(verificationPending=True,error=None))]
  with patch.object(coliseum,'run',side_effect=AssertionError('The accepted daily must be confirmed first')):
   _,report=smart.run(account,dict(steps=['coliseum'],crystalLimit=0,autoResources=False,eventsRoutine=False,shipmentRoutine=False),lambda _:None)
  self.assertIsNone(report['error'],report)
  self.assertEqual(report['details']['Coliseum free battles and Era upgrades']['results'][0]['status'],'waiting')

if __name__=='__main__':unittest.main()
