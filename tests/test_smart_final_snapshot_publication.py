"""Confirmed final reads replace provisional display metadata even on failure."""
import copy,threading,unittest
from contextlib import ExitStack
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture
from protocol import field,account_snapshot,profile_from_initial
import account_updates as updates,account_inspection as inspection,smart_snapshot as local

CODE='111222333'

class FinalSnapshotPublicationTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.session=NativeFixture();self.lock=threading.RLock()
  self.state=dict(profile=dict(allyCode=CODE,name='Fixture'),session=self.session,
   multiRun=dict(accounts=[dict(allyCode=CODE,error='Task still needs attention')]))
  for module,name,value in ((updates,'_state',self.state),(updates,'_lock',self.lock),(updates,'_last_resource_balances',{}),
                            (inspection,'_state',self.state),(inspection,'_lock',self.lock)):
   self.stack.enter_context(patch.object(module,name,value))
  self.stack.enter_context(patch.object(updates,'operation_scope',return_value='final-snapshot-publication-fixture'))
  self.stack.enter_context(patch('quest_toast_feed.attach'))
  self.stack.enter_context(patch('cantina_unlock_history.record_snapshot',return_value=None))
  self.stack.enter_context(patch('telemetry_history.record_snapshot'))
  self.stack.enter_context(patch('operation_log.emit'))

 def test_failed_smart_action_keeps_error_but_final_native_state_clears_cached_provisional_flags(self):
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   session.rpc('StoreRpc','RefreshEnergy',field(1,1))
   rendered=inspection.read(self.state,self.lock,CODE,enrich=lambda _initial,profile:profile.update(inventoryItems=[]))
   self.assertTrue(rendered['pendingReconciliation'])
   self.assertEqual(rendered['snapshotSource'],'action-updates')
   session.options['unknown']=True
   session.rpc('StoreRpc','RefreshEnergy',field(1,1))
   return account_snapshot(session),dict(error=None)
  profile,result=run(self.session)
  self.assertIsNotNone(result['error']);self.assertIn('Unsupported action response',result['snapshotIssue'])
  self.assertEqual(self.session.calls.count('GetInitialData'),2)
  self.assertEqual(result['snapshotStats']['fallbacks'],1)
  cached=inspection.read(self.state,self.lock,CODE)
  for value in (profile,cached,self.state['_accountInspection'][CODE]['profile'],self.state['profile'],self.state['multiRun']['accounts'][0],self.state['accountBalances']['accounts'][0]):
   self.assertFalse(value['pendingReconciliation']);self.assertEqual(value['snapshotSource'],'account-snapshot')
  self.assertEqual(next(row['quantity'] for row in cached['currencies'] if row['type']==2),1900)
  self.assertEqual(self.state['multiRun']['accounts'][0]['error'],'Task still needs attention')

 def test_legacy_confirmed_revision_overrides_old_rendered_provisional_metadata_without_fetching(self):
  self.session._initial=self.session.initial();profile=profile_from_initial(self.session,self.session._initial)
  profile.update(snapshotRevision='native-epoch:2',balanceRevision='native-epoch:2')
  self.state['_accountInspection']={CODE:dict(profile=profile,initial=copy.deepcopy(self.session._initial),
   rendered=dict(profile,pendingReconciliation=True,snapshotSource='action-updates'))}
  public=inspection.read(self.state,self.lock,CODE)
  self.assertFalse(public['pendingReconciliation']);self.assertEqual(public['snapshotSource'],'account-snapshot')
  self.assertEqual(self.session.calls,[])

 def test_resource_receipt_does_not_clear_pending_full_state_confirmation(self):
  self.session._initial=self.session.initial();profile=profile_from_initial(self.session,self.session._initial)
  profile.update(snapshotRevision='smart-local:fixture:1',balanceRevision='smart-local:fixture:1',pendingReconciliation=True,snapshotSource='action-updates')
  updates.publish_projection(self.session,profile)
  updates.publish(self.session,copy.deepcopy(profile),confirmation='response')
  public=inspection.read(self.state,self.lock,CODE,enrich=lambda *_:None)
  self.assertTrue(public['pendingReconciliation']);self.assertEqual(public['snapshotSource'],'action-updates')
  self.assertTrue(self.state['multiRun']['accounts'][0]['pendingReconciliation'])

 def test_legacy_refill_revision_is_not_misidentified_as_a_confirmed_full_snapshot(self):
  self.session._initial=self.session.initial();profile=profile_from_initial(self.session,self.session._initial)
  profile.update(snapshotRevision='native-epoch:1',balanceRevision='refill:receipt')
  self.state['_accountInspection']={CODE:dict(profile=profile,initial=copy.deepcopy(self.session._initial),
   rendered=dict(profile,pendingReconciliation=True,snapshotSource='action-updates'))}
  public=inspection.read(self.state,self.lock,CODE)
  self.assertTrue(public['pendingReconciliation']);self.assertEqual(public['snapshotSource'],'action-updates')

 def test_mismatched_native_identity_cannot_clear_a_projected_accounts_markers(self):
  self.session._initial=self.session.initial();profile=profile_from_initial(self.session,self.session._initial)
  profile.update(snapshotRevision='smart-local:fixture:1',pendingReconciliation=True,snapshotSource='action-updates')
  updates.publish_projection(self.session,profile)
  wrong=dict(profile,allyCode='999888777')
  with self.assertRaisesRegex(ValueError,'identity'):updates.publish(self.session,wrong)
  self.assertTrue(self.state['profile']['pendingReconciliation'])
  self.assertNotIn('999888777',self.state['_accountInspection'])

if __name__=='__main__':unittest.main()
