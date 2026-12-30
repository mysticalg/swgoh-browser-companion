"""Same-build preview reuse with real native node/offer decoding and no vault."""
import copy
import sys
import types
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

# This guard precedes every project import, including the action registry.
store = types.ModuleType('session_store')
store.StoreError = type('StoreError', (RuntimeError,), {})
def prohibited(*args, **kwargs):
    raise AssertionError('Preview fixtures must not access saved sessions')
for name in ('load', 'save', 'save_if_absent', 'forget', 'list_accounts', 'available'):
    setattr(store, name, prohibited)
store.normalize_ally_code = lambda value: str(value).replace('-', '') if value is not None else None
sys.modules['session_store'] = store
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))

import actions
import farming
import legends
import shop
import smart
from protocol import field

NODE = 'C01L:M01:N01:4:1'
MATERIAL = 'fixture-relic-material'
GOAL = dict(id='FIXTURE_LEGEND', name='Fixture Legend', event='Fixture event',
            requirements=[dict(base='VADER', name='Darth Vader', kind='star', target=7)])

def fixture(*, now=100, cap=0, purchases=0, material=7, shards=0, stars=3,
            offer_end=180, purchased=False):
    identifier = field(1, 'C01L') + field(2, 'M01') + field(3, 'N01') + field(4, 4) + field(5, '1')
    materials = field(5, field(1, MATERIAL) + field(2, material))
    materials += field(5, field(1, 'unitshard_VADER') + field(2, shards))
    cost = field(1, 'GRIND') + field(2, 3) + field(4, 1000) + field(5, 1000)
    reward = field(1, MATERIAL) + field(2, 7) + field(4, 5) + field(5, 5)
    offer = field(12, 'fixture-offer') + field(13, reward) + field(14, cost)
    offer += field(16, offer_end) + field(17, int(purchased))
    initial = {
        5: [materials],
        18: [field(10, field(1, 2) + field(2, offer))],
        33: [field(1, 'fixture-cap') + field(2, cap) + field(4, 300) + field(5, 1),
             field(1, farming.REFILL_CAPS[1]) + field(3, purchases) + field(4, 300) + field(5, 1)],
        62: [field(1, identifier) + field(2, 7)],
    }
    profile = dict(serverTime=now, level=85, freeClaims=[],
                   roster=[dict(definition='VADER', stars=stars, relic=0)],
                   currencies=[dict(type=1, quantity=2000)], energy=[])
    return initial, profile

class SameEnrichPlanReuse(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        enter = self.stack.enter_context
        mission = dict(campaign='C01L', map='M01', node='N01', mission='1', difficulty=4,
                       nameKey='Fixture node', grind=True, conditionalCost=False,
                       cap='fixture-cap', cooldown='',
                       cost=[dict(type=8, id='PVE', minQuantity=6, maxQuantity=6)])
        enter(patch.dict(farming.MISSIONS, {NODE: mission}, clear=True))
        enter(patch.dict(farming.DROPS, {NODE: ['Fixture relic', 'Darth Vader']}, clear=True))
        enter(patch.dict(farming.CATALOGUE['dailyCaps'], {
            'fixture-cap': dict(maxActions=10),
            farming.REFILL_CAPS[1]: dict(purchaseCost=[
                dict(type=3, id='PREMIUM', minQuantity=50, maxQuantity=50),
                dict(type=3, id='PREMIUM', minQuantity=100, maxQuantity=100)]),
        }))
        enter(patch.object(farming.energy_refills, 'filter_quote', side_effect=lambda quote, kind: quote))
        enter(patch.object(smart, 'RELICS', [dict(id=MATERIAL, name='Fixture relic')]))
        enter(patch.object(legends, 'GOALS', [GOAL]))
        # Keep the independent preview builders out of this focused fixture.
        for module, name, value in (
            (actions.galactic_power, 'attach', None),
            (actions.free_rewards, 'filter_unavailable', None),
            (actions.era_arena, 'status', {}),
            (actions.fleet, 'overview', {}),
            (actions.fleet, 'blueprints', []),
            (actions.fleet, 'readiness', {}),
            (actions.war, 'war_quotes', []),
            (actions.guild, 'overview', {}),
            (actions.conquest, 'overview', {}),
            (actions.upgrades, 'quotes', []),
            (actions.objectives, 'overview', []),
            (actions.questcombat, 'conditions', []),
        ):
            enter(patch.object(module, name, side_effect=lambda *args, value=value, **kwargs: copy.deepcopy(value)))

    def test_real_enrichment_matches_default_planners_and_rebuilds_changed_state(self):
        cases = [
            (dict(), False, 50, 1, 7, False, True),
            (dict(now=150, cap=10, purchases=1, material=0, shards=99999, offer_end=120), True, 100, 0, 0, False, False),
            (dict(now=310, cap=10, purchases=1, material=14, stars=7, offer_end=400, purchased=True), False, 50, 0, 14, True, False),
        ]
        previous = None
        for options, blocked, refill, offers, owned, met, needs_nodes in cases:
            with self.subTest(options=options):
                initial, profile = fixture(**options)
                before_initial, before_profile = copy.deepcopy(initial), copy.deepcopy(profile)
                expected_nodes = farming.nodes(initial, profile)
                expected_offers = shop.offers(initial, profile)
                expected_relic = smart.relic_plan(initial, profile)
                expected_goals = legends.plans(initial, profile)
                nodes_builder, offers_builder = farming.nodes, shop.offers
                with patch.object(farming, 'nodes', wraps=nodes_builder) as nodes_call, patch.object(shop, 'offers', wraps=offers_builder) as offers_call:
                    actual = copy.deepcopy(profile)
                    actions.enrich(initial, actual)
                self.assertEqual(nodes_call.call_count, 1)
                self.assertEqual(offers_call.call_count, 1)
                for key, expected in (('farming', expected_nodes), ('shopOffers', expected_offers),
                                      ('relicFarming', expected_relic), ('legendGoals', expected_goals)):
                    self.assertEqual(actual[key], expected, key)
                self.assertEqual(bool(actual['farming'][0]['blocked']), blocked)
                self.assertEqual(actual['farming'][0]['cost'], 6)
                self.assertEqual(actual['farming'][0]['refill']['price'], refill)
                self.assertEqual(actual['relicFarming'][0]['shopOffers'], offers)
                self.assertEqual(actual['relicFarming'][0]['owned'], owned)
                requirement = actual['legendGoals'][0]['requirements'][0]
                self.assertEqual(requirement['met'], met)
                self.assertEqual(bool(requirement['nodes']), needs_nodes)
                self.assertEqual(initial, before_initial)
                self.assertEqual(profile, before_profile)
                if previous is not None:
                    self.assertNotEqual(actual['relicFarming'], previous)
                previous = actual['relicFarming']

    def test_explicit_empty_views_are_used_without_rebuilding(self):
        initial, profile = fixture()
        with patch.object(farming, 'nodes', side_effect=AssertionError('Unexpected node rebuild')), patch.object(shop, 'offers', side_effect=AssertionError('Unexpected offer rebuild')):
            relics = smart.relic_plan(initial, profile, nodes=[], offers=[])
            goals = legends.plans(initial, profile, nodes=[])
        self.assertEqual(relics[0]['nodes'], [])
        self.assertEqual(relics[0]['shopOffers'], 0)
        self.assertEqual(goals[0]['requirements'][0]['nodes'], [])

    def test_consumers_preserve_shared_inputs_and_do_not_alias_result_nodes(self):
        initial, profile = fixture()
        nodes, offers = farming.nodes(initial, profile), shop.offers(initial, profile)
        original_nodes, original_offers = copy.deepcopy(nodes), copy.deepcopy(offers)
        relics = smart.relic_plan(initial, profile, nodes=nodes, offers=offers)
        goals = legends.plans(initial, profile, nodes=nodes)
        relics[0]['nodes'][0]['cost'] = 999
        goals[0]['requirements'][0]['nodes'][0]['name'] = 'changed display'
        self.assertEqual(nodes, original_nodes)
        self.assertEqual(offers, original_offers)

if __name__ == '__main__':
    unittest.main()
