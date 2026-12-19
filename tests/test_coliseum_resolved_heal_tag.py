"""Native healing uses the actual resolved immunity field, not an old value."""
from test_coliseum_upgrades import setUpModule
from dataclasses import replace
import unittest

import journey_encounter_recovery as healing


class ResolvedHealTag(unittest.TestCase):
    def test_current_resolved_tag_and_constructor_literal_are_both_explicit_profiles(self):
        mode = healing.HealMode(1, 'BattleUnitControllerPvePlayerModule',
            'BattleUnitControllerPveOpponentModule', 'NoOpBattleView', 1,
            'RECENT_RECOVER_VALUE', 'health_steal_recovery')
        mode.validate()
        self.assertEqual(mode.health_recovery_immunity_tag, 'health_steal_recovery')
        replace(mode, health_recovery_immunity_tag='health_recovery').validate()

    def test_missing_or_malformed_resolved_tag_is_not_defaulted(self):
        mode = healing.HealMode(1, 'BattleUnitControllerPvePlayerModule',
            'BattleUnitControllerPveOpponentModule', 'NoOpBattleView', 1, 'RECENT_RECOVER_VALUE')
        for value in (None, '', 'bad\nkey', 'x' * 257, '\u017f'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                replace(mode, health_recovery_immunity_tag=value).validate()


if __name__ == '__main__':unittest.main()
