import sys,unittest,json,socket,urllib.error
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import energy_refills,live_controls as controls
from quest_donation_diagnostics import safe_command_result
class RefillContextTests(unittest.TestCase):
 def setUp(self):controls._rows.clear();controls._processing.clear();controls._reconciliation.clear()
 def invoke(self,phase):
  failure=urllib.error.URLError(socket.gaierror(-2,'SECRET_URL_AND_TOKEN'))
  failure.rpc_service='StoreRpc' if phase=='submission' else 'PlayerRpc';failure.rpc_method='RefreshEnergy' if phase=='submission' else 'GetInitialData';failure.rpc_transport_phase='connect-or-send'
  profile={'allyCode':'123','serverTime':1000};session=SimpleNamespace(_initial={},account=Mock(return_value=profile),rpc=Mock(side_effect=failure if phase=='submission' else None))
  with patch('farming.balance',return_value=500),patch('farming.energy',return_value=100),patch('farming.refill_quote',return_value={'price':50}),patch('protocol.account_snapshot',side_effect=failure),patch('operation_log.emit'):
   _,result=energy_refills.manual_refill(session,{'energyType':7,'expectedPrice':50},None)
  self.assertEqual(session.rpc.call_count,1);return result
 def test_refill_submission_retains_safe_native_transport_context(self):
  r=self.invoke('submission');self.assertEqual(r['diagnostic']['requestPhase'],'energy-refill-submission');self.assertEqual(r['diagnostic']['request'],'StoreRpc.RefreshEnergy');self.assertTrue(r['costUnconfirmed']);self.assertIsNone(r['crystalsSpent']);self.assertNotIn('SECRET',json.dumps(r));self.assertEqual(r['diagnostic']['transportKind'],'dns-lookup')
 def test_successful_submission_lost_confirmation_is_distinct(self):
  r=self.invoke('confirmation');self.assertEqual(r['diagnostic']['requestPhase'],'energy-refill-confirmation');self.assertEqual(r['diagnostic']['request'],'PlayerRpc.GetInitialData');self.assertTrue(r['diagnostic']['mutationMayHaveOccurred']);self.assertEqual(r['crystalsBefore'],500)
 def test_public_result_cannot_copy_tokens_urls_or_arbitrary_nested_fields(self):
  r=safe_command_result({'crystalsSpent':None,'diagnostic':{'request':'https://SECRET','requestPhase':'energy-refill-submission','token':'SECRET','nested':{'authid':'SECRET'}}});self.assertNotIn('SECRET',json.dumps(r));self.assertEqual(r['failureDiagnostic'],{'requestPhase':'energy-refill-submission'})
 def test_queued_command_preserves_inner_phase_and_stops_without_retry(self):
  controls.enqueue('123','energy.refill',{'energyType':7,'expectedPrice':50},'fixture');profile={'allyCode':'123'};r=self.invoke('confirmation')
  with patch('energy_refills.manual_refill',return_value=(profile,r)) as refill,patch('operation_log.emit'):
   with self.assertRaises(controls.LiveCommandError) as caught:controls.boundary(SimpleNamespace(),profile)
  self.assertEqual(refill.call_count,1);d=caught.exception.diagnostic;self.assertEqual(d['requestPhase'],'energy-refill-confirmation');self.assertEqual(d['commandPhase'],'refill-reconciliation');self.assertEqual(d['request'],'PlayerRpc.GetInitialData');self.assertTrue(d['reconciliationRequired']);self.assertNotIn('SECRET',json.dumps(d))
if __name__=='__main__':unittest.main()
