"""Free raid gates, exact entered-state serialization and saved-score proof."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import guild_raid_battles as raids,smart_snapshot,account_updates,protocol
from protocol import decode,field,first,text
from events import UNITS

KEY=next(k for k,v in raids.DATA['missions'].items() if v['raidId']=='sith_raid' and not v['requirementIds'])
CID,MAP,NODE,DIFF,MISSION=KEY.split(':')
IDENTIFIER=field(1,CID)+field(2,MAP)+field(3,NODE)+field(4,int(DIFF))+field(5,MISSION)
MISSION_META=raids.DATA['missions'][KEY]
NOW=1800000000
BASES=[b for b,m in UNITS.items() if m.get('type')==1 and 'any_obtainable' in m.get('categories',[]) and 'release_era_00_legacy' in m.get('categories',[])][:25]

class Fixture:
 def __init__(self):
  self.score=0;self.attempts=0;self.used=[];self.health=100000;self.calls=[];self.failure=None;self.no_progress=False;self.server_time=NOW;self.update()
 def status(self):
  member=field(1,'player')+field(2,self.score)+field(4,self.attempts)
  return field(1,'sith_raid')+field(2,NOW+86400)+field(10,IDENTIFIER)+field(11,'raid-instance')+field(15,int(self.attempts>0))+field(17,1)+field(19,1)+field(23,member)+b''.join(field(9,field(1,u)+field(5,'0')) for u in self.used)
 def inventory(self):return b''.join(field(1,field(1,b+'-owned')+field(2,b+':SEVEN_STAR')+field(8,7)+field(9,85)+field(19,10)) for b in BASES)
 def initial(self):return {1:[b'player'],5:[self.inventory()],40:[field(1,field(1,'guild')+field(2,'Guild'))+field(4,self.status())]}
 def update(self):self._initial=self.initial()
 def account(self):return dict(allyCode='111222333',level=85,serverTime=NOW,currencies=[dict(type=2,quantity=100)],energy=[],roster=[])
 def packet(self):
  cell=field(1,'actual-boss')+field(2,'RAIDBOSS:SEVEN_STAR')+field(3,0)+field(11,1)
  unitstate=field(1,'actual-boss')+field(5,str(self.health/1000))+field(8,self.health)+field(11,100000)
  definition=field(1,'RAIDBOSS:SEVEN_STAR')+field(62,field(1,'hiddenability_legacy_raidboss_damage_point_conversion'))
  return field(1,123)+field(10,0)+field(4,field(1,field(1,cell))+field(2,unitstate)+field(3,'1'))+field(11,definition)
 def rpc(self,service,method,payload=b''):
  self.calls.append(method);self._last_rpc_updates=[]
  if self.failure==method:raise TimeoutError('unknown outcome')
  if method=='GetGuildRaidStatuses':return {1:[self.status()]}
  if method=='BattleStart':
   request=decode(payload)
   assert text(request,5)=='sith_raid' and text(request,6)=='raid-instance'
   assert first(request,7)==4 and not request.get(8) and not request.get(9)
   self.team=first(decode(payload),4);self.entered=payload;return {1:[self.packet()]}
  if method=='BattleFinish':
   request=decode(payload);assert first(request,7)==4
   earned=decode(first(request,12,b''));assert text(earned,1)=='1'
   state=decode(first(request,2,b''));assert first(state,4)==self.packet()
   if not self.no_progress:
    current=first(decode(state[5][0]),8);assert first(earned,2)==self.health-current
    self.score+=first(earned,2);self.health=current;self.attempts+=1
    self.used.extend(text(decode(r),1) for r in decode(self.team).get(1,[]));self.update()
   return {12:[self.status()]}
  raise AssertionError(method)

class RaidTests(unittest.TestCase):
 def test_native_raid_definition_and_instance_are_both_bound_to_entry(self):
  s=Fixture();_,result=raids.run(s,dict(maxAttempts=1),lambda _:None)
  self.assertIsNone(result['error']);request=decode(s.entered)
  self.assertEqual(text(request,5),'sith_raid');self.assertEqual(text(request,6),'raid-instance')
  self.assertEqual(first(request,1),IDENTIFIER);self.assertNotIn(8,request)
 def test_five_native_free_attempts_leave_saved_scores_and_distinct_used_squads(self):
  s=Fixture();_,result=raids.run(s,dict(maxAttempts=5),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(result['attempts'],5);self.assertGreater(s.score,0)
  self.assertEqual(len(s.used),25);self.assertEqual(len(set(s.used)),25);self.assertEqual(s.calls.count('BattleStart'),5);self.assertEqual(s.calls.count('BattleFinish'),5)
  self.assertTrue(all(r['savedAccountConfirmed'] and r['clientReported'] and not r['combatSimulated'] for r in result['results']));raids.reconcile(s)
  _,again=raids.run(s,dict(maxAttempts=5),lambda _:None);self.assertEqual(again['attempts'],0);self.assertEqual(s.calls.count('BattleStart'),5)
 def test_scan_does_not_enter_or_finish_a_battle(self):
  s=Fixture();before=copy.deepcopy(s._initial);_,result=raids.run(s,dict(scanOnly=True),lambda _:None)
  self.assertEqual(s.calls,['GetGuildRaidStatuses']);self.assertEqual(s._initial,before);self.assertTrue(result['quotes'][0]['available'])
 def test_native_scoped_daily_attempt_cap_prevents_entry_even_if_member_count_is_zero(self):
  s=Fixture();s._initial[33]=[field(1,'PVE:GUILD:RAIDS:NORMAL_DIFF:SITH_RAID:'+MISSION)+field(2,5)+field(4,NOW+1000)+field(5,1)]
  p=raids.plan(s._initial,s.account(),raids.status_rows(s._initial)[0]);self.assertFalse(p['available']);self.assertIn('Daily attempts',p['reason'])
 def test_ended_ineligible_unsupported_or_exhausted_raid_never_enters(self):
  for tag,value in ((17,3),(19,0),(2,NOW-1)):
   s=Fixture();raw=decode(s.status());raw[tag]=[value];row=dict(raids.status_rows(s._initial)[0],raw=raw)
   if tag==17:row['state']=value
   if tag==19:row['eligible']=False
   if tag==2:row['endsAt']=value
   self.assertFalse(raids.plan(s._initial,s.account(),row)['available'])
  s=Fixture();s.used=[b+'-owned' for b in BASES];s.update();_,r=raids.run(s,{},lambda _:None)
  self.assertEqual(r['attempts'],0);self.assertNotIn('BattleStart',s.calls)
 def test_partial_payload_keeps_native_identity_scale_and_omits_requested_score(self):
  s=Fixture();plan=raids.plan(s._initial,s.account(),raids.status_rows(s._initial)[0]);packet=s.packet()
  result=decode(raids.finish_payload(packet,plan['team'],MISSION_META));state=decode(first(result,2));opponent=decode(state[5][0])
  self.assertEqual(text(opponent,1),'actual-boss');self.assertEqual(first(opponent,8),99000);self.assertEqual(text(opponent,5),'99.0');self.assertEqual(first(opponent,11),100000)
  earned=decode(first(result,12));self.assertEqual(text(earned,1),'1');self.assertEqual(first(earned,2),1000)
  self.assertEqual(first(result,3),2);self.assertEqual(len(state[6]),5)
  before=copy.deepcopy(s._initial);self.assertEqual(s._initial,before)
 def test_missing_health_and_substituted_enemy_identity_fail_closed(self):
  s=Fixture();plan=raids.plan(s._initial,s.account(),raids.status_rows(s._initial)[0]);data=decode(s.packet());encounter=decode(data[4][0]);encounter.pop(2);data[4]=[raids.encode(encounter)]
  with self.assertRaises(ValueError):raids.finish_payload(raids.encode(data),plan['team'],MISSION_META)
 def test_unknown_score_source_cannot_declare_raid_points(self):
  s=Fixture();team=raids.plan(s._initial,s.account(),raids.status_rows(s._initial)[0])['team']
  changed=copy.deepcopy(MISSION_META);changed['pointsStructure']['blackboardPointSource'][0]['id']='unsupported'
  with self.assertRaises(ValueError):raids.finish_payload(s.packet(),team,changed)
  data=decode(s.packet());data.pop(11)
  with self.assertRaises(ValueError):raids.finish_payload(raids.encode(data),team,MISSION_META)
 def test_nihilus_protection_is_depleted_before_health_damage_and_adds_no_score(self):
  s=Fixture();team=raids.plan(s._initial,s.account(),raids.status_rows(s._initial)[0])['team']
  data=decode(s.packet());e=decode(data[4][0]);u=decode(e[2][0]);u[9]=[b'100.0'];u[16]=[5000];u[13]=[5000];e[2]=[raids.encode(u)];data[4]=[raids.encode(e)]
  definition=decode(data[11][0]);definition[62]=[field(1,'hiddenability_legacy_raidboss_damage_point_conversion_nihilus')];data[11]=[raids.encode(definition)]
  result=decode(raids.finish_payload(raids.encode(data),team,MISSION_META));state=decode(first(result,2));boss=decode(state[5][0])
  self.assertEqual(text(boss,9),'0');self.assertEqual(first(boss,16),0);self.assertEqual(first(boss,13),5000)
  self.assertEqual(first(decode(first(result,12)),2),1000)
 def test_non_progress_enemies_do_not_add_legacy_raid_points(self):
  s=Fixture();team=raids.plan(s._initial,s.account(),raids.status_rows(s._initial)[0])['team']
  data=decode(s.packet());e=decode(data[4][0]);cells=decode(first(e,1));cells[1].append(field(1,'add')+field(2,'ADD:SEVEN_STAR')+field(11,0));e[1]=[raids.encode(cells)]
  e[2].append(field(1,'add')+field(5,'100')+field(8,20000));data[4]=[raids.encode(e)]
  result=decode(raids.finish_payload(raids.encode(data),team,MISSION_META));self.assertEqual(first(decode(first(result,12)),2),1000)
 def test_native_encounter_and_per_attempt_limits_bound_the_partial_score(self):
  s=Fixture();team=raids.plan(s._initial,s.account(),raids.status_rows(s._initial)[0])['team'];m=copy.deepcopy(MISSION_META);m['maxPointsPerAttempt']=200
  result=decode(raids.finish_payload(s.packet(),team,m));self.assertEqual(first(decode(first(result,12)),2),200)
  m['maxPointsPerAttempt']=0;next(r for r in m['encounters'] if r['encounterId']=='1')['pointsToComplete']='150'
  result=decode(raids.finish_payload(s.packet(),team,m));self.assertEqual(first(decode(first(result,12)),2),149)
 def test_no_saved_score_progress_is_paused_and_not_replayed(self):
  s=Fixture();s.no_progress=True;_,r=raids.run(s,{},lambda _:None)
  self.assertTrue(r['error']);self.assertEqual(s.calls.count('BattleStart'),1);self.assertEqual(s.calls.count('BattleFinish'),1)
  _,r=raids.run(s,{},lambda _:None);self.assertEqual(r['attempts'],0);self.assertIn('automatic retries paused',r['results'][0]['reason']);self.assertEqual(s.calls.count('BattleStart'),1)
 def test_five_attempts_remain_bounded_when_native_legacy_member_count_is_omitted(self):
  class Legacy(Fixture):
   def status(self):
    row=decode(super().status());member=decode(row[23][0]);member.pop(4);row[23]=[raids.encode(member)];return raids.encode(row)
  s=Legacy();_,r=raids.run(s,dict(maxAttempts=2),lambda _:None);self.assertEqual(r['attempts'],2)
  _,r=raids.run(s,dict(maxAttempts=5),lambda _:None);self.assertEqual(r['attempts'],3)
  _,r=raids.run(s,{},lambda _:None);self.assertEqual(r['attempts'],0);self.assertEqual(s.calls.count('BattleStart'),5)
 def test_uncertain_entry_or_finish_persists_a_guard_across_later_runs(self):
  for method in ('BattleStart','BattleFinish'):
   s=Fixture();s.failure=method;_,result=raids.run(s,{},lambda _:None);self.assertTrue(result['spendingUncertain'])
   s.failure=None;_,again=raids.run(s,{},lambda _:None)
   self.assertTrue(again['error']);self.assertEqual(s.calls.count('BattleStart'),1)
 def test_native_finish_for_another_instance_cannot_update_the_snapshot(self):
  s=Fixture();s._raid_battle_context=dict(request=b'entry',raidId='sith_raid',instance='other');s._last_raid_battle_data=s.packet()
  with self.assertRaises(ValueError):raids.apply_finish(s,copy.deepcopy(s._initial),raids.finish_payload(s.packet(),raids.plan(s._initial,s.account(),raids.status_rows(s._initial)[0])['team'],MISSION_META),{12:[s.status()]})
 def test_final_saved_score_regression_is_not_reported_as_verified(self):
  s=Fixture();_,result=raids.run(s,dict(maxAttempts=1),lambda _:None);self.assertIsNone(result['error']);s.score=0;s.update()
  with self.assertRaises(ValueError):raids.reconcile(s)
 def test_smart_calls_raid_attempts_before_reward_pickup(self):
  import smart
  from snapshot_native_fixture import NativeFixture
  session=NativeFixture();order=[]
  def run(s,options,progress):order.append('attempt');return protocol.account_snapshot(s),dict(results=[],attempts=0,error=None,crystalsSpent=0)
  def claim(s,options,progress):order.append('claim');return protocol.account_snapshot(s),dict(results=[],error=None)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='raid-order'),patch.object(raids,'run',side_effect=run),patch.object(smart.guild,'claim_rewards',side_effect=claim):
   _,result=smart.run(session,dict(steps=['raids'],crystalLimit=0),lambda _:None)
  self.assertEqual(order,['attempt','claim']);self.assertIsNone(result['error'])
 def test_native_smart_adapter_verifies_raid_scores_with_two_account_snapshots(self):
  from snapshot_native_fixture import NativeFixture
  class NativeRaid(NativeFixture):
   def __init__(self):self.raid=Fixture();super().__init__()
   def initial(self):
    value=super().initial();extra=self.raid.initial();value[1]=extra[1];value[5][0]+=extra[5][0];value[40]=extra[40];return value
   def rpc(self,service,method,payload=b''):
    if method in ('GetGuildRaidStatuses','BattleStart','BattleFinish'):
     self.calls.append(method);self._last_rpc_updates=[];return self.raid.rpc(service,method,payload)
    return super().rpc(service,method,payload)
  session=NativeRaid()
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='native-raid-adapter'):
   _,result=smart_snapshot.tracked(lambda s:raids.run(s,dict(maxAttempts=2),lambda _:None),end_only=True)(session)
  self.assertIsNone(result['error'],result);self.assertEqual(result['attempts'],2);self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertEqual(result['snapshotStats']['fallbacks'],0)

if __name__=='__main__':unittest.main()
