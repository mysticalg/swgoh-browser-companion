"""Smart progress publication is provisional and never confirms rewards."""
import copy,sys,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import account_updates as updates,multi_account
from protocol import field

CODE='111222333'

def profile(revision='smart-local:fixture:1'):
 return dict(allyCode=CODE,name='Fixture',serverTime=1797200000,syncedAt=1797200000,
             currencies=[dict(type=2,quantity=1950)],energy=[dict(type=1,current=220)],
             roster=[dict(definition='VADER',level=85,gear=13)],rosterCount=1,
             dailies=[dict(id='daily',current=2,target=3,claimed=False)],inbox=[],freeClaims=[],snapshotRevision=revision)

class ProjectionPublicationTests(unittest.TestCase):
 def setUp(self):
  self.session=SimpleNamespace(_initial={5:[b'']},_account_read_cache=('confirmed',1,{'balance':2000}))
  self.state=dict(profile={**profile('confirmed'), 'dailies':[dict(id='daily',current=0,target=3)]},session=object(),multiRun={'accounts':[dict(allyCode=CODE)]},accountBalances={'accounts':[dict(allyCode=CODE)]})
  self.baseline={CODE:{'currencies':{'2':2000},'energy':{'1':100}}}
  for name,value in (('_state',self.state),('_lock',threading.RLock()),('_last_resource_balances',self.baseline)):
   context=patch.object(updates,name,value);context.start();self.addCleanup(context.stop)
  context=patch('farming.refill_quote',return_value=None);context.start();self.addCleanup(context.stop)

 def test_local_dailies_roster_and_resources_reach_every_public_view_without_confirmation(self):
  before=copy.deepcopy(self.baseline);cache=copy.deepcopy(self.session._account_read_cache)
  with patch('quest_toast_feed.attach',side_effect=AssertionError('Confirmed quest feed')),patch('cantina_unlock_history.record_snapshot',side_effect=AssertionError('Confirmed unlock history')),patch('telemetry_history.record_snapshot',side_effect=AssertionError('Confirmed telemetry')),patch('operation_log.emit',side_effect=AssertionError('Confirmed rewards')):
   self.assertTrue(updates.publish_projection(self.session,profile()))
  targets=[self.state['profile'],self.state['multiRun']['accounts'][0],self.state['accountBalances']['accounts'][0],self.state['_accountInspection'][CODE]['profile']]
  for target in targets:
   self.assertEqual(target['dailies'][0]['current'],2);self.assertEqual(target['roster'][0]['gear'],13)
   self.assertEqual(target['currencies'][0]['quantity'],1950);self.assertTrue(target['pendingReconciliation'])
   self.assertEqual(target['snapshotSource'],'action-updates');self.assertEqual(target['snapshotRevision'],'smart-local:fixture:1')
  self.assertIs(self.state['session'],self.session);self.assertEqual(self.baseline,before);self.assertEqual(self.session._account_read_cache,cache)

 def test_publication_copies_values_and_does_not_change_foreground_account(self):
  self.state['profile']['allyCode']='999888777';selected=self.state['session'];value=profile()
  updates.publish_projection(self.session,value);value['dailies'][0]['current']=999
  self.assertIs(self.state['session'],selected);self.assertEqual(self.state['profile']['allyCode'],'999888777')
  self.assertEqual(self.state['multiRun']['accounts'][0]['dailies'][0]['current'],2)
  self.state['multiRun']['accounts'][0]['dailies'][0]['current']=7
  self.assertEqual(self.state['accountBalances']['accounts'][0]['dailies'][0]['current'],2)

 def test_final_snapshot_replaces_projected_dailies_and_clears_pending_markers(self):
  updates.publish_projection(self.session,profile());fresh=profile('fresh-snapshot');fresh['dailies'][0].update(current=3,claimed=True);fresh['roster']=[]
  with patch('quest_toast_feed.attach'),patch('cantina_unlock_history.record_snapshot',return_value=None),patch('telemetry_history.record_snapshot'),patch('operation_log.emit'):
   updates.publish(self.session,fresh)
  for target in (self.state['profile'],self.state['multiRun']['accounts'][0],self.state['accountBalances']['accounts'][0]):
   self.assertFalse(target['pendingReconciliation']);self.assertEqual(target['snapshotSource'],'account-snapshot')
   self.assertEqual(target['snapshotRevision'],'fresh-snapshot');self.assertTrue(target['dailies'][0]['claimed'])
  self.assertEqual(self.baseline[CODE]['currencies']['2'],1950)

 def test_group_progress_uses_current_projected_roster_instead_of_loading_roster(self):
  observed=[]
  class Session:
   def __init__(self,*_):pass
   def active(self):return True
   def account(self,compact=True):return dict(allyCode=CODE,roster=[dict(definition='VADER',gear=1)])
  def run(path,payload,session,report):
   session._smart_snapshot=SimpleNamespace(profile=profile());report({'current':'Local upgrade finished'})
   return profile(),dict(error=None,crystalsSpent=0)
  with patch.object(multi_account,'Session',Session),patch.object(multi_account.session_store,'load',return_value={CODE:True}),patch.object(multi_account,'_run_activity',side_effect=run),patch.object(updates,'ensure_running_binding'),patch.object(updates,'pin_smart_batch_display'):
   multi_account.run('/api/action/smart.run',{'crystalLimit':0},[dict(allyCode=CODE)],lambda _,value:observed.append(value))
  current=next(value for value in observed if value.get('current')=='Local upgrade finished')
  self.assertEqual(current['roster'][0]['gear'],13)

if __name__=='__main__':unittest.main()
