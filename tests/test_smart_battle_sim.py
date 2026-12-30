"""Local battle practice must never change eligibility, receipts or account state."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
from snapshot_native_fixture import NativeFixture, NOW
from test_war_automation import state
from test_fleet_energy import TARKIN, WINDU, SOFT, mission
from test_fleet_progression import Inventory
from protocol import decode, field
import account_updates
import events
import journey_combat
import journey_state
import practice_battle as pb
import practice_lineups as pl
import smart
import smart_battle_sim as sim
import smart_snapshot
import war


def actor(base='VADER', level=65, stars=5, gear=7):
    name = base + ':' + pl.RARITIES[stars]
    return field(1, 'private-unit-' + base) + field(2, name) + field(8, stars) + field(9, level) + field(19, gear)


def enemy(base='BIGGSDARKLIGHTER', level=30, gear=3):
    name = base + ':THREE_STAR'
    stats = field(8, level) + field(9, gear) + field(13, name) + field(15, 1)
    return field(1, 'private-enemy-' + base) + field(2, name) + field(6, stats)


def saved(base, hp, turn=0, fled=False, current=0, maximum=0):
    return (field(1, 'private-unit-' + base) + field(5, str(hp)) + field(8, current)
            + field(9, '50') + field(10, str(turn)) + field(11, maximum) + field(12, int(fled)))


def snapshot(done=0, enabled=False, opponents=None, held=()):
    initial = state(done, sim=enabled)
    row = decode(initial[35][0])
    if done < 12:
        if opponents is None:
            opponents = [enemy()]
        opp = field(1, 'private-account') + field(2, 'private-opponent-name')
        opp += field(4, b''.join(field(1, raw) for raw in opponents))
        row[2][2*done] += field(6, opp)
    row[3] = list(held)
    initial[35] = [smart_snapshot.encode(row)]
    initial[5] = [field(1, actor()) + field(1, actor('BOBAFETT'))]
    return initial


class PracticeSession(NativeFixture):
    def __init__(self):
        super().__init__()
        self.level = 65

    def initial(self):
        result = super().initial()
        data = snapshot()
        result[5][0] += data[5][0]
        result[35] = data[35]
        result[33].extend(data.get(33, []))
        return result

    def rpc(self, service, method, payload=b''):
        if method != 'GetInitialData':
            raise AssertionError('Unexpected live action ' + method)
        return super().rpc(service, method, payload)


PROFILE = dict(level=65, serverTime=NOW, currencies=[])


class SmartPractice(unittest.TestCase):
    def setUp(self):
        sim._cache.clear()

    def test_real_smart_loop_only_reads_and_reports_independently(self):
        session = PracticeSession()
        before = session.initial()
        with (patch.object(account_updates, 'publish'), patch.object(account_updates, 'publish_projection'),
              patch.object(account_updates, 'operation_scope', return_value='practice-fixture')):
            _, result = smart.run(session, dict(steps=['galacticWar'], autoEnergyRefills=False,
                                  crystalLimit=0, autoResources=False), lambda _: None)
        self.assertIsNone(result['error'], result)
        self.assertEqual(session.calls, ['GetInitialData', 'GetInitialData'])
        self.assertEqual(session.initial(), before)
        self.assertEqual(result['crystalsSpent'], 0)
        self.assertFalse(result.get('rewards'))
        self.assertEqual(result['details']['Galactic War']['sims'], 0)
        self.assertEqual(next(r for r in result['results'] if r['activity']=='Galactic War')['status'], 'waiting')
        item, = result['battleSimulations']
        self.assertEqual(item['mode'], 'opponent')
        self.assertEqual(item['comparisons'][0]['wins'], pb.TRIALS)
        self.assertEqual(war.war_quotes(session._initial, NOW)[0]['battlesCompleted'], 0)

    def test_map_status_and_step_selection_prevent_unnecessary_trials(self):
        for data, steps in [(snapshot(done=12), sim.STEPS), (snapshot(enabled=True), sim.STEPS),
                            (snapshot(), ['ships']), (snapshot(), [])]:
            with self.subTest(steps=steps), patch.object(pb, 'compare') as compare:
                self.assertEqual(sim.forecasts(data, PROFILE, steps), [])
                compare.assert_not_called()
        self.assertFalse(sim.forecasts({35:snapshot()[35]}, PROFILE))

    def test_current_node_only_no_private_names_or_instance_ids_in_results(self):
        data = snapshot(done=7)
        original = copy.deepcopy(data)
        row, = sim.forecasts(data, PROFILE)
        self.assertEqual(row['nextBattle'], 8)
        self.assertEqual(row['opponents'], ['Biggs Darklighter'])
        self.assertEqual(data, original)
        self.assertNotIn('private-', json.dumps(row))
        self.assertNotIn('private-', repr(sim._cache))
        self.assertNotIn('rewards', row)
        self.assertNotIn('sims', row)
        row['comparisons'].clear()
        self.assertTrue(sim.forecasts(data, PROFILE)[0]['comparisons'])
        fresh = snapshot(done=7, opponents=[enemy('VADER')])
        self.assertEqual(sim.forecasts(fresh, PROFILE)[0]['opponents'], ['Darth Vader'])
        for opponents in ([], [enemy(), field(2, 'UNKNOWN')]):
            case = snapshot(done=7, opponents=opponents)
            result, = sim.forecasts(case, PROFILE)
            self.assertEqual(result['mode'], 'benchmark')
            self.assertEqual(result['opponents'], result['comparisons'][0]['lineup'])

    def test_retained_health_meter_cooldowns_and_fresh_health_sentinel(self):
        stats = {'1':8000, '28':4000}
        raw = saved('VADER', '35.5', 75) + field(6, field(1,'special')+field(2,2))
        state = pl._pool_state(journey_state.unit_state(raw), stats)
        self.assertEqual((state['currentHealth'], state['currentProtection']), (2840, 2000))
        self.assertEqual(state['cooldowns'], {'special':2})
        self.assertEqual(state['turnPercent'], 75)
        f = pl._owned(actor(), {}, 1, journey_state.unit_state(saved('VADER', 100, 75)))
        unit = f.spawn('a', 'player')
        self.assertEqual(unit.speed_fill, 750)
        self.assertEqual(unit.health, unit.stat(1))
        state = pl._pool_state(journey_state.unit_state(saved('VADER', 75, current=6000, maximum=8000)), stats)
        self.assertEqual(state['currentHealth'], 6000)
        self.assertRaises(ValueError, pl._pool_state, journey_state.unit_state(saved('VADER', 101)), stats)

    def test_fallen_and_fled_units_are_excluded_and_not_replaced_by_enemies(self):
        for state_row in (saved('VADER', 0), saved('VADER', 95, fled=True), saved('VADER', 100, maximum=500)):
            data = snapshot(held=[state_row])
            row, = sim.forecasts(data, PROFILE)
            self.assertEqual(row['comparisons'][0]['lineup'], ['Boba Fett'])
        self.assertEqual(sim.forecasts(snapshot(held=[saved('VADER',0), saved('BOBAFETT',0)]), PROFILE)[0]['mode'],
                         'unavailable')

    def test_failed_estimate_does_not_leak_or_prevent_another_estimate(self):
        data = snapshot()
        data[62] = [mission(TARKIN, 3)]
        with patch.object(sim, '_galactic', side_effect=RuntimeError('private-value')):
            rows = sim.forecasts(data, PROFILE)
        self.assertEqual(len(rows), 2)
        self.assertNotIn('private-value', json.dumps(rows))
        self.assertTrue(all(r['mode']=='unavailable' for r in rows))

    def test_unlocked_fleet_training_uses_free_blueprints_without_crafting(self):
        ships = ['CAPITALJEDICRUISER','JEDISTARFIGHTERCONSULAR','TIEBOMBERIMPERIAL','GHOST','XWINGRED3']
        crew = {base for ship in ships for base in events.UNITS[ship]['crew']}
        inventory = Inventory(ships, crew)
        data = inventory._initial
        data[62] = [mission(WINDU, 3), mission(TARKIN, 3), mission(SOFT, 3)]
        before = copy.deepcopy(data)
        row, = sim.forecasts(data, inventory.account(), ['ships'])
        self.assertIn('Tarkin', row['label'])
        self.assertEqual(row['mode'], 'benchmark')
        self.assertEqual(len(row['projected']), 5)
        self.assertEqual(len(row['reserves']), 1)
        self.assertTrue(row['comparisons'][0]['reserveCalls'])
        self.assertEqual(data, before)
        self.assertFalse(inventory.calls)
        data[62] = [mission(TARKIN, 7), mission(WINDU, 3)]
        self.assertIn('Windu', sim.forecasts(data, PROFILE)[0]['label'])
        data[62] = [mission(SOFT, 7)]
        self.assertFalse(sim.forecasts(data, PROFILE))
        data[62] = [mission(SOFT, 3)]
        self.assertFalse(sim.forecasts(data, dict(PROFILE, level=59)))
        self.assertIn('Fleet Battles', sim.forecasts(data, PROFILE)[0]['label'])

    def test_enemy_remaining_after_previous_attempt_and_inconsistent_nodes(self):
        down = enemy('VADER') + field(15, saved('VADER', 0))
        left = enemy('BOBAFETT') + field(15, saved('BOBAFETT', 50, fled=True))
        survivor = enemy() + field(15, saved('BIGGSDARKLIGHTER', 65))
        row, = sim.forecasts(snapshot(opponents=[down,left,survivor]), PROFILE)
        self.assertEqual(row['opponents'], ['Biggs Darklighter'])
        self.assertEqual(row['mode'], 'opponent')
        self.assertFalse(sim.forecasts(snapshot(opponents=[down,left]), PROFILE))
        self.assertFalse(sim.forecasts(snapshot(opponents=[enemy(), enemy()]), PROFILE))
        self.assertFalse(sim.forecasts(snapshot(enabled=True), PROFILE))

    def test_slow_weak_squad_can_lose_and_timed_out_trials_are_draws(self):
        weak = pl._owned(actor('BOBAFETT',level=1,stars=1,gear=1), {}, 1, None)
        strong = pl.opponent(enemy('VADER', level=80, gear=10))
        result = pb.compare([[weak]], [strong])
        self.assertEqual(result[0]['wins'], 0)
        self.assertEqual(result[0]['draws'], 0)
        self.assertEqual(pb.trial([weak], [strong], 43, max_turns=1)['outcome'], 'loss')
        self.assertEqual(pb.trial([strong], [strong], 43, max_turns=1)['outcome'], 'draw')
        self.assertEqual(pb.compare([[weak]], [strong]), result)

    def test_uses_the_journey_runtime_and_correct_ship_mitigation(self):
        from dataclasses import replace
        from journey_damage import mitigation
        pilot = decode(actor('BIGGSDARKLIGHTER', level=50, stars=5, gear=6))
        fighter = pl._owned(actor('XWINGRED3', level=55, stars=4, gear=1), {'BIGGSDARKLIGHTER':pilot}, 1, None)
        # Level 50 five-star gear 6 pilot = 219+1013+828 crew rating, then
        # four-star ship multiplier 1.15 and the local ship contribution table.
        self.assertEqual([fighter.stats[i] for i in ('1','28','5','6','8')], [23809,8851,122,2368,207])
        self.assertGreater(fighter.moves['basicability_xwingred3']['factor'], 10000)
        with patch.object(journey_combat, 'mitigation', wraps=mitigation) as fn:
            pb.trial([fighter], [fighter], 101)
        self.assertGreater(fn.call_count, 0)
        self.assertTrue(all(call.kwargs['combat_type']==2 for call in fn.call_args_list))
        self.assertRaises(ValueError, pb.trial, [replace(fighter, role=3)], [fighter], 42)
        self.assertRaises(ValueError, pl._owned, actor('XWINGRED3'), {}, 1, None)

    def test_cooldown_prevents_firing_on_first_turn_and_initial_meter_is_preserved(self):
        from dataclasses import replace
        unit = pl._owned(actor(), {}, 1, None)
        basic = pb.moves('unknown',1,1,1,{})['practice-basic']
        power = dict(basic, factor=20000, cooldown=3)
        actor1 = replace(unit, moves=dict(power=power, basic=basic),
                         retained=dict(cooldowns={'power':2}, turnPercent=100))
        actor2 = replace(unit, moves=dict(basic=basic))
        with patch.object(pb, '_strike', wraps=pb._strike) as strike:
            pb.trial([actor1], [actor2], 37, max_turns=1)
        self.assertEqual(strike.call_args.args[2].side, 'player')
        self.assertEqual(strike.call_args.args[4], 'basic')
        self.assertEqual(actor1.retained['cooldowns']['power'], 2)


if __name__ == '__main__':
    unittest.main()
