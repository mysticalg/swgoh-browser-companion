"""Native-shaped reset clock/quota fixtures; no real accounts or game IO."""
import copy,io,json,sys,tempfile,threading,types,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import daily_reset_sync as reset
from protocol import field,decode,first,RpcError

NOW=1800000000
CONFIG={key:copy.deepcopy(reset.CATALOGUE[key]) for key in ('allowedChanges','maxShiftHoursExclusive','cooldownId','offsets')}

class NativeFixture:
 def __init__(self,offset=0):
  self.offset=offset;self.changes=2;self.expiry=(NOW+30000000)*1000;self.crystals=77;self.cooldown=None;self.calls=[];self.code=111222333;self.options={};self.now=NOW;self._initial={}
 def initial(self):
  minute=(-self.offset)%1440;candidate=(self.now//86400)*86400+minute*60
  if candidate<=self.now:candidate+=86400
  player=field(19,self.code)+(field(23,reset.zigzag(self.offset)) if self.offset else b'')
  value={2:[player],5:[field(9,field(1,2)+field(2,self.crystals))],22:[candidate],60:[field(1,self.changes)+(field(2,self.expiry) if self.expiry is not None else b'')]}
  if self.cooldown:value[31]=[field(1,'TIME_ZONE_CHANGE_COOLDOWN')+field(2,self.cooldown)]
  return value
 def account(self):
  self.calls.append('account')
  if self.options.get('authAfterAck') and 'TimeZoneChange' in self.calls:raise RpcError(self.options['authAfterAck'])
  if self.options.get('readFails') and 'TimeZoneChange' in self.calls:raise TimeoutError('fixture')
  self._initial=self.initial();return dict(allyCode=str(self.code),serverTime=self.now,name='Fixture')
 def rpc(self,service,method,payload=b''):
  self.calls.append(method)
  if method=='GetMetadata':return {10:[reset.CATALOGUE['version'].encode()]}
  if method=='TimeZoneChange':
   wire=decode(payload);assert set(wire)=={1};self.request=reset.unzigzag(first(wire,1))
   if self.options.get('reject'):raise RpcError(5)
   if not self.options.get('unchanged'):
    self.offset=self.request;self.changes-=1;self.crystals-=self.options.get('debit',0)
    if 'afterExpiry' in self.options:self.expiry=self.options['afterExpiry']
   if self.options.get('timeout'):raise TimeoutError('fixture')
   if self.options.get('cancel'):
    from job_control import JobCancelled
    raise JobCancelled('fixture')
   return {}
  raise AssertionError('Unexpected native RPC '+method)

class DailyResetTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'preferences.json'
  self.patch=patch.object(reset,'STATE_PATH',self.path);self.patch.start();self.session=NativeFixture()
 def tearDown(self):self.patch.stop();self.temp.cleanup()
 def enabled(self,target='20:00'):reset.save_settings(dict(enabled=True,targetTime=target,applyToNewAccounts=True))
 def quote(self,target='20:00',config=CONFIG):
  profile=self.session.account();return reset.quote(self.session._initial,profile,target,config)
 def sync(self,target='20:00'):return reset.sync(self.session,dict(targetTime=target),lambda value:None)[1]
 def test_default_policy_cannot_mutate(self):
  self.assertEqual(reset.settings(),dict(enabled=False,targetTime=None,applyToNewAccounts=True))
  with self.assertRaises(ValueError):self.sync()
  self.assertNotIn('TimeZoneChange',self.session.calls)
 def test_explicit_setting_validation_and_policy_disabled(self):
  for target in ('24:00','8:30','12:99','12:00 UTC',''): 
   with self.assertRaises(ValueError):self.enabled(target)
  with self.assertRaises(ValueError):reset.save_settings(dict(enabled=True,targetTime=None,applyToNewAccounts=True))
  self.enabled();self.assertEqual(reset.settings()['targetTime'],'20:00')
 def test_same_clock_skips_even_equivalent_offset_and_missing_quota(self):
  self.session.offset=840;profile=self.session.account();self.session._initial.pop(60)
  result=reset.quote(self.session._initial,profile,'10:00',None)
  self.assertEqual(result['status'],'already-correct');self.assertNotIn('targetOffsetMinutes',result)
 def test_zero_native_offset_uses_proto_default(self):
  result=self.quote('00:00',None);self.assertEqual(result['status'],'already-correct')
 def test_native_allowlist_and_exclusive_maximum(self):
  self.assertEqual(self.quote()['targetOffsetMinutes'],240)
  self.assertEqual(self.quote('20:01')['status'],'blocked')
  self.session.offset=-720
  self.assertEqual(self.quote('10:00')['targetOffsetMinutes'],-600)
  config=dict(CONFIG,offsets=[-720,720])
  self.assertEqual(self.quote('12:01',config)['status'],'blocked')
 def test_quota_expiration_and_cooldown_fail_closed(self):
  self.session.changes=0;self.assertEqual(self.quote()['status'],'blocked')
  self.session.changes=2;self.session.expiry=NOW*1000;self.assertIn('expired',self.quote()['reason'])
  self.session.expiry=(NOW+10000)*1000;self.session.cooldown=NOW+300
  self.assertEqual(self.quote()['cooldownUntil'],NOW+300);self.assertEqual(self.quote()['status'],'blocked')
 def test_native_default_zero_quota_period_with_positive_allowance_is_ready(self):
  self.session.expiry=0;result=self.quote()
  self.assertEqual(result['status'],'change-ready');self.assertTrue(result['quotaStatusPresent'])
  self.assertEqual(result['changesRemaining'],2);self.assertEqual(result['quotaExpirationMs'],0)
  self.assertTrue(result['quotaExpirationPresent']);self.assertIsNone(result['quotaResetAt'])
  self.assertNotIn('TimeZoneChange',self.session.calls)
 def test_omitted_quota_expiration_matches_native_first_period_admission(self):
  self.session.expiry=None;result=self.quote()
  self.assertEqual(result['status'],'change-ready');self.assertFalse(result['quotaExpirationPresent'])
  self.assertEqual(result['changesRemaining'],2);self.assertIsNone(result['quotaResetAt'])
  self.session.changes=0;self.assertEqual(self.quote()['status'],'blocked')
 def test_first_change_confirms_a_native_period_without_predicting_its_duration(self):
  for before,after in ((None,None),(None,(NOW+30000000)*1000),(0,0),(0,(NOW+30000000)*1000)):
   with self.subTest(before=before,after=after):
    self.session=NativeFixture();self.session.expiry=before;self.session.options['afterExpiry']=after
    self.enabled();result=self.sync()
    self.assertEqual(result['status'],'changed');self.assertEqual(self.session.calls.count('TimeZoneChange'),1)
    self.assertNotIn('pending',reset._stored(str(self.session.code)))
 def test_active_period_cannot_silently_change_during_confirmation(self):
  self.enabled();self.session.options['afterExpiry']=(NOW+40000000)*1000
  self.assertTrue(self.sync()['reconciliationNeeded']);self.assertTrue(self.sync()['reconciliationNeeded'])
  self.assertEqual(self.session.calls.count('TimeZoneChange'),1)
 def test_unstarted_period_lost_response_retains_nullable_pending_without_resend(self):
  self.enabled();self.session.expiry=None;self.session.options.update(timeout=True,afterExpiry=(NOW+30000000)*1000)
  self.assertTrue(self.sync()['reconciliationNeeded']);self.assertIsNone(reset._stored(str(self.session.code))['pending']['quotaResetAt'])
  self.session.options.clear();self.assertEqual(self.sync()['status'],'already-correct')
  self.assertEqual(self.session.calls.count('TimeZoneChange'),1)
 def test_identity_or_missing_reset_refuses(self):
  profile=self.session.account();profile['allyCode']='999888777'
  self.assertEqual(reset.quote(self.session._initial,profile,'20:00',CONFIG)['status'],'blocked')
  profile=self.session.account();self.session._initial.pop(22)
  self.assertEqual(reset.quote(self.session._initial,profile,'20:00',CONFIG)['status'],'blocked')
 def test_signed_rpc_and_fresh_quota_proof(self):
  self.enabled('04:00');result=self.sync('04:00')
  self.assertEqual(self.session.request,-240);self.assertEqual(result['status'],'changed');self.assertTrue(result['changed'])
  self.assertEqual(self.session.changes,1);self.assertEqual(self.session.calls.count('TimeZoneChange'),1)
  self.assertEqual(result['crystalsSpent'],0);self.assertNotIn('pending',reset._stored(str(self.session.code)))
  result=self.sync('04:00');self.assertEqual(result['status'],'already-correct');self.assertEqual(self.session.calls.count('TimeZoneChange'),1)
 def test_preview_never_consumes_quota(self):
  _,result=reset.preview(self.session,dict(targetTime='20:00'),lambda value:None)
  self.assertEqual(result['status'],'change-ready');self.assertTrue(result['readOnly']);self.assertNotIn('TimeZoneChange',self.session.calls)
 def test_already_correct_actions_do_not_even_request_configuration(self):
  self.enabled('00:00')
  _,result=reset.preview(self.session,dict(targetTime='00:00'),lambda value:None)
  self.assertEqual(result['status'],'already-correct');self.assertEqual(self.sync('00:00')['status'],'already-correct')
  self.assertNotIn('GetMetadata',self.session.calls);self.assertNotIn('TimeZoneChange',self.session.calls)
 def test_response_without_saved_change_remains_durably_blocked(self):
  self.enabled();self.session.options['unchanged']=True;first_result=self.sync()
  self.assertTrue(first_result['reconciliationNeeded']);self.assertIn('pending',reset._stored(str(self.session.code)))
  next_session=NativeFixture();self.session=next_session;second_result=self.sync()
  self.assertTrue(second_result['reconciliationNeeded']);self.assertNotIn('TimeZoneChange',next_session.calls)
 def test_lost_response_with_saved_change_is_verified_without_resend(self):
  self.enabled();self.session.options['timeout']=True;self.assertTrue(self.sync()['reconciliationNeeded'])
  self.session.options.clear();result=self.sync()
  self.assertEqual(result['status'],'already-correct');self.assertEqual(self.session.calls.count('TimeZoneChange'),1)
  self.assertNotIn('pending',reset._stored(str(self.session.code)))
 def test_crystal_debit_prevents_claiming_success_and_resending(self):
  self.enabled();self.session.options['debit']=1;self.assertTrue(self.sync()['reconciliationNeeded'])
  self.assertTrue(self.sync()['reconciliationNeeded']);self.assertEqual(self.session.calls.count('TimeZoneChange'),1)
 def awaiting(self,code=4):
  self.enabled();self.session.options['authAfterAck']=code
  return self.sync()
 def renewed(self):
  session=NativeFixture(self.session.offset);session.changes=self.session.changes;session.expiry=self.session.expiry;session.crystals=self.session.crystals;session.now=NOW+1
  return session
 def test_acknowledged_change_followed_by_auth_expiry_requires_relink_without_old_clock(self):
  for code in (4,5):
   self.session=NativeFixture();result=self.awaiting(code)
   self.assertEqual(result['status'],'awaiting-relink');self.assertIn('server accepted',result['reason'])
   self.assertTrue(result['restartGameRequired']);self.assertTrue(result['reconciliationNeeded']);self.assertFalse(result['changed'])
   self.assertIsNone(result['currentTime']);self.assertIsNone(result['changesRemaining'])
   pending=reset._stored(str(self.session.code))['pending'];self.assertTrue(pending['acknowledged']);self.assertTrue(pending['awaitingRelink'])
   self.assertEqual(self.session.calls.count('TimeZoneChange'),1)
   reset._record(str(self.session.code),pending=None)
 def test_read_only_preview_confirms_pending_after_relink_even_when_policy_disabled(self):
  self.awaiting();renewed=self.renewed();reset.save_settings(dict(enabled=False,targetTime='04:00',applyToNewAccounts=False))
  _,result=reset.preview(renewed,dict(targetTime='20:00'),lambda value:None)
  self.assertEqual(result['status'],'already-correct');self.assertTrue(result['verifiedAfterRelink']);self.assertFalse(result['changed'])
  self.assertEqual(result['changesRemaining'],1);self.assertTrue(result['readOnly']);self.assertNotIn('TimeZoneChange',renewed.calls)
  self.assertNotIn('pending',reset._stored(str(renewed.code)))
 def test_relinked_mismatched_quota_stays_pending_and_does_not_resend(self):
  self.awaiting();renewed=self.renewed();renewed.changes=2
  _,result=reset.preview(renewed,dict(targetTime='20:00'),lambda value:None)
  self.assertEqual(result['status'],'blocked');self.assertTrue(result['reconciliationNeeded']);self.assertIn('pending',reset._stored(str(renewed.code)))
  self.assertNotIn('TimeZoneChange',renewed.calls)
 def test_existing_account_on_connect_is_verification_only_after_policy_target_changes(self):
  self.awaiting();renewed=self.renewed();self.enabled('04:00');profile=renewed.account()
  profile=reset.on_connect(renewed,profile,newly_linked=False)
  self.assertTrue(profile['dailyResetAlignment']['verifiedAfterRelink']);self.assertNotIn('TimeZoneChange',renewed.calls)
  self.assertNotIn('pending',reset._stored(str(renewed.code)))
 def test_sync_with_old_pending_verifies_only_even_if_new_target_differs(self):
  self.awaiting();renewed=self.renewed();self.enabled('04:00')
  _,result=reset.sync(renewed,dict(targetTime='04:00'),lambda value:None)
  self.assertTrue(result['verifiedAfterRelink']);self.assertEqual(result['targetTime'],'20:00');self.assertNotIn('TimeZoneChange',renewed.calls)
 def test_pending_public_projection_preserves_auth_failure_without_exposing_proof(self):
  self.awaiting();code=str(self.session.code)
  # Legacy requests have no durable acknowledgement marker. Do not infer one.
  pending=reset._stored(code)['pending'];pending.pop('acknowledged');pending.pop('awaitingRelink');reset._record(code,pending=pending)
  server=types.SimpleNamespace(state={'busy':False,'multiRun':{'path':'/api/action/dailyReset.preview','running':False,'accounts':[
    {'allyCode':code,'name':'Fixture','error':'The saved game session is inactive; link the running game before continuing'},
    {'allyCode':'222333444','name':'Other','error':'Account could not be loaded'}]}},lock=threading.RLock(),saved_accounts=lambda:[dict(allyCode=code,name='Fixture')])
  public=reset._public(server);pending_row=public['pendingAccounts'][0]['result'];auth=public['job']['accounts'][0]['result'];other=public['job']['accounts'][1]['result']
  self.assertEqual(pending_row['status'],'verification-required');self.assertEqual(auth['status'],'awaiting-relink')
  self.assertIn('unconfirmed',auth['reason']);self.assertNotIn('accepted',auth['reason']);self.assertIsNone(auth['currentTime']);self.assertIsNone(auth['changesRemaining'])
  self.assertEqual(other['error'],'Account could not be loaded');self.assertEqual(other['targetTime'],'20:00')
  serialized=json.dumps(public)
  for private in ('crystalsBefore','beforeOffset','targetOffset','clockBase','sentAt','acknowledged'):self.assertNotIn(private,serialized)
 def connect_pending(self,*,native=False,mismatch=False,newly_linked=False):
  from connection import connect_account
  self.awaiting();renewed=self.renewed();renewed.active=lambda:True
  if mismatch:renewed.changes=2
  self.enabled('04:00');record={'endpoint':'https://sw-live.cgswprod.com/rpc'};order=[]
  class Store:
   def list_accounts(self):return [] if newly_linked else [dict(allyCode=str(renewed.code),name='Fixture')]
   def load(self,code=None):return record
   def save(self,*args):pass
  class Reader:
   def sessions(self):return [record],0
   def close(self):pass
  original=reset._proof
  def proof(*args):order.append('verify');return original(*args)
  def tutorial(session,profile,**kwargs):order.append('tutorial');return session.account()
  with patch.object(reset,'_proof',side_effect=proof),patch('tutorials.on_connect',side_effect=tutorial):
   _,profile=connect_account(force_native=native,saved_only=not native,account_id=None if native else str(renewed.code),store=Store(),session_factory=lambda record:renewed,reader_factory=Reader)
  return renewed,profile,order
 def test_saved_connection_verifies_pending_before_tutorial_actions(self):
  renewed,profile,order=self.connect_pending()
  self.assertEqual(order,['verify','tutorial']);self.assertTrue(profile['dailyResetAlignment']['verifiedAfterRelink']);self.assertNotIn('TimeZoneChange',renewed.calls)
 def test_native_relink_keeps_verified_marker_across_tutorial_profile_replacement(self):
  renewed,profile,order=self.connect_pending(native=True,newly_linked=True)
  self.assertEqual(order,['verify','tutorial']);self.assertTrue(profile['dailyResetAlignment']['verifiedAfterRelink'])
  self.assertEqual(profile['dailyResetAlignment']['targetTime'],'20:00');self.assertNotIn('TimeZoneChange',renewed.calls)
 def test_unmatched_pending_blocks_tutorial_mutations_on_both_connection_paths(self):
  for native in (False,True):
   self.session=NativeFixture();reset._record(str(self.session.code),pending=None)
   renewed,profile,order=self.connect_pending(native=native,mismatch=True)
   self.assertEqual(order,['verify']);self.assertEqual(profile['dailyResetAlignment']['status'],'blocked')
   self.assertTrue(profile['dailyResetAlignment']['reconciliationNeeded']);self.assertNotIn('TimeZoneChange',renewed.calls)
 def test_public_projection_preserves_a_fresh_exact_proof_mismatch(self):
  self.awaiting();code=str(self.session.code);renewed=self.renewed();renewed.changes=2
  _,result=reset.preview(renewed,dict(targetTime='20:00'),lambda value:None)
  server=types.SimpleNamespace(state={'multiRun':{'path':'/api/action/dailyReset.preview','accounts':[dict(allyCode=code,result=result)]}},lock=threading.RLock(),saved_accounts=lambda:[])
  projected=reset._public(server)['job']['accounts'][0]['result']
  self.assertEqual(projected['status'],'blocked');self.assertIn('exact earlier',projected['reason'])
 def test_definite_refusal_is_not_uncertain_and_later_run_may_retry(self):
  self.enabled();self.session.options['reject']=True;result=self.sync()
  self.assertFalse(result['reconciliationNeeded']);self.assertEqual(result['responseCode'],5);self.assertNotIn('pending',reset._stored(str(self.session.code)))
  self.session.options.clear();self.assertEqual(self.sync()['status'],'changed');self.assertEqual(self.session.calls.count('TimeZoneChange'),2)
 def test_cancel_retains_pending_and_does_not_swallow_cancellation(self):
  from job_control import JobCancelled
  self.enabled();self.session.options['cancel']=True
  with self.assertRaises(JobCancelled):self.sync()
  self.assertIn('pending',reset._stored(str(self.session.code)))
 def test_missing_current_config_is_blocked_except_already_correct(self):
  self.enabled()
  with patch.object(reset,'runtime_config',side_effect=ValueError('fixture')):self.assertEqual(self.sync()['status'],'blocked')
  self.assertNotIn('TimeZoneChange',self.session.calls)
 def test_only_newly_linked_accounts_inherit_enabled_policy(self):
  self.enabled();profile=self.session.account();reset.on_connect(self.session,profile,newly_linked=False)
  self.assertNotIn('TimeZoneChange',self.session.calls)
  result=reset.on_connect(self.session,profile,newly_linked=True)
  self.assertEqual(result['dailyResetAlignment']['status'],'changed')
 def test_no_new_account_changes_before_user_enable_or_when_opted_out(self):
  profile=self.session.account();reset.on_connect(self.session,profile,newly_linked=True)
  reset.save_settings(dict(enabled=True,targetTime='20:00',applyToNewAccounts=False));reset.on_connect(self.session,profile,newly_linked=True)
  self.assertNotIn('TimeZoneChange',self.session.calls)
 def test_new_account_alignment_preserves_completed_tutorial_display_metadata(self):
  self.enabled();profile=self.session.account();profile.update(tutorials={'automatic':True},tutorialCompletion={'requests':1})
  result=reset.on_connect(self.session,profile,newly_linked=True)
  self.assertEqual(result['tutorials'],{'automatic':True});self.assertEqual(result['tutorialCompletion'],{'requests':1})
  self.assertEqual(result['dailyResetAlignment']['status'],'changed')
 def test_current_data_version_qualifies_retained_config_without_data_fetch(self):
  self.assertEqual(reset.runtime_config(self.session),CONFIG)
  self.assertEqual(self.session.calls,['GetMetadata']);reset.runtime_config(self.session)
  self.assertEqual(self.session.calls,['GetMetadata'])
 def test_changed_metadata_fetches_exact_bit_and_validates_current_config(self):
  calls=[]
  config=field(1,2)+field(4,24)+field(5,field(1,reset.zigzag(-240)))+field(6,'TIME_ZONE_CHANGE_COOLDOWN')
  def rpc(service,method,payload=b''):
   calls.append((method,decode(payload)))
   if method=='GetMetadata':return {10:[b'0.41.1:NewNativeVersionHash123456789']}
   return {51:[config]}
  self.session.rpc=rpc;value=reset.runtime_config(self.session)
  self.assertEqual(value['offsets'],[-240]);self.assertEqual(first(calls[1][1],5),131072)
 def test_settings_http_read_and_config_post_never_game_io(self):
  class Handler:
   def __init__(self,method='GET',body=None):
    self.path='/api/daily-reset/settings';self.headers={'Origin':'http://127.0.0.1:5185','X-Companion-Nonce':'fixture'};self.rfile=io.BytesIO(json.dumps(body or {}).encode());self.headers['Content-Length']=str(len(self.rfile.getvalue()));self.response=None
   def do_GET(self):raise AssertionError('wrong route')
   def do_POST(self):raise AssertionError('wrong route')
   def allowed(self):return True
   def reply(self,value,code=200):self.response=(value,code)
  main=types.SimpleNamespace(PORT=5185,Handler=Handler,NONCE='fixture',state={'busy':True,'multiRun':{'path':'/api/action/dailyReset.preview','running':False,'accounts':[{'allyCode':'111222333','name':'Fixture','result':{'status':'already-correct','secret':'omit','profile':{'roster':['omit']}}}]}},lock=threading.RLock(),saved_accounts=lambda:[{'allyCode':'111222333','name':'Fixture','private':'omit'}])
  with patch.dict(sys.modules,{'__main__':main}):reset.install();reset.install()
  read=Handler();read.do_GET();data,status=read.response
  self.assertEqual(status,200);self.assertTrue(data['busy']);self.assertEqual(data['accounts'],[{'allyCode':'111222333','name':'Fixture'}])
  self.assertEqual(data['job']['accounts'][0]['result'],{'status':'already-correct'})
  post=Handler('POST',dict(enabled=True,targetTime='20:00',applyToNewAccounts=True));post.do_POST()
  self.assertEqual(post.response[1],200);self.assertEqual(reset.settings()['targetTime'],'20:00');self.assertEqual(self.session.calls,[])

 def test_settings_route_reinstalls_after_another_feature_upgrades_its_handler(self):
  class Handler:
   def __init__(self,path='/api/daily-reset/settings'):
    self.path=path;self.headers={};self.response=None
   def allowed(self):return True
   def reply(self,value,code=200):self.response=(value,code)
   def do_GET(self):self.reply({'other':True})
   def do_POST(self):self.reply({'other':True})
  main=types.SimpleNamespace(PORT=5185,Handler=Handler,NONCE='fixture',state={'busy':False},lock=threading.RLock(),saved_accounts=lambda:[])
  with patch.dict(sys.modules,{'__main__':main}):
   reset.install();self.assertTrue(Handler._daily_reset_sync_installed)
   def upgraded(self):self.reply({'upgraded':True})
   Handler.do_GET=upgraded;Handler.do_POST=upgraded
   reset.install();installed=Handler.do_GET;reset.install()
   self.assertIs(Handler.do_GET,installed)
  read=Handler();read.do_GET();self.assertEqual(read.response[1],200);self.assertIn('settings',read.response[0])
  other=Handler('/another-route');other.do_GET();self.assertEqual(other.response,({'upgraded':True},200))

if __name__=='__main__':unittest.main()
