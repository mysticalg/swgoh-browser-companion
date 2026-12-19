"""Resource receipts preserve existing evidence without rebuilding the roster."""
import copy,sys,threading,unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import account_updates as updates
from protocol import field

class RefillPublishFastPathTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.profile=dict(allyCode='123456789',name='Offline fixture',syncedAt=100,serverTime=101,
   snapshotRevision='saved:1',balanceRevision='refill:2',balanceSyncedAt=101,
   currencies=[dict(type=2,quantity=950)],energy=[dict(type=1,current=220)],
   roster=[dict(definition='LUKEFARMBoy',instanceId='native-unit',galacticPower=2000)],rosterCount=1,
   questToasts=dict(source='confirmed-objectives',revision='saved:1',quests=[dict(id='original',current=2)]),
   cantinaUnlockHistory=dict(revision='saved:1',unlocks=[]))
  self.initial={2:[field(19,123456789)],5:[field(1,field(1,'native-unit')+field(2,'LUKEFARMBoy:SEVEN_STAR'))],21:[field(1,'original')+field(2,2)]}
  self.session=SimpleNamespace(_initial=self.initial,_account_read_cache=('scope',10,copy.deepcopy(self.profile)))
  self.state=dict(profile=dict(allyCode='123456789',snapshotRevision='saved:1',objectives=['keep saved state']),session=self.session,
   multiRun=dict(accounts=[dict(allyCode='123456789',current='Keep current task')]))
  self.stack.enter_context(patch.object(updates,'_state',self.state))
  self.stack.enter_context(patch.object(updates,'_lock',threading.Lock()))
  self.stack.enter_context(patch.object(updates,'_last_resource_balances',{'123456789':dict(currencies={'2':1000},energy={'1':100})}))
  self.quest=self.stack.enter_context(patch('quest_toast_feed.attach'))
  self.unlock=self.stack.enter_context(patch('cantina_unlock_history.record_snapshot',return_value=None))
  self.power=self.stack.enter_context(patch('galactic_power.attach'))
  self.history=self.stack.enter_context(patch('telemetry_history.record_snapshot'))
  self.remember=self.stack.enter_context(patch('live_controls.remember_session'))
  self.emit=self.stack.enter_context(patch('operation_log.emit'))
  self.quote=self.stack.enter_context(patch('farming.refill_quote',return_value=dict(price=50,purchases=1)))
 def test_validated_resource_response_skips_all_three_unchanged_rebuilds(self):
  before=copy.deepcopy(self.profile)
  updates.publish(self.session,self.profile,confirmation='response')
  self.quest.assert_not_called();self.unlock.assert_not_called();self.power.assert_not_called()
  self.assertEqual(self.profile,before)
  self.assertEqual(self.state['profile']['roster'],before['roster'])
  self.assertEqual(self.state['profile']['questToasts'],before['questToasts'])
  self.assertEqual(self.state['profile']['cantinaUnlockHistory'],before['cantinaUnlockHistory'])
  self.assertEqual(self.state['profile']['snapshotRevision'],'saved:1')
  self.assertEqual(self.state['profile']['balanceRevision'],'refill:2')
  self.assertEqual(self.state['profile']['objectives'],['keep saved state'])
  self.assertEqual(self.state['accountBalances']['accounts'][0]['energy'][0]['current'],220)
  self.assertEqual(self.state['profile']['currencies'][0]['quantity'],950)
  self.assertEqual(self.state['profile']['energyRefillQuotes'][1],dict(price=50,purchases=1))
  self.assertEqual(self.state['multiRun']['accounts'][0]['current'],'Keep current task')
  inspection=self.state['_accountInspection']['123456789']
  self.assertEqual(inspection['initial'],self.initial)
  self.assertEqual(inspection['profile']['balanceRevision'],'refill:2')
  self.history.assert_called_once_with(self.profile)
  self.remember.assert_called_once_with(self.session,self.profile)
  self.assertEqual(self.emit.call_count,2)
  gained=self.emit.call_args_list[0];spent=self.emit.call_args_list[1]
  self.assertIn('confirmed by refill response',gained.args[0])
  self.assertEqual((gained.args[2][0]['quantity'],spent.args[2][0]['quantity']),(120,50))
 def test_real_account_snapshot_still_refreshes_quest_unlock_and_power_evidence(self):
  updates.publish(self.session,self.profile)
  self.quest.assert_called_once_with(self.session,self.profile)
  self.unlock.assert_called_once_with(self.profile)
  self.power.assert_called_once_with(self.initial,self.profile)
  self.history.assert_called_once_with(self.profile)
 def test_response_still_publishes_without_roster_or_new_ownership_claims(self):
  self.profile.pop('roster');self.profile.pop('questToasts');self.profile.pop('cantinaUnlockHistory')
  updates.publish(self.session,self.profile,confirmation='response')
  self.assertEqual(self.state['profile']['energy'][0]['current'],220)
  self.assertNotIn('roster',self.state['profile'])
  self.assertNotIn('questToasts',self.state['profile'])
  self.quest.assert_not_called();self.unlock.assert_not_called();self.power.assert_not_called()
  self.history.assert_called_once_with(self.profile)
 def test_full_snapshot_keeps_normal_enrichment_even_without_a_bound_ui(self):
  with patch.object(updates,'_state',None),patch.object(updates,'_lock',None):
   updates.publish(self.session,self.profile)
  self.quest.assert_called_once();self.unlock.assert_called_once();self.power.assert_called_once()

if __name__=='__main__':unittest.main()
