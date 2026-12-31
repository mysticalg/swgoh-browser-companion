"""Native empty skip and typed FTUE messages; no linked account access."""
import copy,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import tutorials,account_updates,smart_snapshot,daily_reset_sync
from protocol import field,decode,first,text,RpcError
from snapshot_native_fixture import NativeFixture,NOW

class TutorialServer(NativeFixture):
 def __init__(self):
  super().__init__();self.level=1;self.complete=False;self.roster=False;self.skip_failure=None;self.group_failure=None
  self.groups={'lesson':True,'offer':False};self.commands=[]
 def initial(self):
  data=super().initial();data[2][0]+=field(1,int(self.complete))
  if self.roster:data[5][0]+=field(1,field(1,'starter')+field(2,'JEDIKNIGHTCONSULAR:ONE_STAR')+field(8,1)+field(9,1))
  data[17]=[field(1,k)+field(8,int(ftue))+field(6,NOW-100)+field(7,NOW+1000) for k,ftue in self.groups.items()]
  return data
 def rpc(self,service,method,payload=b''):
  if method not in ('SkipTutorial','DismissContextualMessage'):return super().rpc(service,method,payload)
  self.calls.append(method);self.commands.append((service,method,payload));self._last_rpc_updates=[]
  if method=='SkipTutorial':
   assert payload==b''
   if self.skip_failure=='reject':raise RpcError(9)
   if self.skip_failure=='lost':self.complete=True;self.roster=True;raise TimeoutError('lost response')
   if self.skip_failure=='unchanged':return {}
   self.complete=True;self.roster=self.skip_failure!='no-roster';self.level=2
  else:
   assert set(decode(payload))=={1};key=text(decode(payload),1);assert self.groups[key] is True
   if self.group_failure=='lost':raise TimeoutError('lost dismissal')
   if self.group_failure!='unchanged':del self.groups[key]
  return {}

class Tutorials(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  p=patch.object(tutorials,'STATE_PATH',Path(self.temp.name)/'preferences.json');p.start();self.addCleanup(p.stop)
  p=patch.object(daily_reset_sync,'STATE_PATH',Path(self.temp.name)/'reset.json');p.start();self.addCleanup(p.stop)
  for name in ('publish','publish_projection'):
   p=patch.object(account_updates,name);p.start();self.addCleanup(p.stop)
  p=patch.object(account_updates,'operation_scope',return_value='tutorial-fixture');p.start();self.addCleanup(p.stop)
  account_updates.install(TutorialServer)
 def run_tutorials(self,session,**payload):return tutorials.run(session,payload,lambda _:None)
 def test_native_skip_verifies_starters_then_dismisses_ftue_only(self):
  s=TutorialServer();p,r=self.run_tutorials(s,autoComplete=True)
  self.assertIsNone(r['error'],r);self.assertEqual(s.calls.count('SkipTutorial'),1)
  self.assertEqual(s.calls.count('DismissContextualMessage'),1);self.assertEqual(s.groups,{'offer':False})
  self.assertTrue(r['tutorials']['characterOnboardingComplete']);self.assertTrue(r['tutorials']['starterRosterPresent'])
  self.assertTrue(tutorials.enabled('111222333'));self.assertEqual(r['crystalsSpent'],0)
  self.assertTrue(all(row['status']=='verified' for row in r['results']))
  self.assertTrue(p['roster']);self.assertEqual(s.calls.count('GetInitialData'),3)
 def test_rejection_and_unchanged_state_do_not_repeat(self):
  for failure in ('reject','unchanged'):
   with self.subTest(failure=failure),patch.object(tutorials,'STATE_PATH',Path(self.temp.name)/(failure+'.json')):
    s=TutorialServer();s.skip_failure=failure;self.run_tutorials(s)
    _,r=self.run_tutorials(s);self.assertEqual(s.calls.count('SkipTutorial'),1)
    self.assertEqual(r['results'][0]['status'],'blocked')
    fresh=TutorialServer();fresh.skip_failure=failure;self.run_tutorials(fresh)
    self.assertNotIn('SkipTutorial',fresh.calls)
 def test_lost_skip_is_settled_by_native_flag_and_not_replayed(self):
  s=TutorialServer();s.skip_failure='lost';_,r=self.run_tutorials(s)
  self.assertTrue(r['error']);self.assertEqual(tutorials._stored('111222333')['pending'],'skip')
  _,r=self.run_tutorials(s);self.assertIsNone(r['error'],r);self.assertEqual(s.calls.count('SkipTutorial'),1)
  self.assertNotIn('pending',tutorials._stored('111222333'))
 def test_unconfirmed_dismissal_is_not_replayed_across_runs(self):
  s=TutorialServer();s.group_failure='lost';self.run_tutorials(s)
  _,r=self.run_tutorials(s);self.assertIn('unconfirmed',r['error'])
  self.assertEqual(s.calls.count('DismissContextualMessage'),1)
 def test_a_flag_without_starter_units_is_not_called_ready(self):
  s=TutorialServer();s.skip_failure='no-roster';_,r=self.run_tutorials(s,maxMessages=0)
  self.assertIn('starter roster',r['error']);self.assertFalse(r['tutorials']['starterRosterPresent'])
  self.run_tutorials(s);self.assertEqual(s.calls.count('SkipTutorial'),1)
 def test_message_limit_and_already_complete_account_need_no_skip(self):
  s=TutorialServer();s.complete=s.roster=True;s.groups={'one':True,'two':True,'offer':False}
  _,r=self.run_tutorials(s,maxMessages=1)
  self.assertNotIn('SkipTutorial',s.calls);self.assertEqual(s.calls.count('DismissContextualMessage'),1)
  self.assertEqual(r['tutorials']['remainingMessages'],1)
 def test_automatic_preflight_is_opt_in_and_refreshes_smart_seed(self):
  s=TutorialServer();p=s.account();self.assertIsNone(tutorials.before_action(s))
  tutorials.configure(s,{'enabled':True},lambda _:None)
  s._smart_start_snapshot=(p,copy.deepcopy(s._initial),0,{})
  _,r=tutorials.before_action(s);self.assertIsNone(r['error'],r)
  self.assertEqual(s._smart_start_snapshot[1],s._initial);self.assertEqual(s._smart_start_snapshot[0]['level'],2)
  calls=len(s.calls);self.assertIsNone(tutorials.before_action(s));self.assertEqual(len(s.calls),calls)
 def test_scan_disable_and_corrupt_preferences_never_mutate_game(self):
  s=TutorialServer();_,r=tutorials.scan(s,{},lambda _:None);self.assertTrue(r['readOnly'])
  tutorials.configure(s,{'enabled':False},lambda _:None);self.assertIsNone(tutorials.before_action(s))
  self.assertEqual(s.commands,[])
  tutorials.STATE_PATH.write_text('bad json',encoding='utf8')
  with self.assertRaises(ValueError):self.run_tutorials(s,autoComplete=True)
  self.assertEqual(tutorials.STATE_PATH.read_text(),'bad json');self.assertEqual(s.commands,[])
 def test_mid_smart_skip_is_refused_before_any_command(self):
  s=TutorialServer();s._smart_snapshot=object()
  with self.assertRaisesRegex(RuntimeError,'before starting'):self.run_tutorials(s)
  self.assertEqual(s.commands,[])
 def test_registry_bootstraps_before_the_smart_snapshot_owner(self):
  import actions
  from protocol import account_snapshot
  s=TutorialServer();profile=s.account();tutorials.configure(s,{'enabled':True},lambda _:None)
  s._smart_start_snapshot=(profile,copy.deepcopy(s._initial),0,{})
  entered=[]
  @smart_snapshot.tracked(end_only=True)
  def handler(session,payload,progress):
   profile=account_snapshot(session);entered.append((profile['level'],len(profile['roster'])))
   return profile,dict(results=[],error=None)
  with patch.dict(actions.ACTIONS,{'smart.run':dict(label='Offline Smart owner',handler=handler)}):
   _,result=actions.execute('smart.run',s,{},lambda _:None)
  self.assertEqual(entered,[(2,1)]);self.assertIsNone(result['error'],result)
  self.assertEqual(s.calls.count('SkipTutorial'),1);self.assertIn('tutorialCompletion',result)
 def test_rejected_bootstrap_stops_before_the_requested_job(self):
  import actions
  from unittest.mock import Mock
  s=TutorialServer();s.skip_failure='reject';s.account();tutorials.configure(s,{'enabled':True},lambda _:None)
  handler=Mock()
  with patch.dict(actions.ACTIONS,{'smart.run':dict(label='Offline Smart owner',handler=handler)}):
   _,result=actions.execute('smart.run',s,{},lambda _:None)
  self.assertTrue(result['error']);handler.assert_not_called();self.assertEqual(s.calls.count('SkipTutorial'),1)
 def test_level_unlock_tutorials_are_cleared_after_successful_job(self):
  import actions
  s=TutorialServer();s.complete=s.roster=True;s.groups={'ordinary-offer':False};s.account()
  tutorials.configure(s,{'enabled':True},lambda _:None)
  def handler(session,payload,progress):
   self.assertIsNone(getattr(session,'_smart_snapshot',None))
   session.groups['new-level-lesson']=True
   session._initial=session.initial()
   return session.account(),dict(error=None,battles=1)
  with patch.dict(actions.ACTIONS,{'smart.run':dict(label='Offline level unlock',handler=handler)}):
   _,result=actions.execute('smart.run',s,{},lambda _:None)
  self.assertEqual(result['battles'],1);self.assertIsNone(result['error'])
  self.assertEqual(result['tutorialFollowup']['tutorials']['remainingMessages'],0)
  self.assertEqual(s.calls.count('DismissContextualMessage'),1)
  self.assertNotIn('SkipTutorial',s.calls);self.assertEqual(s.groups,{'ordinary-offer':False})
 def test_failed_job_does_not_start_tutorial_cleanup(self):
  s=TutorialServer();s.complete=s.roster=True;s.account();tutorials.configure(s,{'enabled':True},lambda _:None)
  self.assertIsNone(tutorials.after_action(s,dict(error='Unknown accepted action; reconcile first')))
  self.assertEqual(s.commands,[])
 def test_new_native_link_uses_global_default_and_saves_account_before_skip(self):
  import connection
  tutorials.set_new_account_default(True)
  saved=[]
  class NewSession(TutorialServer):
   def active(self):return True
   def rpc(self,service,method,payload=b''):
    if method=='SkipTutorial':self.assert_saved=bool(saved)
    return super().rpc(service,method,payload)
  s=NewSession()
  class Store:
   def list_accounts(self):return []
   def save(self,record,code,name):saved.append((code,name))
  class Reader:
   def sessions(self):return [dict(endpoint='https://sw-live.cgswprod.com/rpc',authid='fixture',token='fixture')],0
   def close(self):pass
  _,profile=connection.connect_account(force_native=True,store=Store(),session_factory=lambda record:s,reader_factory=Reader)
  self.assertEqual(profile['level'],2);self.assertTrue(s.assert_saved)
  self.assertTrue(tutorials.enabled('111222333'));self.assertTrue(profile['tutorials']['automatic'])
  self.assertEqual(s.calls.count('SkipTutorial'),1)
 def test_new_account_default_respects_opt_out_and_mature_existing_accounts(self):
  tutorials.set_new_account_default(True)
  s=TutorialServer();profile=s.account();tutorials.configure(s,{'enabled':False},lambda _:None)
  tutorials.on_connect(s,profile,newly_linked=True);self.assertNotIn('SkipTutorial',s.calls)
  t=TutorialServer();t.complete=t.roster=True;t.level=85;t.groups={'offer':False};profile=t.account()
  tutorials.on_connect(t,profile);self.assertNotIn('SkipTutorial',t.calls)
 def test_fresh_imported_account_gets_default_on_first_smart_run(self):
  tutorials.set_new_account_default(True);s=TutorialServer();s.account()
  _,result=tutorials.before_action(s)
  self.assertIsNone(result['error'],result);self.assertEqual(s.calls.count('SkipTutorial'),1)
  self.assertTrue(tutorials.enabled('111222333'))
 def test_new_default_persists_without_changing_existing_opt_ins(self):
  tutorials._record('111222333',autoComplete=True)
  tutorials.set_new_account_default(True)
  data=json.loads(tutorials.STATE_PATH.read_text())
  self.assertTrue(data['newAccountsAutomatic']);self.assertTrue(data['accounts']['111222333']['autoComplete'])

if __name__=='__main__':unittest.main()
