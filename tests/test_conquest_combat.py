"""Owned-tier criteria, real entered cells and free item preparation contracts."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import conquest,conquest_combat as combat,conquest_feats as feats,conquest_loadout as loadout
import smart_conquest_updates as updates

EVENT='CONQUEST_VOL26:instance'
def state():return field(6,EVENT)+field(7,8)+field(8,'CONQUEST_VOL26')
def unit(base,tier=0):
 definition=base+':SEVEN_STAR';refs=combat.catalogue.data()['unit'][definition]['abilityReferences']
 skills={id for ref in refs for id in combat.skill_index().get(ref['id'],[])}
 return field(1,base+'-owned')+field(2,definition)+field(8,7)+field(9,85)+field(19,13)+b''.join(field(16,field(1,id)+field(2,tier)) for id in sorted(skills))
def party(bases=('ROYALGUARD','YOUNGLANDO','YODADSV')):
 initial={5:[b''.join(field(1,unit(b)) for b in bases)],71:[state()]}
 squad=b''.join(field(1,field(1,b+'-owned')+field(2,b+':SEVEN_STAR')+field(3,i)) for i,b in enumerate(bases))+field(4,58)
 return initial,squad
def packet(count=3):
 cells=b''.join(field(1,field(1,'enemy'+str(i))+field(2,'STORMTROOPER:SEVEN_STAR')+field(3,i)) for i in range(count))
 # An extra unused definition must not be mistaken for a spawned enemy.
 definition=field(1,'UNUSED:SEVEN_STAR')+field(26,'UNUSED')+field(34,'unused_category')
 return field(1,123)+field(4,field(1,cells)+field(3,'1'))+field(11,definition)
def counter(raw,tag):return {text(decode(v),1):first(decode(v),2) for v in decode(raw).get(tag,[])}

class ConquestCombatTests(unittest.TestCase):
 def test_free_feat_items_prepare_inside_smart_without_extra_account_downloads(self):
  import smart_snapshot,account_updates
  from snapshot_native_fixture import NativeFixture
  from protocol import account_snapshot
  disk=field(1,'voice')+field(2,combat.VOICE);tech=field(1,'cooling')+field(2,combat.COOLING)
  class Fixture(NativeFixture):
   def __init__(self):super().__init__();self.stored[7]=100;self.equipped=False;self.active=False
   def status(self):return state()+field(9 if self.equipped else 10,disk)+(field(13,tech+field(4,1)) if self.active else field(12,tech))
   def initial(self):
    value=super().initial();value[71]=[self.status()];return value
   def rpc(self,service,method,payload=b''):
    if method not in ('UpdateArtifact','UseConsumable','GetConquestStatus'):return super().rpc(service,method,payload)
    self.calls.append(method);self._last_rpc_updates=[]
    if method=='UpdateArtifact':self.equipped=True;return {1:[disk],3:[field(1,b'')],4:[self.player()]}
    if method=='UseConsumable':self.active=True;return {}
    return {1:[self.status()],2:[field(1,7)+field(2,self.server_time)+field(3,100)+field(4,720)]}
  s=Fixture();strategies=[dict(kind='disk-assists',disk=combat.VOICE),dict(kind='consumable-battle',consumable=combat.COOLING)]
  def run(session):
   profile=account_snapshot(session);rows=[];profile=loadout.prepare(session,profile,strategies,rows)
   self.assertEqual(len(rows),2);self.assertTrue(all(r['crystalsSpent']==0 for r in rows))
   loadout.prepare(session,profile,strategies,rows);self.assertEqual(len(rows),2)
   return profile,dict(results=rows,error=None)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='conquest-items-fixture'):
   _,r=smart_snapshot.tracked(run,end_only=True)(s)
  self.assertIsNone(r['error']);self.assertEqual(r['snapshotStats']['remoteSnapshots'],2);self.assertEqual(r['snapshotStats']['fallbacks'],0)
  self.assertEqual(s.calls,['GetInitialData','UpdateArtifact','GetConquestStatus','UseConsumable','GetConquestStatus','GetInitialData'])

 def test_smart_honors_a_bounded_conquest_limit_with_two_native_snapshots(self):
  import smart,account_updates
  from snapshot_native_fixture import NativeFixture
  from protocol import account_snapshot
  session=NativeFixture()
  def execute(s,options,progress,mode):
   self.assertEqual(options['maxBattles'],1);self.assertEqual(mode,'run')
   self.assertFalse(options['autoPrepareFeats']);self.assertEqual(options['prepareCreditLimit'],0)
   return account_snapshot(s),dict(complete=False,results=[],error=None)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='conquest-bounded-fixture'),patch.object(conquest,'smart_availability',return_value=dict(available=True)),patch.object(conquest,'execute',side_effect=execute) as call:
   _,result=smart.run(session,dict(steps=['conquest'],conquestMaxBattles=1,crystalLimit=0),lambda _:None)
  self.assertEqual(call.call_count,1);self.assertIsNone(result['error']);self.assertEqual(session.calls.count('GetInitialData'),2)

 def test_smart_feat_preparation_honors_the_shared_owned_credit_limit(self):
  import smart,account_updates
  from snapshot_native_fixture import NativeFixture
  from protocol import account_snapshot
  class Fixture(NativeFixture):
   def initial(self):
    value=super().initial();value[5][0]+=field(9,field(1,1)+field(2,1000));return value
  session=Fixture()
  def execute(s,options,progress,mode):
   self.assertTrue(options['autoPrepareFeats']);self.assertEqual(options['prepareCreditLimit'],200)
   return account_snapshot(s),dict(complete=False,results=[],creditsSpent=100,error=None)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='conquest-preparation-fixture'),patch.object(conquest,'smart_availability',return_value=dict(available=True)),patch.object(conquest,'execute',side_effect=execute):
   _,result=smart.run(session,dict(steps=['conquest'],autoUpgrades=True,upgradeCreditLimit=200,conquestMaxBattles=1,crystalLimit=0),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['creditsSpent'],100)

 def test_smart_prepares_blind_before_later_upgrades_and_shares_the_cap(self):
  import smart,account_updates,conquest_blind
  from snapshot_native_fixture import NativeFixture
  from protocol import account_snapshot
  class Fixture(NativeFixture):
   def initial(self):
    value=super().initial();value[5][0]+=field(9,field(1,1)+field(2,1000));return value
  session=Fixture();order=[]
  def prepare(s,profile,limit,progress,**kwargs):
   order.append('prepare');self.assertEqual(limit,200)
   self.assertTrue(kwargs['fund_credits'])
   return profile,dict(results=[],creditsSpent=100,crystalsSpent=0,error=None)
  def execute(s,options,progress,mode):
   order.append('battle');self.assertEqual(options['prepareCreditLimit'],100)
   return account_snapshot(s),dict(complete=False,results=[],creditsSpent=0,error=None)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='conquest-preparation-order'),patch.object(conquest_blind,'has_work',return_value=True),patch.object(conquest_blind,'prepare',side_effect=prepare),patch.object(conquest,'smart_availability',return_value=dict(available=True)),patch.object(conquest,'execute',side_effect=execute):
   _,result=smart.run(session,dict(steps=['conquest'],autoUpgrades=True,upgradeCreditLimit=200,conquestMaxBattles=1,crystalLimit=0),lambda _:None)
  self.assertEqual(order,['prepare','battle']);self.assertIsNone(result['error']);self.assertEqual(result['creditsSpent'],100)

 def test_every_current_native_feat_has_a_handler(self):
  current=[dict(id=id,description=m['description']) for id,m in conquest.FEATS.items() if id.startswith('CONQUEST_VOL26_')]
  self.assertEqual(len(current),125)
  self.assertEqual([(r['id'],feats.condition(r)['reason']) for r in current if feats.condition(r)['reason']],[])
  self.assertEqual(feats.condition(dict(description='Gain Prepared 25 times'))['tag'],'featcounter_prepared_buff')
  self.assertEqual(feats.condition(dict(description='Attempt to inflict Bleed 7 times'))['tag'],'featcounter_bleed_debuff')

 def test_owned_skill_tier_controls_effect_admission(self):
  condition=combat.condition(dict(description='Gain Tenacity Up 15 times'))
  low={5:[field(1,unit('GREEFKARGA',0))]};high={5:[field(1,unit('GREEFKARGA',6))]}
  self.assertEqual(combat.providers({},condition),[]);self.assertEqual(combat.providers(low,condition),[])
  proven=combat.providers(high,condition);self.assertTrue(proven)
  self.assertTrue(all(p['unit']=='GREEFKARGA' for p in proven))
  self.assertTrue(all(condition['tag'] in e['tags'] for p in proven for e in p['effects']))
  invalid={5:[field(1,unit('GREEFKARGA',999))]};self.assertEqual(combat.providers(invalid,condition),[])

 def test_duplicate_feat_predicates_reuse_one_bounded_cast(self):
  initial,squad=party();f=dict(id='speed',description='Attempt to inflict Speed Down 50 times')
  one,proof=combat.criteria(initial,squad,[f],dict(style=2),packet())
  two,_=combat.criteria(initial,squad,[f,dict(f,id='duplicate')],dict(style=2),packet())
  self.assertEqual(counter(one,3),counter(two,3));self.assertEqual(counter(one,3)['featcounter_speed_debuff'],1)
  self.assertEqual(proof[0]['unit'],'ROYALGUARD');self.assertNotIn('bleed_debuff',counter(one,3))
  no_owner,_=party(('YOUNGLANDO',));empty,_=combat.criteria(no_owner,field(1,field(1,'YOUNGLANDO-owned')+field(2,'YOUNGLANDO:SEVEN_STAR')),[f],{},packet())
  self.assertEqual(counter(empty,3),{})

 def test_prepared_and_dark_training_use_real_graph_tags(self):
  initial,squad=party();selected=[dict(id='prep',description='Gain Prepared 25 times'),dict(id='dmt',description="Gain Dark Master's Training 10 times")]
  criteria,proof=combat.criteria(initial,squad,selected,{},packet())
  counts=counter(criteria,3);self.assertEqual(counts['preparation'],1);self.assertEqual(counts['darkmasterstraining'],1)
  self.assertEqual(counts['featcounter_prepared_buff'],1);self.assertEqual(counts['featcounter_darkmasterstraining_debuff'],1)
  self.assertNotIn('prepared',counts);self.assertEqual(len(proof),2)

 def test_current_tag_overlay_is_source_bound_and_never_uses_unknown_old_tags(self):
  self.assertTrue(combat.CURRENT_TAGS['sources']);self.assertTrue(combat.CURRENT_TAGS['version'].startswith('0.41.1:'))
  old=combat.catalogue.data()['effect']['leaderability_dashrendar_prepare_scoundrels']
  self.assertNotIn('featcounter_prepared_buff',[t['tag'] for t in old['descriptiveTag']])
  self.assertIn('featcounter_prepared_buff',combat.CURRENT_TAGS['effects'][old['id']])
  with patch.object(combat,'CURRENT_TAGS',dict(effects={})):
   combat.grants.cache_clear()
   self.assertEqual(combat.grants('leaderability_dashrendar',0,'preparation',2),())
  combat.grants.cache_clear()

 def test_challenge_path_uses_only_actual_enemy_cells_and_never_requested_total(self):
  initial,squad=party();f=dict(id='path',description='Defeat at least 250 enemies on the golden Challenge Path')
  criteria,proof=combat.criteria(initial,squad,[f],dict(style=2),packet(3))
  self.assertEqual(counter(criteria,8)['all'],3);self.assertNotIn('unused_category',counter(criteria,8));self.assertEqual(proof[0]['enteredEnemies'],3)
  self.assertEqual(counter(criteria,3)['challenge_path_modifier_defeat_featcounter_marker'],3)
  ordinary,_=combat.criteria(initial,squad,[f],dict(style=1),packet(3));self.assertEqual(counter(ordinary,8),{})
  self.assertEqual(counter(ordinary,3),{})
  no_entry,_=combat.criteria(initial,squad,[f],dict(style=2),field(11,field(1,'fake-definition')));self.assertEqual(counter(no_entry,8),{})
  self.assertEqual(counter(no_entry,3),{})

 def test_criteria_reject_substituted_or_unowned_party_identity(self):
  initial,squad=party();wrong=squad.replace(b'ROYALGUARD-owned',b'UNOWNED-id-----')
  with self.assertRaises(ValueError):combat.criteria(initial,wrong,[],{},packet())

 def test_booming_voice_requires_an_equipped_owned_disk_and_other_allies(self):
  initial,squad=party();disk=field(1,'voice-owned')+field(2,combat.VOICE)
  selected=[dict(id='voice',description='Attempt to call allies to assist with Booming Voice 60 times')]
  initial[71]=[state()+field(10,disk)];raw,_=combat.criteria(initial,squad,selected,{},packet());self.assertEqual(counter(raw,3),{})
  initial[71]=[state()+field(9,disk)];raw,_=combat.criteria(initial,squad,selected,{},packet());self.assertEqual(counter(raw,3)['artifact_effect_boomingvoice_feat_marker'],2)

 def test_fixed_leader_slot_is_reserved_before_flexible_required_actors(self):
  rules=feats.merge_rules([dict(mandatoryRosterUnit=[dict(id='ROYALGUARD',slot=-1)]),dict(mandatoryRosterUnit=[dict(id='YOUNGLANDO',slot=0)])])
  self.assertEqual(rules[-1]['mandatoryRosterUnit'][0],dict(id='YOUNGLANDO',slot=0))

 def test_loadout_never_buys_removes_disks_or_overwrites_an_active_tech(self):
  strategy=dict(kind='disk-assists',disk=combat.VOICE);disk=field(1,'voice-owned')+field(2,combat.VOICE)
  initial={71:[state()+field(10,disk)]};self.assertEqual(loadout.plan(initial,strategy)['action'],'equip')
  high=next(id for id,m in loadout.DATA['artifacts'].items() if m['cost']==4)
  initial[71][0]+=b''.join(field(9,field(1,'equipped'+str(i))+field(2,high)) for i in range(3))
  self.assertIn('capacity',loadout.plan(initial,strategy)['reason'])
  tech=dict(kind='consumable-battle',consumable=combat.COOLING);cooling=field(1,'tech-owned')+field(2,combat.COOLING)
  another=next(id for id,m in loadout.DATA['consumables'].items() if m['type']=='tech' and id!=combat.COOLING)
  initial={71:[state()+field(12,cooling)+field(13,field(1,'active-other')+field(2,another)+field(4,1))]}
  self.assertIn('overwritten',loadout.plan(initial,tech)['reason'])

 def test_equip_receipt_preserves_every_owned_instance_and_forbids_removal(self):
  a=field(1,'a')+field(2,combat.VOICE);b=field(1,'b')+field(2,'other')
  initial={71:[state()+field(10,a)+field(9,b)]};reply={1:[b,a]}
  updates.apply(initial,('ConquestRpc','UpdateArtifact'),field(1,'a'),reply)
  self.assertEqual(decode(initial[71][0])[9],[b,a]);self.assertEqual(decode(initial[71][0]).get(10,[]),[])
  before=copy.deepcopy(initial)
  with self.assertRaises(ValueError):updates.apply(initial,('ConquestRpc','UpdateArtifact'),field(1,'a')+field(2,'b'),reply)
  self.assertEqual(initial,before)

 def test_consumable_ack_does_not_invent_active_state_before_native_status(self):
  owned=field(1,'tech')+field(2,combat.COOLING);initial={71:[state()+field(12,owned)]};before=copy.deepcopy(initial)
  updates.apply(initial,('ConquestRpc','UseConsumable'),field(1,'tech'),{})
  self.assertEqual(initial,before)
  active=owned+field(4,1);updates.apply(initial,('ConquestRpc','GetConquestStatus'),b'',{1:[state()+field(13,active)]})
  self.assertTrue(loadout.plan(initial,dict(kind='consumable-battle',consumable=combat.COOLING))['ready'])
  with self.assertRaises(ValueError):updates.apply(initial,('ConquestRpc','GetConquestStatus'),b'',{1:[state().replace(EVENT.encode(),b'other-event')]})

if __name__=='__main__':unittest.main()
