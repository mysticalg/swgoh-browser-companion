"""Storage target covers optional drops, refills, mail and manual-review scope."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,first,decode
import inbox,activities,campaigns,modfarm,mods,farming,smart_burst,free_rewards
from test_mod_inbox_capacity import initial,mail
from test_mod_farming import Session,NODE,DEFINITION
from test_mods import Fake,raw

def stocked(count,energy=144):
 s=Session(energy=energy)
 s.owned=[field(1,'old'+str(i))+field(2,DEFINITION)+field(4,1) for i in range(count)]
 s.update();return s

class ModCapacityTests(unittest.TestCase):
 def test_already_above_target_stops_before_refill_or_battle(self):
  for count in (450,460,499,500):
   for energy in (0,144):
    with self.subTest(stored=count,energy=energy):
     s=stocked(count,energy)
     self.assertFalse(activities.sim_options(s._initial,s.account()))
     self.assertFalse(campaigns.level_mission_options(s._initial,s.account(),require_energy=False))
     _,r=farming.run(s,dict(crystalLimit=100,nodeId=NODE,maxSims=10),lambda _:None,enrich_result=False)
     self.assertEqual(r['sims'],0);self.assertIn('storage',r['reason'])
     _,r=modfarm.run(s,dict(crystalLimit=100),lambda _:None)
     self.assertFalse(s.calls);self.assertEqual(r['crystalsSpent'],0)
 def test_batch_never_uses_the_reserve(self):
  for owner in ('farming','modfarm'):
   s=stocked(446)
   if owner=='farming':_,r=farming.run(s,dict(crystalLimit=100,nodeId=NODE,maxSims=30),lambda _:None,enrich_result=False)
   else:_,r=modfarm.run(s,dict(crystalLimit=100),lambda _:None)
   self.assertEqual(r['sims'],4);self.assertEqual(len(s.owned),450);self.assertNotIn('RefreshEnergy',s.calls)
 def test_mail_waiting_blocks_new_drops_even_when_inventory_is_empty(self):
  s=stocked(0)
  s._initial[16]=[field(1,mail('mod','new'))]
  _,r=modfarm.run(s,dict(crystalLimit=100),lambda _:None)
  self.assertFalse(s.calls);self.assertIn('inbox',r['reason'])
 def test_incomplete_mod_node_never_buys_a_refill_at_target(self):
  s=stocked(450,energy=0)
  identifier=first(decode(s._initial[62][0]),1)
  s._initial[62]=[field(1,identifier)+field(2,3)]
  with patch.object(campaigns,'event_squad',side_effect=AssertionError('must stop before building squad')):
   self.assertIn('storage target',campaigns.options(s,s.account())[0]['reason'])
   _,r=campaigns.run(s,dict(crystalLimit=100),lambda _:None)
  self.assertFalse(s.calls);self.assertEqual(r['crystalsSpent'],0)
 def test_material_only_mission_stays_available(self):
  s=stocked(500);ident=field(1,'C01MB')+field(2,'M02')+field(3,'N01')+field(4,5)+field(5,'Mi01')
  s._initial[62].append(field(1,ident)+field(2,7))
  rows=farming.nodes(s._initial,s.account())
  self.assertEqual([r['id'] for r in rows if not r['blocked']],['C01MB:M02:N01:5:Mi01'])
  self.assertEqual(len(activities.sim_options(s._initial,s.account())),1)
  self.assertTrue(inbox.mod_drop_node('unmapped',6))
 def test_mail_limit_reserves_room_in_whole_batches(self):
  data=initial(449,mail('first','id1','id2'),mail('second','id3'),mail('credits',currency=True))
  actions=free_rewards.plan(data,100)
  self.assertEqual([a['key'] for a in inbox.cap_automatic_mail(data,100,actions)],['inbox:credits','inbox:second'])
  data[5][0]+=field(13,field(1,'other'))
  self.assertEqual([a['key'] for a in inbox.cap_automatic_mail(data,100,actions)],['inbox:credits'])
 def test_unknown_mod_reward_quantity_reserved_without_instance_id(self):
  message=field(1,'new')+field(3,'mods')+field(8,1)+field(7,field(2,15)+field(4,2)+field(5,4))
  self.assertEqual(inbox.messages(initial(498,message),1)[0]['mods'],4)
  self.assertFalse(inbox.messages(initial(498,message),1)[0]['claimable'])
 def test_cached_manual_review_is_one_use_across_fresh_sessions(self):
  s=Fake([raw(definition='454',level=12)])
  _,preview=mods.preview(s,{},lambda _:None)
  self.assertEqual(preview['candidateCount'],1)
  p=dict(token=preview['token'],ids=['a'],confirm='SELL REVIEWED MODS')
  other=Fake([raw(definition='454',level=12)])
  with patch.object(other,'account',return_value={'allyCode':'999'}),self.assertRaises(ValueError):mods.sell(other,p,lambda _:None)
  self.assertEqual(other.calls,[])
  _,result=mods.sell(other,p,lambda _:None);self.assertEqual(result['soldCount'],1)
  with self.assertRaises(ValueError):mods.sell(s,p,lambda _:None)
  self.assertFalse(s.calls)
