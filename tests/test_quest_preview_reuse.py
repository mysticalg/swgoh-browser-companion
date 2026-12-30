"""Same-preview quest preparation with native fixtures and no saved sessions."""
import ast
import copy
import sys
import types
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

# Install before every project import, including transitively imported modules.
store = types.ModuleType('session_store')
store.StoreError = type('StoreError', (RuntimeError,), {})
def prohibited(*args, **kwargs):
    raise AssertionError('Preview fixtures must not access saved sessions')
for name in ('load', 'save', 'save_if_absent', 'forget', 'list_accounts', 'available'):
    setattr(store, name, prohibited)
store.normalize_ally_code = lambda value: str(value).replace('-', '') if value is not None else None
sys.modules['session_store'] = store
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'helper'))

import objectives
import questcombat
import quest_requirements
import upgrades
from protocol import field


def unit(base, *, identity=None, stars=7, level=1, gear=1, relic=2):
    return (field(1, identity or base.lower()) + field(2, base + ':SEVEN_STAR')
            + field(8, stars) + field(9, level) + field(10, 0)
            + field(19, gear) + field(22, field(1, relic)))


def quote_fixture(*, gear=1, skill=3, shards=15, now=100, level=85):
    inventory = b''.join(field(1, row) for row in (
        unit('WICKET', identity='superseded', gear=5), unit('WICKET'),
        unit('VADER', gear=13, level=85), unit('AHSOKATANO', stars=1)))
    for name, quantity in [('gear-a', 99), ('gear-a', gear), ('gear-b', 2)]:
        inventory += field(10, field(1, name) + field(2, quantity))
    for name, quantity in [('abilitymat-fixture', 99), ('abilitymat-fixture', skill),
                           ('train-fixture', 1), ('unitshard_AHSOKATANO', shards)]:
        inventory += field(5, field(1, name) + field(2, quantity))
    initial = {5: [inventory]}
    profile = dict(serverTime=now, level=level, currencies=[dict(type=1, quantity=1000)],
                   roster=[dict(definition='WICKET', stars=7, relic=0),
                           dict(definition='VADER', stars=7, relic=0),
                           dict(definition='AHSOKATANO', stars=1, relic=0)])
    return initial, profile


GEAR = dict(base='WICKET', name='Wicket', kind='gear', target=2, slotCounter=True,
            questCounter=dict(id='slot', current=0, target=2))
TRAIN = dict(base='WICKET', name='Wicket', kind='level', target=2)
RELIC = dict(base='VADER', name='Vader', kind='relic', target=1)
PROMOTE = dict(base='AHSOKATANO', name='Ahsoka', kind='star', target=2)
REQUIREMENTS = [GEAR, TRAIN, RELIC, PROMOTE]
GOALS = [dict(id='fixture-gear', requirements=[GEAR]),
         dict(id='fixture-training', requirements=[TRAIN]),
         dict(id='fixture-relic', requirements=[RELIC])]


class QuestPreviewReuse(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        enter = self.stack.enter_context
        equipment = {name: dict(level=1, rarity=0) for name in ('gear-a', 'gear-c', 'gear-d', 'gear-e', 'gear-f', 'gear-g')}
        enter(patch.object(upgrades, 'DATA', dict(
            units={'WICKET': {'1': list(equipment)}}, equipment=equipment,
            relicRecipes={'1': [dict(type=3, id='GRIND', minQuantity=100, maxQuantity=100),
                                dict(type=7, id='abilitymat-fixture', minQuantity=2, maxQuantity=2)]})))
        enter(patch.object(upgrades.traincraft, 'DATA', dict(
            promotionChains={'AHSOKATANO': {str(star): dict(materials=[dict(id='unitshard_AHSOKATANO', quantity=10)]) for star in range(1, 7)}},
            xpTables={'fixture-xp': {'0': 0, '1': 10, '2': 20}}, unitXpTables={'WICKET': 'fixture-xp'},
            trainingMaterials={'train-fixture': dict(type=2, xp=10)}, trainingMultipliers={'character': 1, 'ship': 1},
            gearRecipes={'gear-a': 'recipe-a'}, recipes={'recipe-a': dict(id='recipe-a', unlockLevel=0,
                result=dict(minQuantity=1, maxQuantity=1), ingredients=[
                    dict(type=11, id='gear-b', minQuantity=2, maxQuantity=2),
                    dict(type=7, id='abilitymat-fixture', minQuantity=3, maxQuantity=3),
                    dict(type=3, id='GRIND', minQuantity=50, maxQuantity=50)])})))
        enter(patch.object(upgrades.legends, 'GOALS', GOALS))
        enter(patch.object(objectives, 'upgrade_targets', return_value=REQUIREMENTS))

    def test_shared_quote_indices_preserve_costs_and_independent_allocations(self):
        initial, profile = quote_fixture()
        expected = {goal['id']: upgrades.quotes(initial, profile, goal['id']) for goal in GOALS}
        expected['QUESTS'] = upgrades.quotes(initial, profile, 'QUESTS')
        prepared = {}
        prepare = upgrades._quote_inputs
        with patch.object(upgrades, '_quote_inputs', wraps=prepare) as builds:
            actual = {goal['id']: upgrades.quotes(initial, profile, goal['id'], _prepared=prepared) for goal in GOALS}
            before = copy.deepcopy(prepared)
            actual['QUESTS'] = upgrades.quotes(initial, profile, 'QUESTS', _prepared=prepared)
        self.assertEqual(builds.call_count, 1)
        self.assertEqual(actual, expected)
        self.assertEqual(prepared, before)
        rows = actual['QUESTS']
        self.assertEqual([row['kind'] for row in rows], ['gear-slot', 'training', 'relic', 'star'])
        self.assertEqual([row['credits'] for row in rows], [0, 10, 100, 0])
        self.assertEqual(rows[0]['unitId'], 'wicket')  # last duplicate native unit
        self.assertFalse(rows[0]['gearBatchAllowed'])
        self.assertEqual(rows[2]['materials'], [dict(id='abilitymat-fixture', quantity=2)])
        self.assertEqual((rows[3]['target'], rows[3]['materials']), (2, [dict(id='unitshard_AHSOKATANO', quantity=10)]))
        rows[0]['equipment'][0]['quantity'] = 999
        rows[2]['materials'][0]['quantity'] = 999
        self.assertEqual(prepared, before)
        self.assertEqual(upgrades.quotes(initial, profile, 'QUESTS', _prepared=prepared), expected['QUESTS'])

    def test_changed_gear_skill_shard_and_level_inputs_are_fresh_each_build(self):
        cases = [(dict(), ['gear-slot', 'training', 'relic', 'star']),
                 (dict(gear=0), ['craft', 'training', 'relic', 'star']),
                 (dict(gear=0, skill=1, shards=0, level=1), []),
                 (dict(gear=1, skill=2, shards=25, now=200), ['gear-slot', 'training', 'relic', 'star'])]
        previous = None
        for options, kinds in cases:
            with self.subTest(options=options):
                initial, profile = quote_fixture(**options)
                original = copy.deepcopy((initial, profile))
                prepared = {}
                actual = upgrades.quotes(initial, profile, 'QUESTS', _prepared=prepared)
                self.assertEqual(actual, upgrades.quotes(initial, profile, 'QUESTS'))
                self.assertEqual([row['kind'] for row in actual], kinds)
                self.assertEqual((initial, profile), original)
                if options.get('shards') == 25:self.assertEqual(actual[-1]['target'], 3)
                if previous is not None:self.assertNotEqual(actual, previous)
                previous = actual

    def test_empty_inputs_and_invalid_goal_preserve_default_behavior(self):
        initial, profile, prepared = {}, dict(roster=[]), {}
        with patch.object(upgrades, '_quote_inputs', side_effect=AssertionError('Prepared before goal validation')):
            with self.assertRaisesRegex(ValueError, 'Choose a Galactic Legend'):
                upgrades.quotes(initial, profile, 'unknown', _prepared=prepared)
        self.assertEqual(prepared, {})
        self.assertEqual(upgrades.quotes(initial, profile, 'QUESTS', requirements=[], _prepared=prepared), [])
        self.assertEqual(upgrades.quotes(initial, profile, 'QUESTS', requirements=[]), [])
        self.assertEqual(prepared['inputs'], ({}, {}, {}, {}))

    def test_actual_enrich_creates_one_quote_memo_and_discards_it_after_build(self):
        source = ast.parse((ROOT / 'helper' / 'actions.py').read_text(encoding='utf-8'))
        function = next(node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == 'enrich')
        stub = lambda *args, **kwargs: {}
        namespace = dict(upgrades=upgrades,
            preview_profile=types.SimpleNamespace(measure=lambda name, callback, *args, **kwargs: callback(*args, **kwargs)),
            smart=types.SimpleNamespace(SNAPSHOT_POLICY='fixture', relic_plan=stub),
            galactic_power=types.SimpleNamespace(attach=stub),
            protocol=types.SimpleNamespace(first=lambda *args: b'', decode=lambda _: {}, text=lambda *args: ''),
            free_rewards=types.SimpleNamespace(filter_unavailable=stub), era_arena=types.SimpleNamespace(status=stub),
            coliseum=types.SimpleNamespace(status=stub),modmanage=types.SimpleNamespace(storage_summary=stub),
            fleet=types.SimpleNamespace(overview=stub, blueprints=stub, readiness=stub), war=types.SimpleNamespace(war_quotes=stub),
            smart_battle_sim=types.SimpleNamespace(forecasts=stub),
            guild=types.SimpleNamespace(overview=stub), farming=types.SimpleNamespace(nodes=stub, refill_quote=stub),
            shop=types.SimpleNamespace(offers=stub), conquest=types.SimpleNamespace(overview=stub),
            legends=types.SimpleNamespace(plans=stub, GOALS=GOALS), objectives=types.SimpleNamespace(overview=stub),
            questcombat=types.SimpleNamespace(conditions=stub))
        exec(compile(ast.Module(body=[function], type_ignores=[]), 'actions.py', 'exec'), namespace)
        prepare, quote = upgrades._quote_inputs, upgrades.quotes
        with patch.object(upgrades, '_quote_inputs', wraps=prepare) as builds, patch.object(upgrades, 'quotes', wraps=quote) as calls:
            outputs = []
            for options in ({}, dict(gear=0, skill=1, shards=0)):
                initial, profile = quote_fixture(**options)
                namespace['enrich'](initial, profile)
                outputs.append(profile['questUpgradePreview'])
        self.assertEqual(builds.call_count, 2)
        memos = [call.kwargs['_prepared'] for call in calls.call_args_list]
        self.assertTrue(all(memo is memos[0] for memo in memos[:4]))
        self.assertTrue(all(memo is memos[4] for memo in memos[4:]))
        self.assertIsNot(memos[0], memos[4])
        self.assertEqual([row['kind'] for row in outputs[0]], ['gear-slot', 'training', 'relic', 'star'])
        self.assertEqual([row['kind'] for row in outputs[1]], ['training'])


class CombatCollectionReuse(unittest.TestCase):
    @staticmethod
    def legacy_conditions():
        # Restore just the pre-optimization repeated lookup, retaining the real
        # parser and row construction as a full-output equivalence oracle.
        source = ast.parse((ROOT / 'helper' / 'questcombat.py').read_text(encoding='utf-8'))
        function = copy.deepcopy(next(node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == 'conditions'))
        class Repeated(ast.NodeTransformer):
            def visit_Call(self, node):
                self.generic_visit(node)
                if isinstance(node.func, ast.Name) and node.func.id == 'collection_count':
                    node.func.id = 'collected'
                    node.args.insert(0, ast.Name(id='initial', ctx=ast.Load()))
                return node
        function = Repeated().visit(function)
        namespace = dict(questcombat.__dict__)
        exec(compile(ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[])), 'legacy_conditions.py', 'exec'), namespace)
        return namespace['conditions']

    def test_totals_sum_duplicate_shards_and_rarity_once_and_refresh_next_call(self):
        candidates = [dict(id='combat', claimed=False, ready=False, current=0, target=10,
            description='Defeat 10 Imperial Stormtroopers with any version of Fixture Hero present.',
            shardRequirements=[dict(base='A', quantity=20), dict(base='B', quantity=30)])]
        catalogue = dict(units={'A': dict(name='Alpha', categories=['selftag_a']),
                                'B': dict(name='Beta', categories=['selftag_b'])})
        profile = dict(serverTime=100, roster=[])
        with patch.object(questcombat, 'candidates', return_value=candidates), patch.object(questcombat, 'DATA', catalogue), patch.dict(questcombat.UNIT_VERSION_BASES, {'fixture hero': ('A', 'B')}):
            legacy = self.legacy_conditions()
            initial = {5: [field(1, unit('A', stars=1))
                + field(5, field(1, 'unitshard_A') + field(2, 3))
                + field(5, field(1, 'unitshard_A') + field(2, 4))
                + field(5, field(1, 'unitshard_B') + field(2, 20))]}
            totals = quest_requirements.collection_totals
            with patch.object(quest_requirements, 'collection_totals', wraps=totals) as repeated:
                expected = legacy(initial, profile)
            self.assertGreater(repeated.call_count, 4)
            with patch.object(questcombat, 'collection_totals', wraps=totals) as prepared:
                actual = questcombat.conditions(initial, profile)
            self.assertEqual(prepared.call_count, 1)
            self.assertEqual(actual, expected)
            self.assertEqual(actual[0]['base'], 'B')
            self.assertIn('Alpha shards; 17 collected', actual[0]['claimReason'])
            self.assertIn('Beta shards; 20 collected', actual[0]['claimReason'])
            # Mutating this same native snapshot object still starts new totals.
            initial[5] = [field(1, unit('A', stars=2)) + field(5, field(1, 'unitshard_A') + field(2, 30))]
            changed = questcombat.conditions(initial, dict(profile, serverTime=200))
            self.assertEqual(changed, legacy(initial, dict(profile, serverTime=200)))
            self.assertEqual(changed[0]['base'], 'A')
            self.assertNotIn('Alpha shards', changed[0]['claimReason'])
            self.assertIn('Beta shards; 0 collected', changed[0]['claimReason'])

    def test_totals_remain_lazy_for_empty_or_shardless_conditions(self):
        profile = dict(serverTime=1, roster=[dict(definition='WICKET')])
        row = dict(id='combat', claimed=False, ready=False, current=0, target=1,
                   description='Win with Wicket present.', shardRequirements=[])
        with patch.object(questcombat, 'collection_totals', side_effect=AssertionError('Unused collection decoded')):
            with patch.object(questcombat, 'candidates', return_value=[]):
                self.assertEqual(questcombat.conditions({5: [b'\xff']}, profile), [])
            with patch.object(questcombat, 'candidates', return_value=[row]):
                self.assertEqual(len(questcombat.conditions({5: [b'\xff']}, profile)), 1)


if __name__ == '__main__':
    unittest.main()
