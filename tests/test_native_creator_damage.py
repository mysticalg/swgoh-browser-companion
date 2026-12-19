"""Real Pirate DOT: native source attribution is independent of stat attacker."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import unittest
from copy import deepcopy

import journey_combat as j
from test_journey_combat import unit, allow
from test_seeded_thermal_ability import configure

DOT = 'basicability_pirateatst_coliseum_dot'
DAMAGE = 'basicability_pirateatst_coliseum_dot_damage'


class NativeCreatorDamageTests(unittest.TestCase):
    def runtime(self):
        r = configure(j.CombatRuntime([unit('boss', 'opponent'), unit('host')]), allow_chance=False)
        r.units['host'].protection = 1000
        # Distinguish creator stats from holder stats. SOURCE override must
        # never accidentally import the creator's shield penetration.
        r.units['boss'].stats['29'] = 1
        r.units['host'].stats['29'] = 0
        data = dict(r.data, ability=dict(r.data['ability']))
        data['ability']['dot-fixture'] = dict(abilityType=7, effectReference=[dict(id=DOT)])
        r.data = data
        allow(r.units['boss'], 'dot-fixture')
        return r

    def test_original_dot_retains_creator_for_callbacks_and_holder_for_damage_stats(self):
        r = self.runtime()
        r.execute_seeded_character_ability('boss', 'dot-fixture', selected='host')
        self.assertEqual(r.units['host'].effects[0].source, 'boss')
        before = r.units['host'].health
        r.replay_seeded_lifecycle_checkpoint(25, 'host')
        row = next(row for row in r.trace if row.get('effect') == DAMAGE and row.get('action') == 'damage')
        self.assertEqual((row['source'], row['statAttacker'], row['target']), ('boss', 'host', 'host'))
        self.assertEqual(row['hpDamage'], 0)
        self.assertEqual(row['protectionDamage'], int(row['damage']))
        self.assertEqual(r.units['host'].health, before)

    def test_stat_override_and_counter_or_lifesteal_combinations_remain_guarded(self):
        r = self.runtime()
        for change in ('STAT_OVERRIDE_CREATOR', 'NO_COUNTER_ATTACK', 'NO_HEALTH_STEAL'):
            with self.subTest(change=change):
                effects = dict(r.data['effect'])
                e = deepcopy(effects[DAMAGE])
                if change.startswith('STAT_'):
                    e['param'].append(change)
                else:
                    e['param'].remove(change)
                effects[DAMAGE] = e
                with self.assertRaises(j.UnsupportedCombat):
                    j.validate_effect(effects, DAMAGE)


if __name__ == '__main__':
    unittest.main()
