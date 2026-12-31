"""Offline owned-contract admission and exact saved-counter regressions.

The fake server credits only a correctly bound, count-one native report. It
does not establish that a live game evaluator accepts that report.
"""
import copy
import sys
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import bounty_contracts as contracts
import bounty_contract_preparation as preparation
import grand_arena_quests as gac
import job_control
import questcombat as combat
from protocol import decode, field, first, text, RpcError


PARENT = 'ANNIVERSARY_QUEST_5J'
QUEST = PARENT + '_1'
KEY = 'C01D:M01:N01:4:Mi01'
IDENTIFIER = b''.join(field(tag, value) for tag, value in enumerate(
    ('C01D', 'M01', 'N01', 4, 'Mi01'), 1))
NATIVE_TAGS = {'bobafett_bounty_speed', 'contract_complete',
               'quest_bobafett_contract', 'payout_active'}


def unit(base, identifier=None, *, leader=3, payout=None, level=85,
         rarity=1, gear=1):
    definition = base + (':ONE_STAR' if rarity == 1 else ':SEVEN_STAR')
    raw = (field(1, identifier or base.lower()) + field(2, definition)
           + field(8, rarity) + field(9, level) + field(19, gear))
    if base == contracts.BASE:
        if leader is not None:
            raw += field(16, field(1, contracts.LEADER_SKILL) + field(2, leader))
        if payout is not None:
            raw += field(16, field(1, contracts.PAYOUT_SKILL) + field(2, payout))
    return raw


def inventory(*units):
    return {5: [b''.join(field(1, raw) for raw in units)]}


def cell(identifier, definition, slot=0, kind=None):
    return (field(1, identifier) + field(2, definition) + field(3, slot)
            + field(12, (2 if slot == 0 else 1) if kind is None else kind))


def squad(*cells, kind=3):
    return field(4, kind) + b''.join(field(1, raw) for raw in cells)


def fixture(*, leader=3, payout=None):
    raw = [unit('BOBAFETT', leader=leader, payout=payout),
           unit('GREEDO'), unit('DENGAR')]
    initial = inventory(*raw)
    party = squad(*(cell(text(decode(value), 1), text(decode(value), 2), slot)
                    for slot, value in enumerate(raw)))
    return initial, party


def effects(raw):
    return {text(decode(value), 1): first(decode(value), 2)
            for value in decode(raw).get(3, [])}


class NativeAdmission(unittest.TestCase):
    def test_rank_five_uses_exact_owned_native_definition_and_base_payout(self):
        initial, party = fixture()
        before = copy.deepcopy(initial)
        planned = contracts.plan(initial)
        self.assertTrue(planned['eligible'], planned)
        self.assertEqual((planned['unitId'], planned['definition']),
                         ('bobafett', 'BOBAFETT:ONE_STAR'))
        self.assertEqual((planned['leaderTier'], planned['displayRank']), (3, 5))
        self.assertEqual(planned['payoutTier'], -1)
        proof = contracts.squad_proof(initial, party, planned)
        self.assertTrue(proof['squadVerified'])
        self.assertEqual(contracts.effect_stats(proof, party),
                         {tag: 1 for tag in NATIVE_TAGS})
        self.assertEqual(initial, before)
        self.assertTrue(planned['savedProgressRequired'])
        self.assertFalse(planned['serverEvaluatorKnown'])

    def test_no_leader_rank_four_and_unknown_held_ranks_fail_closed(self):
        for rank in (None, 2, 99):
            with self.subTest(rank=rank):
                initial, party = fixture(leader=rank)
                self.assertFalse(contracts.plan(initial)['eligible'])
                self.assertIsNone(contracts.squad_proof(initial, party))
        initial, party = fixture(payout=99)
        self.assertFalse(contracts.plan(initial)['eligible'])
        self.assertIsNone(contracts.squad_proof(initial, party))

    def test_present_native_payout_tiers_zero_and_one_remain_supported(self):
        for rank in (0, 1):
            with self.subTest(rank=rank):
                initial, party = fixture(payout=rank)
                planned = contracts.plan(initial)
                self.assertTrue(planned['eligible'], planned)
                self.assertEqual(planned['payoutTier'], rank)
                self.assertEqual(set(contracts.effect_stats(
                    contracts.squad_proof(initial, party), party)), NATIVE_TAGS)

    def test_native_reference_and_skill_tier_gates_are_checked(self):
        initial, _ = fixture()
        catalogue = contracts.data()
        definition = 'BOBAFETT:ONE_STAR'
        for reference_kind in ('skillReferences', 'abilityReferences'):
            metadata = copy.deepcopy(catalogue['unit'][definition])
            reference_id = (contracts.LEADER_SKILL if reference_kind == 'skillReferences'
                            else contracts.LEADER_ABILITY)
            next(row for row in metadata[reference_kind]
                 if row['id'] == reference_id)['requiredTier'] = 12
            with self.subTest(reference=reference_kind), patch.dict(
                    catalogue['unit'], {definition: metadata}):
                self.assertFalse(contracts.plan(initial)['eligible'])
        skill = copy.deepcopy(catalogue['skill'][contracts.LEADER_SKILL])
        skill['tier'][3]['requiredUnitLevel'] = 86
        with patch.dict(catalogue['skill'], {contracts.LEADER_SKILL: skill}):
            self.assertFalse(contracts.plan(initial)['eligible'])

    def test_leader_must_use_the_exact_owned_uid_definition_and_position(self):
        initial, party = fixture()
        cells = decode(party)[1]
        bad_parties = [
            squad(cell('unowned', 'BOBAFETT:ONE_STAR')),
            squad(cell('bobafett', 'BOBAFETT:SEVEN_STAR')),
            squad(cell('bobafett', 'BOBAFETT:ONE_STAR', 1)),
            squad(cell('greedo', 'GREEDO:ONE_STAR'),
                  cell('bobafett', 'BOBAFETT:ONE_STAR', 1)),
            squad(cell('bobafett', 'BOBAFETT:ONE_STAR', kind=1)),
            squad(cells[0], cell('greedo', 'GREEDO:ONE_STAR', 1, kind=2)),
            squad(*cells, kind=4),
        ]
        for party in bad_parties:
            with self.subTest(party=party.hex()):
                self.assertIsNone(contracts.squad_proof(initial, party))

    def test_entire_party_must_be_owned_bounty_hunters(self):
        initial, party = fixture()
        self.assertIsNotNone(contracts.squad_proof(initial, party))
        raw = unit('VADER')
        initial[5][0] += field(1, raw)
        unrelated = squad(*decode(party)[1], cell('vader', 'VADER:ONE_STAR', 3))
        self.assertIsNone(contracts.squad_proof(initial, unrelated))
        unowned = squad(*decode(party)[1], cell('bossk', 'BOSSK:ONE_STAR', 3))
        self.assertIsNone(contracts.squad_proof(initial, unowned))

    def test_duplicate_owned_uids_party_uids_and_slots_are_ambiguous(self):
        initial, party = fixture()
        cells = decode(party)[1]
        for bad_party in (squad(*cells, cell('bobafett', 'BOBAFETT:ONE_STAR', 3)),
                          squad(cells[0], cell('greedo', 'GREEDO:ONE_STAR', 0))):
            self.assertIsNone(contracts.squad_proof(initial, bad_party))
        initial[5][0] += field(1, unit('BOBAFETT'))
        self.assertFalse(contracts.plan(initial)['eligible'])
        self.assertIsNone(contracts.squad_proof(initial, party))

    def test_proof_cannot_be_reused_for_another_squad_rank_or_catalogue(self):
        initial, party = fixture()
        planned = contracts.plan(initial)
        proof = contracts.squad_proof(initial, party, planned)
        alternate = squad(decode(party)[1][0])
        with self.assertRaises(ValueError):
            contracts.effect_stats(proof, alternate)
        changed, _ = fixture(leader=4)
        self.assertIsNone(contracts.squad_proof(changed, party, planned))
        for changes in ({'counterAmount': 10}, {'counterTag': 'contract_reward'},
                        {'sourceVersion': 'stale'}, {'squadVerified': False}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                contracts.effect_stats(dict(proof, **changes), party)
        with self.assertRaises(ValueError):
            contracts.effect_stats(planned, party)


class Server:
    """Independent saved counter; no local projection can credit the fixture."""
    def __init__(self, *, saved=0, ally='111222333'):
        self._initial, self.party = fixture()
        self._initial[62] = [field(1, IDENTIFIER) + field(2, 7)]
        self.saved = saved
        self.calls = []
        self.account_reads = []
        self.credit = True
        self.lost_finish = False
        self.missing_counter = False
        self.changed_target = False
        self.started_party = None
        self.profile = dict(allyCode=ally, serverTime=1, level=85,
                            roster=[dict(definition=base, level=85, stars=1, gear=1)
                                    for base in ('BOBAFETT', 'GREEDO', 'DENGAR')],
                            energy=[dict(type=1, current=1000)], currencies=[])
        self.account()

    def account(self, **kwargs):
        self.account_reads.append(self.saved)
        self._initial[21] = [field(1, PARENT) + field(2, int(self.saved >= 100)) + field(3, 1)]
        if not self.missing_counter:
            self._initial[21].append(field(1, QUEST) + field(2, self.saved)
                                     + field(3, 101 if self.changed_target else 100))
        return copy.deepcopy(self.profile)

    def active(self):
        return True

    def rpc(self, service, method, payload=b''):
        self.calls.append((service, method, payload))
        if service != 'BattleRpc':
            raise AssertionError('Unexpected offline service ' + service)
        if method == 'BattleStart':
            self.started_party = first(decode(payload), 4, b'')
            return {1: [field(1, 123) + field(10, 1)]}
        if method == 'BattleFinish':
            report = decode(payload)
            counts = effects(first(report, 10, b''))
            valid = contracts.squad_proof(self._initial, self.started_party)
            if (self.credit and valid and first(report, 3) == 1
                    and counts == {tag: 1 for tag in NATIVE_TAGS}):
                self.saved = min(100, self.saved + 1)
            if self.lost_finish:
                raise TimeoutError('Fixture accepted finish but lost its reply')
            return {}
        raise AssertionError('Unexpected offline RPC ' + method)

    def count(self, method):
        return sum(name == method for _, name, _ in self.calls)


class ContractRoutes(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.emit = self.stack.enter_context(patch.object(combat, 'emit'))
        self.stack.enter_context(patch.object(gac, 'pending', return_value=False))
        self.stack.enter_context(patch('energy_refills.enabled', return_value=False))
        self.stack.enter_context(patch.object(combat.campaign_enemies, 'capture',
                                             return_value={'units': []}))

    def execute(self, server, **options):
        with patch.object(combat, 'event_squad', return_value=server.party):
            return combat.run(server, dict(maxBattles=100, **options),
                              lambda _: None, enrich_result=False)[1]

    def test_native_child_task_is_recognized_without_inflating_parent_target(self):
        server = Server(saved=97)
        row, = combat.conditions(server._initial, server.account())
        self.assertEqual((row['id'], row['parentId']), (QUEST, PARENT))
        self.assertEqual((row['current'], row['target'], row['remaining']), (97, 100, 3))
        self.assertEqual((row['kind'], row['base'], row['requiredBases']),
                         ('bounty-contract', 'BOBAFETT', ['BOBAFETT']))
        self.assertEqual(row['playerCategory'], 'profession_bountyhunter')
        self.assertIsNone(row['battleCampaign'])
        self.assertTrue(row['available'], row)

    def test_native_cleared_dark_side_plan_requires_boba_leader_and_bh_party(self):
        server = Server()
        row, = combat.conditions(server._initial, server.account())
        with patch.object(combat, 'event_squad', return_value=server.party) as select:
            planned = combat.battle_plan(server, server.profile, row)
        self.assertEqual((planned['id'], planned['cost'], planned['energyType']), (KEY, 6, 1))
        requirements = select.call_args.args[1]['requirements']
        self.assertIn(dict(mandatoryRosterUnit=[dict(id='BOBAFETT', slot=0)]), requirements)
        self.assertIn(dict(categoryId=['profession_bountyhunter'], matchType=2), requirements)
        self.assertTrue(planned['contractProof']['squadVerified'])
        for stars, energy in ((3, 1000), (7, 0)):
            server._initial[62] = [field(1, IDENTIFIER) + field(2, stars)]
            profile = dict(server.profile, energy=[dict(type=1, current=energy)])
            with patch.object(combat, 'event_squad', return_value=server.party):
                self.assertIsNone(combat.battle_plan(server, profile, row))

    def test_cantina_energy_can_fund_contract_when_regular_energy_is_empty(self):
        server = Server()
        row, = combat.conditions(server._initial, server.account())
        identifier = b''.join(field(tag, value) for tag, value in enumerate(
            ('C01H', 'M01', 'N01', 4, 'Mi01'), 1))
        server._initial[62].append(field(1, identifier) + field(2, 7))
        profile = dict(server.profile, energy=[dict(type=1, current=0),
                                                dict(type=5, current=8)])
        with patch.object(combat, 'event_squad', return_value=server.party):
            planned = combat.battle_plan(server, profile, row)
        self.assertEqual((planned['id'], planned['cost'], planned['energyType']),
                         ('C01H:M01:N01:4:Mi01', 8, 5))
        self.assertTrue(planned['contractProof']['squadVerified'])

    def test_one_completion_per_battle_and_no_team_reward_marker(self):
        server = Server()
        row, = combat.conditions(server._initial, server.account())
        proof = contracts.squad_proof(server._initial, server.party, row['contractProof'])
        result = effects(combat.stats(dict(row, contractProof=proof), server.party))
        self.assertEqual(result, {tag: 1 for tag in NATIVE_TAGS})
        self.assertNotIn('contract_reward', result)
        with self.assertRaises(ValueError):
            combat.stats(row, server.party)
        unrelated = dict(kind='squad-win', remaining=100, category='selftag_bobafett')
        self.assertEqual(effects(combat.stats(unrelated, server.party)), {})

    def test_saved_97_to_100_repeats_only_after_each_fresh_counter(self):
        server = Server(saved=97)
        result = self.execute(server)
        self.assertIsNone(result['error'], result)
        self.assertEqual(server.saved, 100)
        self.assertEqual((server.count('BattleStart'), server.count('BattleFinish')), (3, 3))
        self.assertEqual([(row['before'], row['current']) for row in result['results']],
                         [(97, 98), (98, 99), (99, 100)])
        self.assertTrue(all(row['status'] == 'progress verified' for row in result['results']))
        self.assertEqual(server.account_reads, [97, 97, 98, 99, 100])
        for _, method, payload in server.calls:
            if method == 'BattleFinish':
                self.assertEqual(effects(first(decode(payload), 10, b'')),
                                 {tag: 1 for tag in NATIVE_TAGS})
        self.assertEqual(result['crystalsSpent'], 0)

    def test_no_progress_is_attempted_once_and_cannot_replay_explicitly_or_on_clock_tick(self):
        server = Server()
        server.credit = False
        with job_control.attach(dict(id='same-smart-run')):
            first_result = self.execute(server)
            second_result = self.execute(server, questId=QUEST)
            server.profile.update(serverTime=1801, energy=[dict(type=1, current=2000)])
            third_result = self.execute(server)
        self.assertEqual((server.count('BattleStart'), server.count('BattleFinish')), (1, 1))
        self.assertEqual(server.saved, 0)
        self.assertIn('no quest progress', [row['status'] for row in first_result['results']])
        for result in (second_result, third_result):
            self.assertIn('paused after no progress', [row['status'] for row in result['results']])

    def test_ambiguous_accepted_finish_never_replays_on_a_later_run(self):
        server = Server()
        server.lost_finish = True
        with job_control.attach(dict(id='first-run')):
            first_result = self.execute(server)
        self.assertEqual(server.saved, 1)
        self.assertIsNotNone(first_result['error'])
        server.lost_finish = False
        server.profile['serverTime'] = 99999
        with job_control.attach(dict(id='later-run')):
            second_result = self.execute(server, questId=QUEST)
        self.assertEqual((server.count('BattleStart'), server.count('BattleFinish')), (1, 1))
        self.assertIn('battle reconciliation required', [row['status'] for row in second_result['results']])

    def test_entry_authfailed_is_visible_and_stops_other_active_quest_entries(self):
        server = Server()
        row, = combat.conditions(server._initial, server.account())
        other = dict(row, id='another-active-contract', parentId='another-parent')
        def rejected(service, method, payload=b''):
            server.calls.append((service, method, payload))
            raise RpcError(5)
        with patch.object(server, 'rpc', side_effect=rejected), patch.object(
                combat, 'conditions', return_value=[row, other]):
            result = self.execute(server)
        self.assertTrue(result['accountUnavailable'], result)
        self.assertIsNotNone(result['error'])
        self.assertIn('Link running game', result['error'])
        self.assertEqual((server.count('BattleStart'), server.count('BattleFinish')), (1, 0))
        attempted = [entry for entry in result['results'] if entry.get('battleAttempted')]
        self.assertEqual([entry['questId'] for entry in attempted], [QUEST])
        self.assertTrue(all(not guard['uncertain']
                            for guard in server._quest_attempt_quarantine.rows.values()))

    def test_finish_authfailed_is_visible_and_never_replays_an_uncertain_finish(self):
        server = Server()
        original = server.rpc
        def rejected_finish(service, method, payload=b''):
            if method == 'BattleFinish':
                server.calls.append((service, method, payload))
                raise RpcError(5)
            return original(service, method, payload)
        with job_control.attach(dict(id='expired-finish-run')), patch.object(
                server, 'rpc', side_effect=rejected_finish):
            first_result = self.execute(server)
        self.assertTrue(first_result['accountUnavailable'], first_result)
        self.assertIsNotNone(first_result['error'])
        self.assertIn('Link running game', first_result['error'])
        self.assertEqual((server.count('BattleStart'), server.count('BattleFinish')), (1, 1))
        self.assertTrue(all(guard['uncertain']
                            for guard in server._quest_attempt_quarantine.rows.values()))
        server.profile['serverTime'] = 99999
        server.party = squad(decode(server.party)[1][0])
        with job_control.attach(dict(id='later-after-expired-finish')):
            second_result = self.execute(server, questId=QUEST)
        self.assertEqual((server.count('BattleStart'), server.count('BattleFinish')), (1, 1))
        self.assertIn('battle reconciliation required',
                      [entry['status'] for entry in second_result['results']])

    def test_missing_or_changed_saved_counter_stops_and_keeps_uncertain_guard(self):
        for change in ('missing_counter', 'changed_target'):
            with self.subTest(change=change):
                server = Server()
                original = server.rpc
                def rpc(service, method, payload=b''):
                    response = original(service, method, payload)
                    if method == 'BattleFinish':
                        setattr(server, change, True)
                    return response
                with patch.object(server, 'rpc', side_effect=rpc):
                    first_result = self.execute(server)
                self.assertIsNotNone(first_result['error'])
                self.assertIn('quest progress unconfirmed',
                              [row['status'] for row in first_result['results']])
                setattr(server, change, False)
                with job_control.attach(dict(id='after-recovery')):
                    second_result = self.execute(server, questId=QUEST)
                self.assertEqual(server.count('BattleStart'), 1)
                self.assertIn('battle reconciliation required',
                              [row['status'] for row in second_result['results']])

    def test_changed_owned_leader_before_entry_never_sends_battle_start(self):
        server = Server()
        actual_plan = combat.battle_plan
        def plan_then_change(*args, **kwargs):
            planned = actual_plan(*args, **kwargs)
            server._initial[5] = fixture(leader=2)[0][5]
            return planned
        with patch.object(combat, 'battle_plan', side_effect=plan_then_change):
            result = self.execute(server)
        self.assertEqual(server.calls, [])
        self.assertTrue(any('changed before entry' in (row.get('reason') or '')
                            for row in result['results']))

    def test_known_no_progress_is_isolated_by_account_and_new_run(self):
        first_server = Server()
        first_server.credit = False
        with job_control.attach(dict(id='first-run')):
            self.execute(first_server)
        with job_control.attach(dict(id='second-run')):
            self.execute(first_server, questId=QUEST)
            second_server = Server(saved=99, ally='444555666')
            result = self.execute(second_server)
        self.assertEqual(first_server.count('BattleStart'), 2)
        self.assertEqual(second_server.count('BattleStart'), 1)
        self.assertEqual(second_server.saved, 100)
        self.assertIsNone(result['error'])

    def test_contract_route_never_adds_unrelated_shared_companions(self):
        server = Server()
        row, = combat.conditions(server._initial, server.account())
        companion = dict(row, id='unrelated', kind='squad-win', base='VADER',
                         requiredBases=['VADER'])
        self.assertEqual(combat.shared_targets(row, [row, companion]), [row])


class PreparationServer(Server):
    def __init__(self, *, leader=None, saved=0, ally='111222333'):
        self.leader = leader
        self.materials = {name: 100 for name in preparation.ALLOWED_MATERIALS}
        self.mismatch = None
        super().__init__(saved=saved, ally=ally)
        self.profile['currencies'] = [dict(type=1, quantity=100000),
                                      dict(type=2, quantity=123)]
        self.account()

    def account(self, **kwargs):
        super().account(**kwargs)
        self._initial[5] = fixture(leader=self.leader)[0][5]
        self._initial[5][0] += b''.join(field(5, field(1, name) + field(2, quantity))
                                      for name, quantity in sorted(self.materials.items()))
        return copy.deepcopy(self.profile)

    def rpc(self, service, method, payload=b''):
        if (service, method) != ('UnitRpc', 'CraftSkill'):
            return super().rpc(service, method, payload)
        self.calls.append((service, method, payload))
        request = decode(payload)
        quote = preparation.requirements(self._initial, self.profile, 100000)
        step = quote['steps'][0]
        if (text(request, 1), text(request, 2), first(request, 3)) != (
                'bobafett', contracts.LEADER_SKILL, step['tier']):
            raise AssertionError('Unexpected fixture craft identity or rank')
        self.leader = step['tier'] if self.mismatch != 'rank' else 99
        self.profile['currencies'][0]['quantity'] -= step['credits'] + int(self.mismatch == 'credits')
        self.profile['currencies'][1]['quantity'] -= int(self.mismatch == 'crystals')
        for identifier, quantity in step['materials'].items():
            self.materials[identifier] -= quantity
        if self.mismatch == 'materials':
            self.materials['ability_mat_A'] -= 1
        if self.mismatch == 'lost':
            raise TimeoutError('Fixture lost craft reply')
        return {}


class ContractPreparation(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(preparation, 'emit')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_exact_whole_chain_reserve_and_rank_five_ceiling(self):
        cases = [(None, 9600, (11, 9, 5)), (0, 8800, (9, 9, 5)),
                 (1, 7200, (7, 7, 5)), (2, 4800, (4, 4, 3))]
        for rank, credits, materials in cases:
            with self.subTest(rank=rank):
                server = PreparationServer(leader=rank)
                row = preparation.quote(server._initial, server.account(), credits)
                self.assertIsNotNone(row)
                self.assertEqual(row['credits'], credits)
                self.assertEqual(row['materials'], dict(zip(
                    ('ability_mat_A', 'ability_mat_B', 'ability_mat_C'), materials)))
                self.assertEqual(row['steps'][-1]['tier'], 3)
                self.assertEqual(row['rank'], 5)
                self.assertEqual(server.calls, [])
        server = PreparationServer(leader=3)
        row = preparation.requirements(server._initial, server.account(), 100000)
        self.assertFalse(row['preparationNeeded'])
        self.assertIsNone(preparation.quote(server._initial, server.account(), 100000))

    def test_whole_chain_must_fit_owned_materials_credits_and_run_allowance(self):
        for missing in ('materials', 'credits', 'allowance'):
            with self.subTest(missing=missing):
                server = PreparationServer()
                limit = 9600
                if missing == 'materials':
                    server.materials['ability_mat_C'] = 4
                elif missing == 'credits':
                    server.profile['currencies'][0]['quantity'] = 9599
                else:
                    limit = 9599
                profile = server.account()
                self.assertIsNone(preparation.quote(server._initial, profile, limit))
                _, result = preparation.run(server, dict(creditLimit=limit), lambda _: None)
                self.assertEqual(server.calls, [])
                self.assertEqual(result['creditsSpent'], 0)
                self.assertEqual(result['results'][0]['status'], 'blocked')

    def test_paid_unknown_or_variable_ingredients_are_never_admitted(self):
        server = PreparationServer()
        row = preparation.requirements(server._initial, server.account(), 100000)
        recipe_id = row['steps'][0]['recipeId']
        recipes = preparation.recipes()
        for item in (dict(type=3, id='PREMIUM', minQuantity=1, maxQuantity=1),
                     dict(type=7, id='ability_mat_O', minQuantity=1, maxQuantity=1),
                     dict(type=7, id='ability_mat_A', minQuantity=1, maxQuantity=2)):
            recipe = copy.deepcopy(recipes[recipe_id])
            recipe['ingredients'].append(item)
            with self.subTest(item=item), patch.dict(recipes, {recipe_id: recipe}):
                self.assertIsNone(preparation.quote(server._initial, server.account(), 100000))
        self.assertEqual(server.calls, [])

    def test_exact_craft_debits_and_saved_rank_are_verified_at_every_step(self):
        server = PreparationServer()
        row = preparation.quote(server._initial, server.account(), 9600)
        _, result = preparation.craft_quote(server, server.account(), row)
        self.assertIsNone(result['error'], result)
        self.assertEqual((result['stepsVerified'], result['creditsSpent'],
                          result['crystalsSpent'], result['status']), (4, 9600, 0, 'upgraded'))
        self.assertTrue(result['contractReady'])
        self.assertEqual(server.leader, 3)
        self.assertEqual([first(decode(raw), 3) for _, _, raw in server.calls], [0, 1, 2, 3])

    def test_stale_quote_sends_nothing_and_any_mismatch_stops_after_one_call(self):
        server = PreparationServer()
        row = preparation.quote(server._initial, server.account(), 9600)
        server.materials['ability_mat_C'] = 0
        _, result = preparation.craft_quote(server, server.account(), row)
        self.assertEqual(server.calls, [])
        self.assertEqual(result['status'], 'blocked')
        for mismatch in ('rank', 'credits', 'materials', 'crystals', 'lost'):
            with self.subTest(mismatch=mismatch):
                server = PreparationServer()
                server.mismatch = mismatch
                row = preparation.quote(server._initial, server.account(), 9600)
                _, result = preparation.craft_quote(server, server.account(), row)
                self.assertEqual(server.count('CraftSkill'), 1)
                self.assertIsNotNone(result['error'])
                self.assertTrue(result['reconciliationNeeded'])
                self.assertTrue(result['spendingUncertain'])

    def test_absent_or_finished_contract_quest_never_spends_resources(self):
        for finished in (False, True):
            server = PreparationServer(saved=100 if finished else 0)
            original = server.account
            def account(**kwargs):
                profile = original(**kwargs)
                if not finished:
                    server._initial[21] = []
                return profile
            with patch.object(server, 'account', side_effect=account):
                _, result = preparation.run(server, dict(creditLimit=100000), lambda _: None)
            self.assertEqual(server.calls, [])
            self.assertEqual(result['results'], [])


class SmartContractIntegration(unittest.TestCase):
    def patches(self, stack):
        import smart
        import questcomplete
        def noop(session, *args, **kwargs):
            return session.account(), dict(results=[], error=None)
        for module, name in ((smart.free_rewards, 'claim_all_free'),
                             (smart.lightspeed, 'run'), (smart.questera, 'run'),
                             (smart.questtraining, 'run'), (smart.questpromotions, 'run'),
                             (smart.upgrades, 'run'), (smart.fleet, 'quest_upgrades'),
                             (smart.questskills, 'run'), (smart.questgear, 'run'),
                             (smart.questcollection, 'run'), (smart.questmodlevels, 'run'),
                             (smart.modquests, 'run'), (questcomplete, 'run')):
            stack.enter_context(patch.object(module, name, side_effect=noop))
        stack.enter_context(patch.object(smart.questgear, 'ready_investment', return_value=False))
        stack.enter_context(patch.object(smart.modquests, 'credit_reserve', return_value=0))
        stack.enter_context(patch.object(smart.era_overcharge, 'has_work', return_value=False))
        stack.enter_context(patch.object(combat, 'event_squad', side_effect=lambda initial, *_:
            squad(*(cell(text(decode(raw), 1), text(decode(raw), 2), slot)
                    for slot, raw in enumerate(decode(initial[5][0])[1])))))
        stack.enter_context(patch.object(combat.campaign_enemies, 'capture', return_value={'units': []}))
        stack.enter_context(patch.object(combat, 'emit'))
        stack.enter_context(patch.object(preparation, 'emit'))
        stack.enter_context(patch.object(smart.operation_log, 'emit'))

    def payload(self, **changes):
        return dict(steps=['quests'], autoUpgrades=True, upgradeCreditLimit=4800,
                    autoResources=False, autoFarming=False, autoEnergyRefills=False,
                    prioritizeQuests=True, crystalLimit=0, galacticWarRoutine=False,
                    coliseumRoutine=False, merrickRoutine=False, eventsRoutine=False,
                    shipmentRoutine=False, **changes)

    def test_smart_prepares_before_combat_only_with_upgrade_option_and_budget(self):
        import smart
        for enabled, limit, expected in ((True, 4800, 1), (False, 4800, 0), (True, 4799, 0)):
            server = PreparationServer(leader=2, saved=99)
            options = self.payload()
            options.update(autoUpgrades=enabled, upgradeCreditLimit=limit)
            with self.subTest(enabled=enabled, limit=limit), ExitStack() as stack:
                self.patches(stack)
                _, result = smart.run(server, options, lambda _: None)
            self.assertIsNone(result['error'], result)
            self.assertEqual(server.count('CraftSkill'), expected)
            self.assertEqual(server.count('BattleFinish'), expected)
            if expected:
                methods = [method for _, method, _ in server.calls]
                self.assertLess(methods.index('CraftSkill'), methods.index('BattleStart'))
                self.assertEqual(server.saved, 100)
                self.assertEqual(result['creditsSpent'], 4800)
                self.assertIn('Bounty Hunter contract leader preparation', result['details'])

    def test_selected_alts_each_invoke_real_smart_contract_route_independently(self):
        import account_updates
        import multi_account
        import smart
        servers = {str(i) * 9: PreparationServer(leader=2, saved=99, ally=str(i) * 9)
                   for i in (1, 2, 3)}
        class OfflineSessions:
            def __new__(cls, record):
                return servers[record['code']]
        def activity(path, payload, session, progress):
            self.assertEqual(path, '/api/action/smart.run')
            return smart.run(session, payload, progress)
        accounts = [dict(allyCode=code, name='Alt ' + code[0]) for code in servers]
        options = self.payload(selectedAllyCodes=['111111111', '333333333'])
        with ExitStack() as stack:
            # This test covers selection and Smart execution, not the action
            # registry's hot reload of transports and private session stores.
            stack.enter_context(patch.dict(sys.modules, actions=SimpleNamespace(
                ACTIONS={'smart.run': dict(singleAccountOnly=False)})))
            self.patches(stack)
            stack.enter_context(patch.object(multi_account, 'Session', OfflineSessions))
            stack.enter_context(patch.object(multi_account.session_store, 'load',
                                              side_effect=lambda code: dict(code=code)))
            stack.enter_context(patch.object(multi_account, '_run_activity', side_effect=activity))
            stack.enter_context(patch.object(account_updates, 'ensure_running_binding'))
            stack.enter_context(patch.object(account_updates, 'pin_smart_batch_display'))
            result = multi_account.run('/api/action/smart.run', options, accounts, lambda *_: None)
        self.assertIsNone(result['error'], result)
        self.assertEqual([row['allyCode'] for row in result['accounts']], ['111111111', '333333333'])
        for code, server in servers.items():
            expected = int(code != '222222222')
            self.assertEqual((server.count('CraftSkill'), server.count('BattleFinish')), (expected, expected))
            self.assertEqual(server.saved, 99 + expected)


if __name__ == '__main__':
    unittest.main()
