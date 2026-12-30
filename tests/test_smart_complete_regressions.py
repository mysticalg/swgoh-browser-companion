"""Smart Complete regressions. These fixtures never contact a game server."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import campaign_enemies as enemies
import credit_policy
import fleet
import objectives
import questcombat as combat
import questmodlevels
import smart_snapshot as snapshot
from protocol import decode, field, first, text


def mission(code='C01L:M02:N01:4:Mi04', stars=7):
    campaign, map_id, node, difficulty, number = code.split(':')
    identity = (field(1, campaign) + field(2, map_id) + field(3, node)
                + field(4, int(difficulty)) + field(5, number))
    return field(1, identity) + field(2, stars)


def objective(label, link='', counter=0, target=10):
    return dict(id=label, description=label, claimed=False, ready=False, tasks=[],
                shardRequirements=[], current=counter, target=target,
                link='CAMPAIGN?element_id=' + link if link else '')


class QuestEligibilityTests(unittest.TestCase):
    def test_reported_thirteen_conditions_are_specific_and_do_not_invent_evidence(self):
        rows = [
            objective('Win 10 battles with any KX-series Droid in your squad', 'C01L', 2),
            objective('Attempt to inflict Target Lock 100 times', 'C01D'),
            objective('Defeat 50 Imperial Remnant with any version of The Mandalorian present', 'C01H:M05:NORMAL_DIFF:N01:Mi07'),
            objective('Defeat 35 Jedi', 'C01D'),
            objective('Defeat 10 Stormtroopers with Ewoks'),
            objective('Defeat 35 Droids', 'C01L:M02:NORMAL_DIFF:N01:Mi04'),
            objective('Attempt to inflict Thermal Detonators 100 times', 'C01D'),
            objective('Defeat 50 Imperial Stormtroopers with any version of Leia Organa present', 'C01L:M05:NORMAL_DIFF:N01:Mi12'),
            objective('Defeat 50 Imperial Troopers with Mon Mothma present', 'C01L:M05:NORMAL_DIFF:N01:Mi06'),
            objective('Defeat 35 Rebels', 'C01D'),
            objective('Defeat 35 Tuskens', 'C01L:M02:NORMAL_DIFF:N01:Mi03'),
            objective('Defeat 40 Empire enemies', 'C01H:M01:NORMAL_DIFF:N01:Mi02'),
            objective('Defeat 40 Separatists', 'C01L:M02:NORMAL_DIFF:N01:Mi05'),
        ]
        inventory = (field(5, field(1, 'unitshard_CASSIANANDOR') + field(2, 20))
                     + field(5, field(1, 'unitshard_MONMOTHMA') + field(2, 2)))
        roster = [dict(definition=name) for name in ('THEMANDALORIAN', 'EWOKELDER', 'PRINCESSLEIA')]
        with patch.object(combat, 'overview', return_value=rows):
            conditions = combat.conditions({5: [inventory], 62: [mission()]}, dict(serverTime=10, roster=roster, liveBattles=False))
        self.assertEqual(len(conditions), 13)
        self.assertTrue(all(not row['available'] and row['reason'] and not row['combatSimulationSupported'] for row in conditions))
        self.assertEqual([row['unlockHint']['base'] for row in conditions if row['unlockHint']],
                         ['K2SO', 'CASSIANANDOR', 'CASSIANANDOR', 'MONMOTHMA'])
        self.assertEqual(conditions[0]['remaining'], 8)
        self.assertIn('K-2SO', conditions[0]['reason'])
        self.assertIn('20/25', conditions[1]['reason'])
        self.assertIn('2/25', conditions[8]['reason'])
        self.assertEqual(conditions[11]['enemyCategory'], 'affiliation_empire')
        self.assertEqual(conditions[4]['enemyCategory'], 'quest_stormtrooper')
        self.assertEqual(conditions[7]['enemyCategory'], 'gac_impstormtroopers')
        self.assertEqual(conditions[8]['enemyCategory'], 'affiliation_imperialtrooper')
        self.assertEqual([r['suggestedMission']['name'] for r in conditions if r['suggestedMission']],
                         ['Cantina 5-G', 'Light Side 2-D', 'Light Side 5-L', 'Light Side 5-F',
                          'Light Side 2-C', 'Cantina 1-B', 'Light Side 2-E'])
        self.assertTrue(conditions[5]['suggestedMission']['threeStar'])
        self.assertTrue(all(not row['enemyMissions'] for row in conditions))

    def test_both_kx_units_satisfy_roster_but_not_mission_requirements(self):
        quest = objective('Win 10 battles with any KX-series Droid in your squad', counter=2)
        for name in ['K2SO', 'KXSECURITYDROID']:
            with self.subTest(name=name), patch.object(combat, 'overview', return_value=[quest]):
                profile = dict(roster=[dict(definition=name)], serverTime=1, liveBattles=False)
                blocked = combat.conditions({62: []}, profile)[0]
                self.assertTrue(blocked['eligible'])
                self.assertFalse(blocked['available'])
                self.assertIn('three-star', blocked['reason'])
                row = combat.conditions({62: [mission()]}, profile)[0]
                self.assertTrue(row['eligible'])
                self.assertTrue(row['hasClearedCampaign'])
                self.assertEqual(row['category'], 'affiliation_KX_droid')
                self.assertEqual(row['requiredBases'], [name])
                self.assertEqual(row['remaining'], 8)

    def test_links_are_not_evidence_and_cannot_set_external_urls(self):
        for url in ('https://example.org/CAMPAIGN?element_id=C01L:M02:NORMAL_DIFF:N01:Mi04',
                    'CAMPAIGN?element_id=C01L', 'CAMPAIGN?element_id=C01L:M02:UNKNOWN:N01:Mi04',
                    'CAMPAIGN?element_id=C01L:M02:NORMAL_DIFF:N01:Mi04&element_id=oops'):
            self.assertIsNone(enemies.hint(url, {}))


class CampaignEvidenceTests(unittest.TestCase):
    key = 'C01L:M02:N01:4:Mi04'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = patch.dict(os.environ, LOCALAPPDATA=self.tmp.name)
        env.start()
        self.addCleanup(env.stop)
        native = patch.object(enemies, 'native_session', return_value=True)
        native.start()
        self.addCleanup(native.stop)
        self.profile = dict(allyCode='123-456-789', liveBattles=False, serverTime=1)
        self.initial = {2: [field(19, 123456789)], 62: [mission()]}
        self.session = SimpleNamespace(_initial=self.initial)
        self.ally = field(1, field(1, 'private-instance') + field(2, 'K2SO:SEVEN_STAR'))
        self.enemy = field(1, 'FOE:ONE_STAR') + field(26, 'FOE') + field(34, 'profession_jedi')
        self.encounter = field(4, field(1, field(1, field(2, 'FOE:ONE_STAR'))))
        self.packet = (self.encounter + field(11, self.enemy) + field(1, self.ally)
                       + field(11, field(1, 'K2SO:SEVEN_STAR') + field(26, 'K2SO') + field(34, 'species_droid')))

    def capture(self, packet):
        return enemies.capture(self.session, self.key, 'C01L', self.ally, packet)

    def test_save_only_enemy_definitions_and_reuse_only_for_same_account_and_cleared_node(self):
        saved = self.capture(self.packet)
        self.assertEqual(saved['categories'], ['profession_jedi'])
        self.assertEqual(enemies.catalogue(self.initial, self.profile), {self.key: saved})
        path, = Path(self.tmp.name).rglob('*.json')
        payload = path.read_text(encoding='utf8')
        for private in ('123456789', 'private-instance', 'K2SO', 'species_droid'):
            self.assertNotIn(private, path.name + payload)
        other = {2: [field(19, 987654321)], 62: [mission()]}
        self.assertEqual(enemies.catalogue(other, dict(allyCode='987654321'), self.session), {})
        self.assertEqual(enemies.catalogue(self.initial, dict(allyCode='987654321'), self.session), {})
        self.assertEqual(enemies.catalogue({**self.initial, 62: [mission(stars=3)]}, self.profile), {})
        with patch.object(combat, 'overview', return_value=[objective('Defeat 35 Jedi')]):
            row = combat.conditions(self.initial, self.profile)[0]
        self.assertEqual(row['enemyMission'], self.key)
        self.assertFalse(row['available'])
        self.assertIn('observed', row['reason'])
        path.write_text(json.dumps(dict(revision='old', missions=json.loads(payload)['missions'])))
        self.assertEqual(enemies.catalogue(self.initial, self.profile), {})
        path.write_text('{')
        self.assertEqual(enemies.catalogue(self.initial, self.profile), {})

    def test_missing_ambiguous_and_unrelated_fields_are_never_proof(self):
        for packet in [self.ally, field(11, self.enemy), self.packet + field(11, self.enemy),
                       field(1, 'K2SO') + field(2, 'STORMTROOPER'), b'\xff']:
            self.assertIsNone(self.capture(packet))
        self.assertIsNone(enemies.capture(self.session, self.key, 'C01D', self.ally, self.packet))
        self.assertEqual(enemies.catalogue(self.initial, self.profile, self.session), {})

    def test_disk_failure_does_not_affect_an_existing_entry_or_lose_in_memory_observation(self):
        with patch.object(enemies, '_save', side_effect=OSError):
            entry = self.capture(self.packet)
        self.assertEqual(enemies.catalogue(self.initial, self.profile, self.session), {self.key: entry})
        self.assertEqual(enemies.catalogue(self.initial, self.profile), {})


class BudgetAndProofTests(unittest.TestCase):
    def test_explicit_shopping_caps_survive_multiple_stages_and_full_modes(self):
        caps = credit_policy.shop_limits({'2': 30, '1': 0, '19': 'balance', '17': 900},
                                         {1, 2, 19, 17}, defaults=False)
        rows = {'first': dict(spent={17: 125, '2': 20}), 'second': dict(spent={'17': 35, 19: 15})}
        self.assertEqual(credit_policy.shop_remaining(caps, rows, 5),
                         {'2': 5, '1': 0, '19': 'balance', '17': 740})
        self.assertEqual(credit_policy.shop_limits({}, {1, 19}, defaults=False), {})
        self.assertEqual(credit_policy.shop_limits({'17': 0}, {1, 19, 17}, defaults=False), {'17': 0})
        with self.assertRaises(ValueError):
            credit_policy.shop_limits({'2': 'balance'}, {1, 2})

    def test_partial_ship_training_respects_both_caps_and_updated_wallet(self):
        # The original crash happened before even looking at the first ship.
        for cap, expected in [(0, []), (25, [2]), ('balance', [5, 2])]:
            with self.subTest(cap=cap):
                costs = []
                ship = 'FIXTURESHIP'
                def state():
                    used = sum(costs)
                    unit = field(1, 'owned') + field(2, ship + ':ONE_STAR') + field(8, 1) + field(9, 1) + field(10, used)
                    return {5: [field(1, unit) + field(5, field(1, 'mat') + field(2, 10 - used))]}
                def profile(*_):
                    return dict(level=64, currencies=[dict(type=19, quantity=70 - 10 * sum(costs))])
                def rpc(service, method, request):
                    self.assertEqual((service, method), ('UnitRpc', 'TrainUnit'))
                    self.assertEqual(text(decode(request), 1), 'owned')
                    costs.append(first(decode(first(decode(request), 3)), 2))
                    session._initial = state()
                def training(*_):
                    return dict(kind='training', credits=50, materials=[dict(id='mat', quantity=5)],
                                costByMaterial={'mat': 10}, xpByMaterial={'mat': 1},
                                expectedXp=sum(costs) + 5, target=1)
                session = SimpleNamespace(_initial=state(), rpc=rpc)
                with (patch.object(fleet, 'SHIPS', {ship}), patch.object(fleet, 'blueprints', return_value=[]),
                      patch.object(fleet.unlocks, 'unlock_quote', return_value={'units': []}),
                      patch.object(fleet.traincraft, 'promotion', return_value=None),
                      patch.object(fleet.traincraft, 'training', side_effect=training),
                      patch.object(fleet, 'account_snapshot', side_effect=profile),
                      patch.object(fleet, 'finish_snapshot', side_effect=lambda s, p: p)):
                    _, report = fleet.run(session, dict(shopLimits={}, shipCreditLimit=cap, maxUpgrades=4), lambda _: None)
                self.assertIsNone(report['error'])
                self.assertEqual(costs, expected)
                self.assertEqual(report['shipCreditsSpent'], 10 * sum(expected))

    def test_unobserved_combat_does_not_project_kills_damage_or_effects(self):
        state = SimpleNamespace(end_only=True)
        plan = dict(id='node', squad=b'roster')
        for kind in ('kills', 'damage', 'effect-attempt', 'buff-gain', 'enemy-defeat', 'enemy-and-squad', 'ability-use'):
            with self.subTest(kind=kind):
                target = dict(id='pending', kind=kind, current=4, target=100, remaining=96)
                snapshot.LocalSnapshot.expect_quest_progress(state, [target], plan, {})
                self.assertEqual(state.quest_expectation, {})

    def test_quest_summary_requires_final_account_proof_and_ignores_pass_gates(self):
        local = SimpleNamespace(quest_completion_requested=True, valid=True, dirty=False, daily_reset_reached=False, period_rollover=False)
        quests = [dict(claimed=True), dict(claimed=False, passGated=True),
                  dict(claimed=False, ready=True), dict(claimed=False, ready=False)]
        for confirmed, stop, verified in [(True, False, True), (False, False, False), (True, True, False)]:
            result = dict(reconciliationNeeded=stop)
            with patch.object(objectives, 'overview', return_value=quests):
                snapshot.report_quests(SimpleNamespace(_initial={}), local, dict(serverTime=1), result, confirmed)
            self.assertEqual(result['questSummary'], dict(verified=verified, remaining=2 if verified else None, ready=1 if verified else None))
            self.assertEqual(result['results'][0]['status'], 'incomplete' if verified else 'unverified')

    def test_reward_and_mail_can_use_different_protobuf_representations_without_hiding_mismatches(self):
        identity = field(1, 'mod') + field(2, 'SPEED') + field(4, 1) + field(5, 1)
        first_stat = field(2, field(3, 5) + field(5, 3))
        second_stat = field(2, field(3, 8) + field(5, 8))
        receipt = identity + field(13, first_stat + field(7, 0) + field(7, 300)) + field(13, second_stat)
        packed = identity + field(13, second_stat) + field(13, first_stat + field(7, b'\x00\xac\x02'))
        self.assertEqual(snapshot._delivery_differences(receipt, [packed]), [])
        self.assertEqual(snapshot._delivery_differences(receipt, [packed + field(11, 1)]), ['11'])
        self.assertEqual(snapshot._delivery_differences(receipt, [packed[:-2] + b'\x9b\x02']), ['13'])
        self.assertEqual(snapshot._delivery_differences(receipt, [packed + field(99, 1)]), ['invalid delivery'])
        initial = {5: [field(13, receipt)], 16: [field(1, field(20, packed))]}
        self.assertEqual(snapshot.mod_storage(initial)['stored'], 1)
        self.assertEqual(snapshot.mod_storage(initial)['mailbox'], 1)
        self.assertNotIn('SPEED', str(snapshot.mod_storage(initial)))

    def test_unqualified_mod_data_blocks_only_before_writes_and_keeps_read_errors(self):
        for err, blocked in [(questmodlevels.ModDataUnavailable('Unknown version'), True), (TimeoutError(), False)]:
            with self.subTest(blocked=blocked):
                profile = dict(currencies=[dict(type=1, quantity=1000)], level=85)
                session = SimpleNamespace(_initial={}, rpc=Mock(side_effect=AssertionError))
                with (patch.object(questmodlevels, 'account_snapshot', return_value=profile),
                      patch.object(questmodlevels, 'plans', return_value=[dict(activity='Mod upgrade', id='test', current=0)]),
                      patch.object(questmodlevels, 'runtime_config', side_effect=err)):
                    _, result = questmodlevels.run(session, dict(creditLimit=1000), lambda _: None, enrich_result=False)
                self.assertEqual(result['creditsSpent'], 0)
                self.assertEqual(result['error'] is None, blocked)
                if blocked:
                    self.assertEqual(result['results'][0]['status'], 'blocked')
                    self.assertIn('Unknown version', result['results'][0]['reason'])
                session.rpc.assert_not_called()


class AccountRunTests(unittest.TestCase):
    def test_incomplete_and_unverified_cannot_be_mistaken_for_completed(self):
        import multi_account as multi
        class Session:
            def __init__(self, record):
                self.code = record['code']
            def active(self):
                return True
            def account(self, **kwargs):
                return dict(allyCode=self.code)
        def activity(path, payload, session, progress):
            self.assertEqual(payload['crystalLimit'], 0)
            self.assertEqual(payload['shopLimits']['2'], 0)
            if session.code == '111111111':
                return {}, dict(questSummary=dict(verified=True, remaining=13), crystalsSpent=0)
            if session.code == '222222222':
                return {}, dict(finishedScan=True, skippedTasks=['Ship tasks'], completedWithErrors=True,
                                snapshotStats=dict(remoteSnapshots=2), crystalsSpent=0)
            return {}, dict(finishedScan=True, skippedTasks=['Ship tasks'], completedWithErrors=True,
                            snapshotStats=dict(remoteSnapshots=2), crystalsSpent=0, reconciliationIssues=[dict(field='recordMatches')])
        accounts = [dict(name='Same name', allyCode=str(i) * 9) for i in (1, 2, 3)]
        with (patch.object(multi.session_store, 'load', side_effect=lambda code: dict(code=code)),
              patch.object(multi, 'Session', Session), patch.object(multi, '_run_activity', side_effect=activity)):
            report = multi.run('/api/action/smart.run', dict(shopLimits={'2': 500}), accounts, lambda *_: None)
        self.assertEqual(report['failedAccounts'], ['Same name'])
        self.assertEqual(report['finishedWithSkippedTasksAccounts'], ['Same name'])
        self.assertIn('13 quests remaining', report['accounts'][0]['current'])
        self.assertTrue(report['accounts'][0]['ok'])
        self.assertTrue(report['accounts'][1]['finishedWithSkippedTasks'])
        self.assertIn('verification', report['accounts'][2]['error'])
        self.assertNotIn('finishedWithSkippedTasks', report['accounts'][2])

    def test_invalid_overall_crystal_limit_cannot_be_replaced_by_a_shop_allowance(self):
        import multi_account as multi
        account = dict(name='Sample', allyCode='111111111')
        for value in [True, -1, 100001, '100', None]:
            for path in ['/api/action/quests.complete', '/api/action/smart.run']:
                with self.subTest(value=value, path=path), patch.object(multi.session_store, 'load') as load:
                    with self.assertRaises(ValueError):
                        multi.run(path, dict(crystalLimit=value, shopLimits={'2': 700}), [account], lambda *_: None)
                    load.assert_not_called()

    def test_coliseum_only_unused_preflight_is_a_safe_blocker(self):
        import smart
        row = dict(error='Coliseum combat preflight: unavailable', crystalsSpent=0,
                   battles=0, results=[dict(status='blocked')])
        self.assertTrue(smart.untouched_coliseum_preflight(row))
        for key in ('crystalsSpent', 'battles', 'upgraded', 'verificationPending', 'earnedScore',
                    'reconciliationNeeded', 'spendingUncertain', 'costUnconfirmed', 'accountUnavailable'):
            with self.subTest(key=key):
                self.assertFalse(smart.untouched_coliseum_preflight(dict(row, **{key: 1})))
        self.assertFalse(smart.untouched_coliseum_preflight(dict(row, results=[dict(status='unverified')])))
        self.assertFalse(smart.untouched_coliseum_preflight(dict(row, error='Unknown response')))
        self.assertFalse(smart.untouched_coliseum_preflight(dict(row, crystalsSpent=None)))

    def test_quest_scans_never_reenter_grand_arena_inside_smart(self):
        import grand_arena_quests
        session = SimpleNamespace(_initial={}, _smart_task_failure_run=SimpleNamespace(smart_steps={'gac', 'quests'}))
        profile = dict(serverTime=1, allyCode='111111111', roster=[])
        with (patch.object(combat, 'account_snapshot', return_value=profile),
              patch.object(combat, 'conditions', return_value=[]),
              patch.object(grand_arena_quests, 'pending') as pending,
              patch.object(grand_arena_quests, 'run') as enter):
            for _ in range(3):
                combat.run(session, {}, lambda _: None, enrich_result=False)
        pending.assert_not_called()
        enter.assert_not_called()

    def test_single_account_worker_does_not_wedge_if_old_server_has_no_control(self):
        import actions, server
        session = SimpleNamespace()
        state = dict(session=session, busy=True, actionResults={})
        with (patch.object(server, 'state', state),
              patch.object(actions, 'execute', return_value=({'level': 75}, dict(error=None, running=False))) as execute):
            server.action_worker('smart.run', dict(steps=[]))
            self.assertEqual(execute.call_count, 1)
        self.assertFalse(state['busy'])
        self.assertIsNone(state['error'])
        self.assertEqual(state['profile']['level'], 75)
