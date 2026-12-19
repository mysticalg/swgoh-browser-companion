"""Native target membership/order and connected offline counter execution."""
import sys,unittest
from pathlib import Path
from types import SimpleNamespace
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_targeting as t
import journey_combat as j
import journey_reactions as reactions
import journey_state
from protocol import field
from test_journey_combat import unit,allow,hit

DAMAGE='basicability_zaalbar_damage_u06'
def cell(id,slot=0,role=1):return dict(id=id,slot=slot,role=role)

class NativeTargetingTests(unittest.TestCase):
 def test_native_tactics_and_protocol_values_are_not_interchangeable(self):
  for protocol,native in ((1,0),(2,1),(3,0),(4,4)):self.assertEqual(t.tactic(protocol,protocol=True),native)
  self.assertEqual(t.tactic(3),3)
  for value,protocol in ((2,False),(0,True),(5,False),(True,False),(None,False)):
   with self.subTest(value=value,protocol=protocol):
    with self.assertRaises(t.UnsupportedTargeting):t.tactic(value,protocol=protocol)
 def test_pve_configuration_is_bound_to_verified_data_version_and_battle_type(self):
  self.assertEqual(t.pve_configuration(t.DATA_VERSION,1)['tactic'],4)
  self.assertEqual(t.pve_configuration(t.DATA_VERSION,1,manual=True)['tactic'],3)
  for version,kind in ((t.DATA_VERSION,10),(t.DATA_VERSION,None),('new-build',1),(t.DATA_VERSION,True)):
   with self.assertRaises(t.UnsupportedTargeting):t.pve_configuration(version,kind)
 def test_stored_cell_index_sorts_main_list_and_reinforcement_stays_separate(self):
  self.assertEqual(t.creation_order([cell('last',7),cell('reserve',4,5),cell('first',0)]),['first','reserve','last'])
  self.assertEqual(t.main_order([cell('last',7),cell('leader',3,2),cell('reserve',4,5),cell('support',1,3),cell('first',0)]),['first','support','leader','last'])
  for cells in ([cell('a'),cell('b')],[cell('a'),cell('a',1)],[cell('a',-1)],[cell('a',True)],[cell('a',0,0)]):
   with self.assertRaises(t.UnsupportedTargeting):t.main_order(cells)
 def test_shared_native_validity_uses_hp_and_fled_not_selectability_or_deployment(self):
  self.assertFalse(t.valid(None))
  for hp in (-2147483648,-1,0,1,2147483647):
   for fled in (False,True):
    u=SimpleNamespace(health=hp,fled=fled,alive=False,deployed=False,selectable=False)
    self.assertEqual(t.valid(u),hp>0 and not fled)
 def test_pool_is_refreshed_after_health_flee_and_taunt_changes(self):
  units={u.id:u for u in (unit('a'),unit('b','opponent'),unit('c','opponent'),unit('reserve','opponent'))};units['reserve'].squad_role=5
  layout=t.TargetingLayout.build(units,dict(player=[cell('a')],opponent=[cell('b',2),cell('reserve',1,5),cell('c',0)]),dict(player=4,opponent=1))
  self.assertEqual(layout.pool(units,'a'),['c','b'])
  units['b'].deployed=False;units['b'].stats['59']=1
  self.assertEqual(reactions.targets(units,layout.pool(units,'a'),'c',native_pool=True),['b'])
  units['b'].fled=True;self.assertEqual(layout.pool(units,'a'),['c'])
  units['b'].fled=False;units['c'].health=0;self.assertEqual(layout.pool(units,'a'),['b'])
  with self.assertRaises(t.UnsupportedTargeting):layout.pool(units,'reserve')
 def test_counter_phase_derives_order_without_supplied_pools_or_enemy_order(self):
  data=j.catalogue();data=dict(data,effect=dict(data['effect']),ability=dict(data['ability']))
  area=deepcopy(data['effect'][DAMAGE]);area.update(id='area',target=[dict(unitSelect=1,battleSide=3,healthState=2,battleDeploymentState=2)])
  data['effect']['area']=area;data['ability']['area']=dict(abilityType=7,effectReference=[dict(id='area')])
  a=unit('a');allow(a,'area');b=unit('b','opponent',**{'58':1});c=unit('c','opponent',**{'58':1})
  for u in (b,c):allow(u,'basicability_zaalbar',5)
  r=j.CombatRuntime([a,b,c],data)
  r.configure_native_targeting(dict(player=[cell('a')],opponent=[cell('b',2),cell('c',0)]),dict(player=4,opponent=0))
  tape=[hit('area',id,counterRoll=0,counterTargetIndex=0) for id in ('b','c')]+[hit(DAMAGE,'a',occurrence=n) for n in (0,1)]
  r.replay_native_attack_phase('a','area',-1,None,tape)
  self.assertEqual([row['unit'] for row in r.trace if row.get('action')=='counter executed'],['c','b'])
  self.assertEqual(r.units['a'].health,6800);self.assertIsNone(r._counter_frame)
  self.assertFalse(r.full_encounter_ready);self.assertFalse(r.native_draw_order_verified)
 def test_native_counter_pool_does_not_invent_extra_deployment_filter(self):
  a=unit('a');b=unit('b','opponent',**{'58':1});guard=unit('guard',**{'59':1});guard.deployed=False
  for u in (a,b):allow(u,'basicability_zaalbar',5)
  r=j.CombatRuntime([a,b,guard]);r.configure_native_targeting(dict(player=[cell('guard',4),cell('a')],opponent=[cell('b')]),dict(player=3,opponent=0))
  r.replay_native_attack_phase('a','basicability_zaalbar',5,'b',[hit(DAMAGE,'b',counterRoll=0,counterTargetIndex=0),hit(DAMAGE,'guard')])
  self.assertEqual(next(row['target'] for row in r.trace if row.get('action')=='counter executed'),'guard')
  # The native basic's separate deployment predicate still excludes this
  # target from damage. Tactic validity and effect targeting are distinct.
  self.assertEqual(r.units['guard'].health,10000);self.assertEqual(r.units['a'].health,10000)
 def test_missing_decisions_or_configuration_cannot_commit_a_partial_move(self):
  a=unit('a');b=unit('b','opponent',**{'58':1})
  for u in (a,b):allow(u,'basicability_zaalbar',5)
  r=j.CombatRuntime([a,b]);before=deepcopy(r.units)
  with self.assertRaises(j.UnsupportedCombat):r.replay_native_attack_phase('a','basicability_zaalbar',5,'b')
  r.configure_native_targeting(dict(player=[cell('a')],opponent=[cell('b')]),dict(player=4,opponent=0))
  with self.assertRaises(j.UnsupportedCombat):r.replay_native_attack_phase('a','basicability_zaalbar',5,'b',[hit(DAMAGE,'b')])
  self.assertEqual(r.units,before);self.assertEqual(r.trace,[]);self.assertIsNone(r._counter_frame)
 def test_adapter_preserves_protocol_tactic_weight_set_and_defaults(self):
  enemy=field(1,'enemy')+field(2,'ENEMY:SEVEN_STAR')+field(3,6)
  data=field(4,field(1,field(1,enemy)+field(3,4)+field(5,'native_weights')))
  state=journey_state.adapt(data,field(3,3)+field(5,'player_packet_weights'))
  self.assertEqual(state['encounters'][0]['targeting'],dict(tactic=4,weightSet='native_weights',squadType=1))
  self.assertEqual(state['encounters'][0]['cells'][0]['slot'],6)
  self.assertEqual(state['playerSquadTargeting']['tactic'],3)
  self.assertEqual(journey_state.adapt(field(4,field(1,b'')))['encounters'][0]['targeting']['tactic'],1)

if __name__=='__main__':unittest.main()
