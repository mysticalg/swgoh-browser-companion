"""Fleet checks use the shipped recipes and a local inventory, never a live account."""
import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,text
import fleet,unlocks,events,smart

RECIPES={u['base']:u for u in unlocks.UNITS if u['type']==2}
CONSULAR='JEDISTARFIGHTERCONSULAR'
CRUISER='CAPITALJEDICRUISER'
BOMBER='TIEBOMBERIMPERIAL'
GHOST='GHOST'

def needed(base):
 return next(i['minQuantity'] for i in RECIPES[base]['ingredients'] if i['type']==7)

class Inventory:
 def __init__(self,ships,crew=(),bad=None):
  self.owned=set(crew);self.materials={b:needed(b) for b in ships};self.calls=[]
  self.credits=0;self.crystals=10;self.bad=bad;self.level=64;self.energy=100;self.tickets=150
  self.update()
 def update(self):
  inv=b''.join(field(1,field(1,b)+field(2,b+':ONE_STAR')+field(8,1)+field(9,1)) for b in self.owned)
  inv+=b''.join(field(5,field(1,'unitshard_'+b)+field(2,n)) for b,n in self.materials.items() if n)
  self._initial={5:[inv]}
 def account(self):
  return dict(level=self.level,serverTime=100,roster=[dict(definition=b,stars=1,level=1) for b in self.owned],
              energy=[dict(type=3,current=self.energy)],currencies=[dict(type=2,quantity=self.crystals),
              dict(type=15,quantity=self.tickets),dict(type=19,quantity=self.credits)],dailies=[])
 def rpc(self,service,method,payload):
  assert (service,method)==('CraftingRpc','Craft')
  base=next(b for b in self.materials if RECIPES[b]['recipe']==text(decode(payload),1))
  self.calls.append(base)
  assert set(events.UNITS[base]['crew'])<=self.owned and base not in self.owned
  if self.bad=='ambiguous':raise RuntimeError('connection interrupted')
  if self.bad!='shards':self.materials[base]-=needed(base)
  if self.bad!='missing':self.owned.add(base)
  if self.bad=='crystals':self.crystals-=1
  self.update();return {}

class ActivationTests(unittest.TestCase):
 def test_all_catalogued_ship_requirements_and_blueprints(self):
  self.assertGreaterEqual(len(RECIPES),70)
  for base,u in RECIPES.items():
   with self.subTest(ship=base):
    crew=set(events.UNITS[base]['crew']);s=Inventory([base],crew)
    self.assertEqual([row['base'] for row in fleet.ready(s._initial,s.account())],[base])
    for pilot in crew:self.assertFalse(unlocks.requirements_met(u,crew-{pilot},64))
    s.materials[base]-=1;s.update()
    self.assertFalse(fleet.ready(s._initial,s.account()))
    s.materials[base]+=1;s.owned.add(base);s.update()
    self.assertFalse(fleet.ready(s._initial,s.account()))

 def test_rejects_unknown_negated_missing_and_repeated_conditions(self):
  crew=set(events.UNITS[GHOST]['crew'])
  for change in ('eval','unknown','negate','value','missing','duplicate'):
   u=copy.deepcopy(RECIPES[GHOST]);gate=u['craftRequirement'];parts=gate['requirementItem']
   if change=='eval':gate['evalType']=2
   if change=='unknown':parts[0]['type']=777
   if change=='negate':parts[0]['negate']=True
   if change=='value':parts[0]['value']=2
   if change=='missing':parts.pop()
   if change=='duplicate':parts[0]=parts[1]
   self.assertFalse(unlocks.requirements_met(u,crew,64),change)
  self.assertFalse(unlocks.requirements_met(RECIPES[BOMBER],set(),0))

 def test_zero_credit_ship_activations_need_no_shop_or_training(self):
  s=Inventory([CONSULAR,CRUISER,BOMBER,GHOST],['MACEWINDU','JEDIKNIGHTCONSULAR'])
  with patch.object(fleet,'blueprints',side_effect=AssertionError('No store')):
   _,r=fleet.run(s,dict(shipCreditLimit=0),lambda _:None,activations_only=True)
  self.assertIsNone(r['error']);self.assertCountEqual(s.calls,[CRUISER,CONSULAR,BOMBER])
  self.assertEqual((r['shipCreditsSpent'],r['unlocked']),(0,3))
  self.assertEqual(sum(row['quantity'] for row in r['rewards'] if row['category']=='Ships'),3)

 def test_inexact_result_stops_before_next_activation(self):
  for mode in ('shards','missing','ambiguous','crystals'):
   with self.subTest(mode=mode):
    s=Inventory([CRUISER,BOMBER],['MACEWINDU'],mode)
    _,r=fleet.run(s,dict(shipCreditLimit=0),lambda _:None,activations_only=True)
    self.assertTrue(r['error']);self.assertEqual(len(s.calls),1);self.assertEqual(r['unlocked'],0)

 def test_manual_activation_requires_actual_blueprint_debit(self):
  s=Inventory([BOMBER],bad='shards')
  _,r=unlocks.unlock_available(s)
  self.assertTrue(r['error']);self.assertEqual(r['unlocked'],0)

 def test_smart_activates_ready_ships_before_the_event_scan(self):
  s=Inventory([CRUISER,BOMBER],['MACEWINDU'])
  observed=[]
  def event_scan(session,**kwargs):
   observed.append((set(session.owned),kwargs));return session.account(),dict(results=[])
  with patch.object(smart.events,'run_events',side_effect=event_scan),patch.object(fleet,'blueprints',return_value=[]):
   _,r=smart.run(s,dict(steps=['ships','events'],shipCreditLimit=0,crystalLimit=0,autoEnergyRefills=False),lambda _:None)
  self.assertIsNone(r['error'],r);self.assertFalse(r.get('stageFailures'),r)
  self.assertEqual(observed,[({CRUISER,BOMBER,'MACEWINDU'},dict(authentic_only=True))])
  self.assertEqual(r['details']['Activate ships from owned blueprints']['unlocked'],2)
  self.assertCountEqual(s.calls,[CRUISER,BOMBER])

 def test_smart_does_not_repeat_ambiguous_activation(self):
  s=Inventory([CRUISER,BOMBER],['MACEWINDU'],bad='ambiguous')
  with patch.object(fleet,'blueprints',return_value=[]):
   _,r=smart.run(s,dict(steps=['ships'],shipCreditLimit=0,crystalLimit=0,autoEnergyRefills=False),lambda _:None)
  self.assertTrue(r['stageFailures']);self.assertEqual(len(s.calls),1)
