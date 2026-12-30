"""Native calendar loaned-Era-level credits; no real game requests."""
import copy,unittest
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture,NOW
from protocol import decode,field,first,profile_from_initial,text
import smart_snapshot as local,smart,account_updates,free_rewards,activities
import smart_calendar_updates


def era_status(level=3):
 return field(1,'ERA11_ROGUEONE')+field(2,field(1,field(1,'boss')+field(2,4)))+field(3,field(1,'OWNED')+field(2,6))+field(4,7)+field(5,level)+field(7,41)+field(8,field(1,'LOANED')+field(2,9))

def reward_delta(levels,currency=0):
 if type(levels) is int and levels<0:levels&=2**64-1
 return field(1,field(38,levels)+(field(1,field(1,1)+field(2,currency)) if currency else b''))

class CalendarFixture(NativeFixture):
 def __init__(self):super().__init__();self.calendar_claimed=False;self.loaned_level=3;self.credits=0
 def initial(self):
  initial=super().initial();initial[84]=[era_status(self.loaned_level)];initial[5][0]+=field(9,field(1,1)+field(2,self.credits));initial[20]=[field(9,'fixture-calendar')+field(7,b'')+field(8,int(self.calendar_claimed))+(field(6,NOW) if self.calendar_claimed else b'')];return initial
 def rpc(self,service,method,payload=b''):
  if (service,method)!=('PlayerRpc','ClaimDailyReward'):return super().rpc(service,method,payload)
  if self.calendar_claimed:raise AssertionError('A consumed calendar reward must not be retried')
  self.calls.append(method);self._last_rpc_updates=[];self.calendar_claimed=True;self.loaned_level+=4;self.credits+=30
  return {1:[reward_delta(bytes([1,2]),25)],3:[reward_delta(1,5)]}

class CalendarUnlockFixture(NativeFixture):
 identity='lueli_calendar_rogue_one'
 def __init__(self):
  super().__init__();self.activated=False;self.calendar_claimed=False;self.loaned_level=0;self.level=44
 def update(self):
  return field(1,self.identity)+field(2,NOW*1000)+field(4,0)+field(6,int(self.calendar_claimed))+(field(5,NOW*1000) if self.calendar_claimed else b'')
 def initial(self):
  initial=super().initial();initial[84]=[era_status(self.loaned_level)]
  initial[5][0]+=field(1,field(1,'owned-edrio')+field(2,'EDRIOTWOTUBES:THREE_STAR')+field(8,3))
  gate=field(1,1)+field(2,field(1,112)+field(2,self.identity)+field(3,1)+field(5,1))+field(2,field(1,44)+field(2,'EDRIOTWOTUBES:THREE_STAR')+field(3,1)+field(6,99))+field(2,field(1,20)+field(3,20))
  initial[18]=[field(1,field(1,self.identity)+field(2,field(1,13))+field(7,1)+field(31,gate))]
  if self.activated:
   initial[20]=[local.encode(smart_calendar_updates.create(decode(self.update())))]
   initial[19]=[field(1,field(1,self.identity)+field(2,1))]
   initial[31]=[field(1,'STORE:'+self.identity+':FREE')+field(2,NOW+86400)]
  return initial
 def rpc(self,service,method,payload=b''):
  if method not in ('BuyItem','ClaimDailyReward'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  if method=='BuyItem':
   if self.activated:raise AssertionError('Calendar purchase repeated')
   self.activated=True
   return {1:[field(1,field(26,self.update()))]}
  if not self.activated or self.calendar_claimed:raise AssertionError('Calendar claim has no ready reward')
  self.calendar_claimed=True;self.loaned_level=5
  return {1:[reward_delta(5)+field(1,field(26,self.update()))]}


class LoanedEraRewardTests(unittest.TestCase):
 def test_smart_era_only_activates_and_claims_calendar_before_combat_in_two_snapshots(self):
  session=CalendarUnlockFixture();seen=[]
  def arena(client,*args,**kwargs):
   seen.append(first(decode(client._initial[84][0]),5))
   return local.account_snapshot(client),dict(results=[],battles=0,error=None,crystalsSpent=0)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='loaned-era-unlock'),patch.dict(free_rewards.CATALOGUE,{'energy':[]}),patch.object(smart.coliseum,'run',side_effect=arena),patch.object(smart.era_arena,'run',side_effect=arena):
   _,result=smart.run(session,dict(steps=['coliseum','eraArena'],crystalLimit=0,autoUpgrades=False,autoResources=False),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(seen,[5,5])
  self.assertEqual(session.calls,['GetInitialData','BuyItem','ClaimDailyReward','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertEqual(result['details']['Loaned Era calendar rewards']['claimed'],2)
 def snapshot(self,initial=None):
  session=NativeFixture();session._initial=copy.deepcopy(initial or session.initial());session._last_rpc_updates=[];snapshot=local.LocalSnapshot(session,end_only=True);snapshot.observe(profile_from_initial(session,session._initial));return session,snapshot
 def apply(self,snapshot,response):
  snapshot.apply('PlayerRpc','ClaimDailyReward',field(2,'fixture-calendar'),response);self.assertTrue(snapshot.valid,snapshot.stop_reason);self.assertEqual(snapshot.stats['fallbacks'],0);self.assertEqual(snapshot.session.calls,[])
 def test_packed_and_unpacked_calendar_and_level_up_credits_update_only_loaned_era_level(self):
  initial=NativeFixture().initial();initial[84]=[era_status()];session,snapshot=self.snapshot(initial);before=decode(initial[84][0])
  self.apply(snapshot,{1:[reward_delta(bytes([1,2]),25)],3:[reward_delta(1,5)]})
  after=decode(session._initial[84][0]);self.assertEqual(first(after,5),7);self.assertEqual({k:v for k,v in after.items() if k!=5},{k:v for k,v in before.items() if k!=5});self.assertEqual(next(c['quantity'] for c in snapshot.profile['currencies'] if c['type']==1),30)
 def test_absolute_native_era_push_takes_precedence_over_receipt_projection(self):
  initial=NativeFixture().initial();initial[84]=[era_status()];session,snapshot=self.snapshot(initial);session._last_rpc_updates=[field(2,19)+field(3,field(1,'ERA11_ROGUEONE')+field(5,8))]
  self.apply(snapshot,{1:[reward_delta(2)]});self.assertEqual(first(decode(session._initial[84][0]),5),8);self.assertEqual(first(decode(session._initial[84][0]),7),41)
 def test_smart_daily_first_continues_after_calendar_with_two_snapshots_and_no_retry(self):
  session=CalendarFixture()
  with patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='loaned-era-calendar'),patch.dict(free_rewards.CATALOGUE,{'energy':[]}),patch.object(smart.activities,'run_resource_dailies',wraps=smart.activities.run_resource_dailies) as continued:
   profile,result=smart.run(session,dict(steps=['dailies'],crystalLimit=0,autoUpgrades=False,autoResources=False,autoFarming=False),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls.count('ClaimDailyReward'),1);self.assertEqual(session.calls.count('GetInitialData'),2);self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertEqual(result['snapshotStats']['fallbacks'],0);self.assertEqual(first(decode(session._initial[84][0]),5),7);self.assertEqual(next(c['quantity'] for c in profile['currencies'] if c['type']==1),30);continued.assert_called_once()
 def test_native_upper_cap_and_signed_values_have_no_invented_lower_clamp(self):
  for before,amount,expected in [(133,5,135),(135,100,135),(140,0,135),(3,-5,-2)]:
   with self.subTest(before=before,amount=amount):
    initial=NativeFixture().initial();initial[84]=[era_status(before)];session,snapshot=self.snapshot(initial);self.apply(snapshot,{1:[reward_delta(amount)]});self.assertEqual(local.repeated_int32(decode(session._initial[84][0])[5]),[expected])
 def test_native_start_is_inclusive_end_is_exclusive_and_missing_status_is_a_noop(self):
  definition=local.LOANED_ERA_LEVELS['ERA11_ROGUEONE'];start=definition['startTimeMs']/1000;end=definition['endTimeMs']/1000
  for now,expected in [(start-1,3),(start,5),(end-1,5),(end,3)]:
   with self.subTest(now=now):
    initial=NativeFixture().initial();initial[84]=[era_status()];session,snapshot=self.snapshot(initial);session.server_time=now;self.apply(snapshot,{1:[reward_delta(2)]});self.assertEqual(first(decode(session._initial[84][0]),5),expected)
  for raw in (None,b''):
   initial=NativeFixture().initial()
   if raw is not None:initial[84]=[raw]
   session,snapshot=self.snapshot(initial);self.apply(snapshot,{1:[reward_delta(2)]});self.assertEqual(session._initial.get(84),initial.get(84))
 def test_debit_field_does_not_remove_levels_and_zero_length_packed_credit_is_noop(self):
  initial=NativeFixture().initial();initial[84]=[era_status(140)];session,snapshot=self.snapshot(initial)
  self.apply(snapshot,{1:[field(2,field(38,5))]});self.assertEqual(session._initial[84],initial[84])
  self.apply(snapshot,{1:[reward_delta(b'')]});self.assertEqual(session._initial[84],initial[84])
 def test_malformed_unknown_or_overflowing_active_credit_is_atomic_and_blocks_later_actions(self):
  cases=[(era_status(),b'\x80'),(era_status(),bytes([0xff]*11)),(field(1,'unknown-era')+field(5,3),1),(era_status()+field(5,2),1),(era_status(),2**31-1)]
  for status,amount in cases:
   with self.subTest(status=status,amount=amount):
    initial=NativeFixture().initial();initial[84]=[status];session,snapshot=self.snapshot(initial);before=copy.deepcopy(session._initial);snapshot.apply('PlayerRpc','ClaimDailyReward',b'',{1:[reward_delta(amount,25)]});self.assertFalse(snapshot.valid);self.assertEqual(session._initial,before);self.assertEqual(snapshot.stats['fallbacks'],1);self.assertRaises(local.LocalStateUnavailable,snapshot.before_rpc,'ChallengeRpc','ClaimChallenge')
 def test_final_reconciliation_checks_the_predicted_loaned_level_and_era_identity(self):
  initial=NativeFixture().initial();initial[84]=[era_status()];session,snapshot=self.snapshot(initial);self.apply(snapshot,{1:[reward_delta(2)]});accepted=copy.deepcopy(session._initial);profile=copy.deepcopy(snapshot.profile);snapshot.check(profile)
  session._initial=copy.deepcopy(accepted);session._initial[84]=[era_status(4)]
  with self.assertRaisesRegex(RuntimeError,'era.loanedUnitEraLevel'):snapshot.check(profile)
  self.assertTrue(any(row['domain']=='era' and row['field']=='loanedUnitEraLevel' for row in snapshot.reconciliation_issues));session._initial=accepted;status=decode(accepted[84][0]);status[1]=[b'other-era'];session._initial[84]=[local.encode(status)]
  with self.assertRaisesRegex(RuntimeError,'era.identityMatches'):snapshot.check(profile)
 def test_pinned_era_limits_use_the_existing_native_schedule(self):
  self.assertEqual({key:row['maxLoanedUnitEraLevel'] for key,row in local.LOANED_ERA_LEVELS.items()},{'ERA08_NEWREPUBLIC':135,'ERA09_MYTHS':135,'ERA10_MANDALORIANANDGROGU':75,'ERA11_ROGUEONE':135})
  for key,row in local.LOANED_ERA_LEVELS.items():self.assertEqual((row['startTimeMs'],row['endTimeMs']),(int(activities.ERAS[key]['start']),int(activities.ERAS[key]['end'])))


if __name__=='__main__':unittest.main()
