import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_attack_registrations as registrations


class AttackRegistrationTests(unittest.TestCase):
    def test_allied_then_enemy_affected_only_enemy_attacker_registration(self):
        state = registrations.AttackRegistrations()
        state.select('actor', ['self', 'ally'], ['enemy2', 'enemy1'])
        self.assertEqual(state.affected_targets['actor'], ['self', 'ally', 'enemy2', 'enemy1'])
        self.assertEqual(state.attacking_units, {'enemy2': ['actor'], 'enemy1': ['actor']})
        self.assertTrue(state.inline_death_request_allowed('enemy1'))
        self.assertTrue(state.inline_death_request_allowed('unselected-dot-target'))

    def test_assist_window_closes_only_after_last_actual_attacker(self):
        state = registrations.AttackRegistrations()
        state.select('actor', [], ['enemy'])
        state.select('assist', [], ['enemy'])
        self.assertFalse(state.inline_death_request_allowed('enemy'))
        requests = []
        self.assertTrue(state.resolve('actor', 'enemy', 0, request_death=requests.append))
        self.assertEqual(requests, [])
        self.assertTrue(state.resolve('assist', 'enemy', 0, request_death=requests.append))
        self.assertEqual(requests, ['enemy'])
        # Native request is repeated even if Remove found no match. The unit
        # FSM itself ignores PlayDeath while dying/dead-idle.
        self.assertFalse(state.resolve('actor', 'enemy', 0, request_death=requests.append))
        self.assertEqual(requests, ['enemy', 'enemy'])

    def test_receive_post_effect_can_change_hp_before_removal_and_death_test(self):
        state = registrations.AttackRegistrations()
        state.select('actor', ['ally'], ['enemy'])
        hp = {'ally': 0, 'enemy': 0}
        seen = []
        def receive(actor, target):
            seen.append((target, tuple(state.attacking_units.get(target, ()))))
            if target == 'enemy':
                hp[target] = 1
        state.finish_targets('actor', receive_post_effect=receive, current_hp=hp.__getitem__,
                             request_death=lambda target: seen.append(('death', target)))
        self.assertEqual(seen, [('ally', ()), ('death', 'ally'), ('enemy', ('actor',))])
        self.assertEqual(state.affected_targets['actor'], ['ally', 'enemy'])

    def test_cross_result_overlap_and_list_duplicates_are_not_silently_deduplicated(self):
        state = registrations.AttackRegistrations()
        state.select('actor', ['overlap'], ['overlap'])
        self.assertEqual(state.affected_targets['actor'], ['overlap', 'overlap'])
        self.assertEqual(state.attacking_units['overlap'], ['actor'])
        state.attacking_units['overlap'].append('actor')
        state.resolve('actor', 'overlap', 0, request_death=lambda target: self.fail('too early'))
        self.assertEqual(state.attacking_units['overlap'], ['actor'])

    def test_reselection_clears_only_actor_affected_list(self):
        state = registrations.AttackRegistrations()
        state.select('actor', [], ['old'])
        state.select('actor', [], ['new'])
        self.assertEqual(state.affected_targets['actor'], ['new'])
        self.assertEqual(state.attacking_units, {'old': ['actor'], 'new': ['actor']})

    def test_unverified_target_enumeration_reentry_stays_guarded(self):
        state = registrations.AttackRegistrations()
        state.select('actor', [], ['enemy'])
        with self.assertRaises(registrations.UnsupportedAttackRegistration):
            state.finish_targets('actor', receive_post_effect=lambda actor, target: state.select(actor, [], []),
                                 current_hp=lambda target: 0, request_death=lambda target: None)
        with self.assertRaises(registrations.UnsupportedAttackRegistration):
            state.select('actor', [], ['duplicate', 'duplicate'])


if __name__ == '__main__':
    unittest.main()
