"""Original Guardian block with an observed marker; full move remains guarded."""
import unittest
from copy import deepcopy
from test_journey_combat import unit,allow
from test_seeded_thermal_ability import configure
import journey_combat as j

ABILITY='specialability_jediknightguardian01'
SUBGRAPH='guardian-block-subgraph'


class NativeAbilityBlockTests(unittest.TestCase):
 def runtime(self,critical):
  r=configure(j.CombatRuntime([unit('guardian',**{'21':1 if critical else -1}),unit('enemy','opponent')]),allow_chance=True)
  # Explicit observed/test status, not a claimed native critical execution.
  if critical:
   r.units['enemy'].base_tags.add('specialability_jediknightguardian01_crit_marker');r.units['enemy'].refresh_tags()
  r.data=dict(r.data,ability=dict(r.data['ability'],**{SUBGRAPH:dict(abilityType=7,effectReference=[dict(id='specialability_jediknightguardian01_crit_abilityblock')])}))
  allow(r.units['guardian'],SUBGRAPH,-1,'special')
  r.execute_seeded_character_ability('guardian',SUBGRAPH,selected='enemy')
  return r

 def test_original_guardian_block_requires_the_actual_crit_marker(self):
  for critical in (False,True):
   with self.subTest(critical=critical):
    r=self.runtime(critical)
    blocks=[p for p in r.units['enemy'].effects if p.kind==4]
    self.assertEqual(len(blocks),int(critical))
    if critical:self.assertIn('stifle_debuff',r.units['enemy'].tags)
    r.replay_seeded_lifecycle_checkpoint(32,'enemy')
    self.assertFalse(any(p.kind==4 for p in r.units['enemy'].effects))
    self.assertFalse(r.full_encounter_ready)

 def test_blocked_normal_special_does_not_consume_action_cooldown_or_rng(self):
  r=self.runtime(True);allow(r.units['enemy'],SUBGRAPH,-1,'special')
  before=deepcopy((r.units,r.trace,r.action_states,r.native_rng.seed))
  with self.assertRaisesRegex(j.UnsupportedCombat,'CURSE/Ability Block'):
   r.execute_seeded_character_ability('enemy',SUBGRAPH,selected='guardian')
  self.assertEqual((r.units,r.trace,r.action_states,r.native_rng.seed),before)

 def test_ability_block_allows_the_native_basic_attack(self):
  r=self.runtime(True);allow(r.units['enemy'],'basicability_zamwesell')
  r.execute_seeded_character_ability('enemy','basicability_zamwesell',selected='guardian')
  self.assertLess(r.units['guardian'].health,10000)

 def test_original_full_guardian_special_still_rejects_unsupported_inline_buffs(self):
  r=self.runtime(True)
  with self.assertRaisesRegex(j.UnsupportedCombat,'Inline/summoned/replacement'):
   j.ability_plan(ABILITY,0,r.data)


if __name__=='__main__':unittest.main()
