import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))

from protocol import field
from questcombat import EFFECT_ABILITIES, OBJECTIVE_EFFECTS, effect_counter, stats


class QuestEffectAliasTests(unittest.TestCase):
    def test_every_player_label_resolves_to_a_native_ability_counter(self):
        for label, (tag, _) in OBJECTIVE_EFFECTS.items():
            with self.subTest(label=label):
                self.assertTrue(EFFECT_ABILITIES.get(tag), f'{tag} has no native ability source')
                self.assertEqual(effect_counter(label)[0], tag)

    def test_aliases_serialize_the_mapped_native_counter(self):
        for label, (tag, _) in OBJECTIVE_EFFECTS.items():
            with self.subTest(label=label):
                row = dict(kind='effect-attempt', tag=tag, category='fixture', remaining=5)
                self.assertIn(field(3, field(1, tag) + field(2, 5)), stats(row))


if __name__ == '__main__':
    unittest.main()
