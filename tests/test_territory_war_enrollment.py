import copy,sys,unittest
from contextlib import ExitStack
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text,RpcError
import territory_war_enrollment as tw
from snapshot_native_fixture import NativeFixture,NOW as NATIVE_NOW
import actions,smart,smart_snapshot as local,account_updates

NOW=1000;MAP='event:instance';PLAYER='player'
def status(joined=False,eligible=True,round=0,end=1100):return field(1,MAP)+field(2,'tw01A')+field(3,round)+field(4,end)+(field(11,field(1,PLAYER)+field(2,NOW)+field(3,int(eligible))) if joined else b'')
def events(joined=False,unlocked=True,deadline=1100):return {1:[field(1,'event')+field(7,8)+field(12,2 if unlocked else 1)+field(10,field(1,'instance')+field(2,deadline+82860)+field(3,deadline+82860+86400)+field(14,int(joined)))]}

class Fixture:
 def __init__(self):self.server_time=NOW;self.calls=[];self.joined=False;self.options={};self._initial={1:[PLAYER.encode()],40:[field(1,field(1,'guild'))]}
 def account(self):return dict(serverTime=NOW,level=self.options.get('level',85))
 def rpc(self,service,method,payload=b''):
  self.calls.append((service,method,payload))
  if method=='GetEvents':return events(self.joined,self.options.get('unlocked',True),self.options.get('end',1100))
  if method=='GetTerritoryMapStatuses':
   assert first(decode(payload),1)==8
   return {3:[status(self.joined and not self.options.get('missingProof'),round=self.options.get('round',0),end=self.options.get('end',1100))]}
  if method=='JoinTerritoryEvent':
   assert text(decode(payload),1)==MAP and first(decode(payload),5)==8
   if self.options.get('timeout'):raise TimeoutError('Fixture only')
   if self.options.get('reject'):
    error=RpcError(9);error.rpc_service=service;error.rpc_method=method;raise error
   self.joined=True;return {2:[status(True)]}
  raise AssertionError(method)

class EnrollmentTests(unittest.TestCase):
 def test_one_native_join_then_fresh_own_participant_proof_without_snapshot_refresh(self):
  session=Fixture();profile,result=tw.run(session,{})
  self.assertIsNone(result['error']);self.assertEqual([m for _,m,_ in session.calls],['GetEvents','GetTerritoryMapStatuses','JoinTerritoryEvent','GetTerritoryMapStatuses']);self.assertEqual(result['results'][0]['status'],'joined');self.assertTrue(result['results'][0]['eligible']);self.assertEqual(text(decode(session._initial[52][0]),1),MAP);self.assertEqual(text(decode(decode(session._initial[40][0])[11][0]),1),MAP)
 def test_already_joined_locked_closed_and_no_guild_never_submit_join(self):
  for option in ('joined','locked','round','deadline','guild','level','starter'):
   with self.subTest(option=option):
    session=Fixture()
    if option=='joined':session.joined=True
    elif option=='locked':session.options['unlocked']=False
    elif option=='round':session.options['round']=1
    elif option=='deadline':session.options['end']=NOW-1
    elif option=='level':session.options['level']=64
    elif option=='starter':session._initial[40]=[field(1,field(1,'guild')+field(21,'starter'))]
    else:session._initial.pop(40)
    _,result=tw.run(session,{});self.assertIsNone(result['error']);self.assertNotIn('JoinTerritoryEvent',[m for _,m,_ in session.calls])
 def test_uncertain_rejected_and_missing_proof_never_replay_join(self):
  for option in ('timeout','missingProof'):
   with self.subTest(option=option):
    session=Fixture();session.options[option]=True;_,result=tw.run(session,{});self.assertTrue(result['error']);self.assertEqual([m for _,m,_ in session.calls].count('JoinTerritoryEvent'),1)
  session=Fixture();session.options['reject']=True;_,result=tw.run(session,{});self.assertIsNone(result['error']);self.assertEqual(result['results'][0]['status'],'blocked');self.assertEqual([m for _,m,_ in session.calls].count('JoinTerritoryEvent'),1)
 def test_payload_and_ambiguous_target_rejected(self):
  self.assertRaises(ValueError,tw.run,Fixture(),{'mapId':'override'})
  raw=status();self.assertRaises(ValueError,tw.candidates,events(),{3:[raw,raw]},PLAYER,NOW)
 def test_exact_native_deadline_ignores_round_end_and_instance_joined_alone(self):
  for deadline,available in [(NOW-1,False),(NOW,True),(NOW+1,True)]:
   row=tw.candidates(events(True,deadline=deadline),{3:[status(end=1)]},PLAYER,NOW)[0];self.assertEqual(row['available'],available);self.assertFalse(row['joined'])
  with_away=status()+field(7,field(1,field(1,'enemy')));self.assertFalse(tw.candidates(events(),{3:[with_away]},PLAYER,NOW)[0]['available'])
 def test_own_participation_does_not_invent_eligibility(self):
  self.assertEqual(tw.participation(decode(status(True,False)),PLAYER)['eligible'],False)
  self.assertEqual(tw.participation(decode(field(10,PLAYER)),PLAYER),dict(joined=True,eligible=None,joinedAt=None))
 def test_native_level65_is_admitted_and_repeated_invocation_does_not_join_again(self):
  session=Fixture();session.options['level']=65;_,result=tw.run(session,{});self.assertEqual(result['results'][0]['status'],'joined');_,again=tw.run(session,{});self.assertEqual(again['results'][0]['status'],'already joined');self.assertEqual([m for _,m,_ in session.calls].count('JoinTerritoryEvent'),1)
 def test_rejection_policy_is_explicit_native_tw_only(self):
  pair=('TerritoryRpc','JoinTerritoryEvent');valid=field(1,MAP)+field(5,8);failure=RpcError(9);failure.rpc_service=pair[0];failure.rpc_method=pair[1]
  self.assertTrue(account_updates.rejected_free_tw_join(pair,valid,failure))
  for payload in [field(1,MAP),field(1,MAP)+field(5,9),valid+field(6,1),valid+field(5,8),field(1,'')+field(5,8),field(1,MAP)+field(5,'8'),b'\x80']:
   self.assertFalse(account_updates.rejected_free_tw_join(pair,payload,failure))
  self.assertFalse(account_updates.rejected_free_tw_join(('UnitRpc','SlotEquipment'),valid,failure));self.assertFalse(account_updates.rejected_free_tw_join(pair,valid,RpcError(9)));failure.rpc_method='OtherMethod';self.assertFalse(account_updates.rejected_free_tw_join(pair,valid,failure))


class NativeTWFixture(NativeFixture):
 def __init__(self):super().__init__();self.joined=False
 def initial(self):
  initial=super().initial();initial[1]=[PLAYER.encode()];initial[40]=[field(1,field(1,'guild'))+field(2,field(1,PLAYER)+field(3,self.level)+field(4,2))];initial[52]=[status(self.joined,end=NATIVE_NOW+100)];return initial
 def rpc(self,service,method,payload=b''):
  if method not in ('GetEvents','GetTerritoryMapStatuses','JoinTerritoryEvent','SlotEquipment'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  if method=='GetEvents':return {} if self.options.get('noEvents') else events(self.joined,deadline=NATIVE_NOW+(-1 if self.options.get('closed') else 100))
  if method=='GetTerritoryMapStatuses':
   if self.options.get('noMap'):
    error=RpcError(9);error.rpc_service=service;error.rpc_method=method;raise error
   return {3:[status(self.joined,end=NATIVE_NOW+100)]}
  if method=='SlotEquipment' or self.options.get('reject'):
   error=RpcError(9);error.rpc_service=service;error.rpc_method=method;raise error
  self.joined=True;return {2:[status(True,end=NATIVE_NOW+100)]}


class SmartEnrollmentTests(unittest.TestCase):
 def run_smart(self,session,steps=None):
  with ExitStack() as stack:
   for owner,name in [(account_updates,'publish'),(account_updates,'publish_projection')]:stack.enter_context(patch.object(owner,name))
   stack.enter_context(patch.object(account_updates,'operation_scope',return_value='tw-start-end-fixture'))
   def daily(*args,**kwargs):session.calls.append('DAILY');return session.account(),[]
   for name in ['run_resource_dailies','run_challenge_dailies','run_arena_daily','run_coliseum_daily','run_galactic_war_daily']:stack.enter_context(patch.object(smart.activities,name,side_effect=daily))
   stack.enter_context(patch.object(smart.free_rewards,'claim_all_free',side_effect=lambda *args,**kwargs:(session.account(),dict(results=[],error=None))))
   stack.enter_context(patch.object(smart.territory,'auto_deploy_tb',side_effect=lambda *args,**kwargs:(session.account(),dict(results=[],error=None))))
   return smart.run(session,dict(steps=steps or ['tb','dailies'],autoResources=False,crystalLimit=0),lambda _:None)
 def test_open_signup_precedes_dailies_and_uses_exactly_two_account_snapshots(self):
  session=NativeTWFixture();_,result=self.run_smart(session);self.assertIsNone(result['error'],result);self.assertEqual(session.calls.count('GetInitialData'),2);self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertEqual(result['snapshotStats']['fallbacks'],0);self.assertEqual(session.calls.count('JoinTerritoryEvent'),1);self.assertLess(session.calls.index('JoinTerritoryEvent'),session.calls.index('DAILY'));self.assertTrue(result['details']['Territory War signup']['results'][0]['eligible'])
 def test_closed_already_joined_and_level_locked_accounts_keep_dailies_and_two_snapshots(self):
  for mode in ['closed','joined','level','noEvents','noMap']:
   with self.subTest(mode=mode):
    session=NativeTWFixture()
    if mode=='closed':session.options['closed']=True
    elif mode=='joined':session.joined=True
    elif mode in ('noEvents','noMap'):session.options[mode]=True
    else:session.level=64
    _,result=self.run_smart(session);self.assertIsNone(result['error'],result);self.assertEqual(session.calls.count('GetInitialData'),2);self.assertNotIn('JoinTerritoryEvent',session.calls);self.assertIn('DAILY',session.calls)
    if mode=='level':self.assertNotIn('GetEvents',session.calls);self.assertNotIn('GetTerritoryMapStatuses',session.calls)
    if mode=='noEvents':self.assertNotIn('GetTerritoryMapStatuses',session.calls)
 def test_definite_free_tw_code9_keeps_projection_valid_and_continues_dailies(self):
  session=NativeTWFixture();session.options['reject']=True;_,result=self.run_smart(session);self.assertIsNone(result['error'],result);self.assertEqual(result['snapshotStats']['fallbacks'],0);self.assertEqual(session.calls.count('GetInitialData'),2);self.assertEqual(session.calls.count('JoinTerritoryEvent'),1);self.assertIn('DAILY',session.calls);self.assertEqual(result['details']['Territory War signup']['results'][0]['status'],'blocked')
 def test_unselected_guild_option_does_not_query_or_join_tw(self):
  session=NativeTWFixture();_,result=self.run_smart(session,['dailies']);self.assertIsNone(result['error']);self.assertNotIn('Territory War signup',result['details']);self.assertNotIn('GetEvents',session.calls);self.assertNotIn('GetTerritoryMapStatuses',session.calls);self.assertEqual(session.calls.count('GetInitialData'),2)
 def test_fresh_read_status_commits_the_same_raw_and_public_smart_projection(self):
  session=NativeTWFixture();session._initial=session.initial();snapshot=local.LocalSnapshot(session,end_only=True);snapshot.observe(__import__('protocol').profile_from_initial(session,session._initial));session._smart_snapshot=snapshot
  with patch.object(account_updates,'publish_projection'):profile=tw._store_statuses(session,[status(True,end=NATIVE_NOW+100)+field(13,1)])
  self.assertIs(snapshot.initial,session._initial);self.assertIs(snapshot.profile,profile);self.assertEqual(first(decode(snapshot.initial[52][0]),13),1);self.assertEqual(profile['snapshotSource'],'action-updates');self.assertEqual(session.calls,[])
 def test_other_code9_mutations_still_invalidate_the_projection(self):
  for pair,payload in [(('UnitRpc','SlotEquipment'),field(1,'unit')),(('TerritoryRpc','JoinTerritoryEvent'),field(1,MAP)+field(5,9))]:
   with self.subTest(pair=pair):
    session=NativeTWFixture();session.options['reject']=True
    @local.tracked(end_only=True)
    def run(session):
     profile=session.account()
     try:session.rpc(*pair,payload)
     except RpcError:pass
     return session.account(),dict(error=None)
    with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='tw-rejection-policy'):_,result=run(session)
    self.assertTrue(result['error']);self.assertIn('server response code9',result['snapshotIssue'].replace('code 9','code9'));self.assertEqual(session.calls.count('GetInitialData'),2)

if __name__=='__main__':unittest.main()
