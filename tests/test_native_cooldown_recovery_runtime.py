"""Original contract cooldown effect and actual context-counter changes."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_combat as j
from test_journey_combat import unit,allow

CONTRACT='contractability_zamwesell01'
RESET='contractability_ZAMWESELL01_cooldown_reset'
SPECIAL='specialability_zamwesell01'

class CooldownRecoveryRuntimeTests(unittest.TestCase):
 def runtime(self):
  r=j.CombatRuntime([unit('zam'),unit('enemy','opponent')])
  allow(r.units['zam'],CONTRACT,0,'unique');allow(r.units['zam'],SPECIAL,0,'special')
  r.units['zam'].cooldowns={CONTRACT:250,SPECIAL:2}
  return r
 def fixture(self,r,effect=None,follow=False):
  effects=dict(r.data['effect']);abilities=dict(r.data['ability'])
  if effect is not None:effects[effect['id']]=effect
  ref=RESET if effect is None else effect['id'];refs=[dict(id=ref)]
  if follow:
   effects['after-cooldown-change']=dict(id='after-cooldown-change',type=21,param=['BLACKBOARD_OVERRIDE','CONTEXTUAL_EXECUTE'],blackboardName='cooldownDidChange',additiveAmountDecimal=10000,target=[dict(unitSelect=4,battleSide=2)])
   refs.append(dict(id='after-cooldown-change',contextIndex=[0]))
  abilities['cooldown-fixture']=dict(abilityType=7,effectReference=refs)
  r.data=dict(r.data,effect=effects,ability=abilities);r.scripts.effects=effects;allow(r.units['zam'],'cooldown-fixture')
 def test_original_zam_contract_resets_only_the_tagged_unique_to_speed_maximum(self):
  r=self.runtime();self.fixture(r);r.execute('zam','cooldown-fixture')
  self.assertEqual(r.units['zam'].cooldowns[CONTRACT],1000)
  self.assertEqual(r.units['zam'].cooldowns[SPECIAL],2)
  row=next(x for x in r.trace if x.get('action')=='native ability cooldown recovery')
  self.assertEqual((row['actual'],row['decreased']),(750,False))
  self.assertEqual([c['id'] for c in row['changes']],[CONTRACT])
  self.assertNotIn('RECENT_RECOVER_VALUE',r.units['zam'].blackboard)
  self.assertFalse(r.full_encounter_ready)
 def test_negative_half_rounds_away_then_accumulates_actual_special_and_unique_deltas(self):
  r=self.runtime();effect=dict(id='reduce-cooldown',type=2,param=['ABILITY_COOLDOWN'],additiveAmountDecimal=-15000,target=[dict(unitSelect=4,battleSide=2)])
  self.fixture(r,effect);r.execute('zam','cooldown-fixture')
  self.assertEqual((r.units['zam'].cooldowns[SPECIAL],r.units['zam'].cooldowns[CONTRACT]),(0,248))
  row=next(x for x in r.trace if x.get('action')=='native ability cooldown recovery')
  self.assertEqual(row['actual'],-4);self.assertTrue(row['decreased'])
  self.assertEqual([c['id'] for c in row['changes']],[SPECIAL,CONTRACT])
 def test_fully_clamped_recovery_returns_zero_context_without_fake_followup(self):
  r=self.runtime();r.units['zam'].cooldowns[CONTRACT]=1000;self.fixture(r,follow=True)
  r.execute('zam','cooldown-fixture');self.assertNotIn('cooldownDidChange',r.units['zam'].blackboard)
  r.units['zam'].cooldowns[CONTRACT]=500;r.execute('zam','cooldown-fixture')
  self.assertEqual(r.units['zam'].blackboard['cooldownDidChange'],1)
 def test_unimplemented_recovery_modifier_never_changes_cooldowns_or_trace(self):
  r=self.runtime();self.fixture(r)
  r.units['zam'].effects.append(j.Persistent('unknown-modifier',set(),kind=33))
  before=deepcopy((r.units,r.trace,r.criteria))
  with self.assertRaisesRegex(j.UnsupportedCombat,'recovery[- ]modifier'):r.execute('zam','cooldown-fixture')
  self.assertEqual((r.units,r.trace,r.criteria),before)

if __name__=='__main__':unittest.main()
