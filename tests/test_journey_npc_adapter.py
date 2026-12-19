import sys, unittest, gzip, json
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_npc_adapter as adapter
import journey_npc_moves as npc
import journey_target_selection as targets
import journey_targeting_data as targeting_data
from journey_rng import BattleRandomStreams


@dataclass
class Unit:
    id: str
    side: str
    health: int = 100
    protection: int = 0
    fled: bool = False
    combat_type: int = 1
    unit_class: int = 0
    effects: list = field(default_factory=list)
    abilities: dict = field(default_factory=dict)
    cooldowns: dict = field(default_factory=dict)
    deployed: bool = True
    categories: set = field(default_factory=set)
    bonus_shields: list = field(default_factory=list)

    def stat(self, id):
        return {1: 100, 59: 0}.get(id, 0)


class NativeNpcAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(Path(__file__).parents[1] / 'helper/ability-catalogue.json.gz', 'rt', encoding='utf8') as stream:
            cls.data = json.load(stream)

    def runtime(self, primary_id='basicability_stormtrooper'):
        primary = adapter.ContextSnapshot('native-primary-context', primary_id, 0, 0, True, 0)
        enemy = Unit('npc', 'opponent', abilities={primary_id: dict(kind='basic', tier=0, nativeSkillTier=0)})
        a = Unit('a', 'player'); b = Unit('b', 'player')
        runtime = SimpleNamespace(data=self.data, units=dict(npc=enemy, a=a, b=b),
            native_targeting=SimpleNamespace(members=dict(player=['a', 'b'], opponent=['npc']), tactics=dict(player=3, opponent=0)),
            action_states={'npc': SimpleNamespace(actions=0, maximum=1)},
            native_random_streams=BattleRandomStreams.fresh(self.data['version'], 77))
        current = [None]; writes = []
        def set_current(unit):
            writes.append(unit); current[0] = unit
        hooks = targets.TargetHooks(lambda unit, stat: unit.stat(stat), lambda: current[0], set_current)
        return runtime, primary, hooks, writes

    def test_actual_catalogue_basic_fast_path_uses_separate_rng_and_real_ally_choice(self):
        runtime, primary, hooks, writes = self.runtime()
        move, trace = adapter.select_runtime_move(runtime, 'npc', primary=primary, specials=(),
            battle_type=1, target_hooks=hooks)
        self.assertEqual((move['move_type'], move['special_index'], move['ability'].definition_id), (0, 0, primary.definition_id))
        self.assertIn(move['enemy'], (runtime.units['a'], runtime.units['b']))
        self.assertIs(move['ally'], runtime.units['npc'])
        self.assertEqual((runtime.native_random_streams.opponent_ability.calls,
            runtime.native_random_streams.opponent_target.calls, runtime.native_random_streams.battle.calls), (1, 1, 0))
        self.assertEqual(writes, [move['enemy']])
        self.assertEqual([row['operation'] for row in trace], ['AI ally choice'])

    def test_real_modern_ai_rules_and_required_flags_are_bound(self):
        runtime, primary, hooks, writes = self.runtime('basicability_arc170clonesergeant')
        ability = adapter.ability_snapshot(runtime.data, primary, active_effects=())
        self.assertEqual(ability.preferred_enemy_rules, ('target_lowest_enemy',))
        self.assertTrue(ability.require_enemy_preferred_targets)
        runtime.units['a'].deployed=None
        with self.assertRaisesRegex(npc.UnsupportedNpcMove, 'target_lowest_enemy'):
            adapter.select_runtime_move(runtime, 'npc', primary=primary, specials=(), battle_type=1, target_hooks=hooks)
        self.assertEqual(runtime.native_random_streams.opponent_ability.calls, 1)
        self.assertEqual((runtime.native_random_streams.opponent_target.calls, writes), (0, []))

    def test_actual_target_rule_callback_receives_metadata_pool_and_authentic_seed(self):
        runtime, primary, hooks, writes = self.runtime('basicability_arc170clonesergeant')
        seen = []
        def evaluate(id, rule, pool, context, seed):
            seen.append((id, rule['id'], tuple(unit.id for unit in pool), seed))
            return (runtime.units['b'],)
        move, trace = adapter.select_runtime_move(runtime, 'npc', primary=primary, specials=(),
            battle_type=1, target_hooks=hooks, evaluate_rule=evaluate)
        self.assertIs(move['enemy'], runtime.units['b'])
        self.assertEqual(seen[0][:3], ('target_lowest_enemy', 'target_lowest_enemy', ('a', 'b')))
        self.assertIsInstance(seen[0][3], int)
        self.assertEqual((runtime.native_random_streams.opponent_ability.calls,
            runtime.native_random_streams.opponent_target.calls), (2, 0))

    def test_tier_empty_blocking_override_is_not_replaced_with_base_block_id(self):
        runtime, primary, _, _ = self.runtime()
        definition = dict(runtime.data['ability'][primary.definition_id], blockingEffectId='base-block')
        data = dict(runtime.data, ability=dict(runtime.data['ability'], **{primary.definition_id: definition}))
        ability = adapter.ability_snapshot(data, primary, active_effects=(SimpleNamespace(id='base-block'),))
        self.assertFalse(ability.blocking_effect_active)

    def test_obsolete_singleton_ai_rule_does_not_override_empty_modern_lists(self):
        runtime, primary, _, _ = self.runtime()
        definition = dict(runtime.data['ability'][primary.definition_id], aiParams=dict(
            preferredAllyTargetingRuleIdList=[], preferredEnemyTargetingRuleIdList=[],
            preferredEnemyTargetingRuleId='legacy-rule', requireAllyTargets=False,
            requireEnemyPreferredTargets=False))
        data = dict(runtime.data, ability=dict(runtime.data['ability'], **{primary.definition_id: definition}))
        ability = adapter.ability_snapshot(data, primary, active_effects=())
        self.assertEqual(ability.preferred_enemy_rules, ())

    def test_current_flags_readiness_and_missing_special_membership_are_not_invented(self):
        runtime, primary, hooks, _ = self.runtime()
        runtime.units['npc'].abilities['specialability_zamwesell01'] = dict(kind='special', tier=0)
        with self.assertRaisesRegex(npc.UnsupportedNpcMove, 'membership'):
            adapter.runtime_context(runtime, 'npc', primary=primary, specials=(), battle_type=1)
        special = adapter.ContextSnapshot('native-special', 'specialability_zamwesell01', 0, 0, False, 0)
        context = adapter.runtime_context(runtime, 'npc', primary=primary, specials=(special,), battle_type=1)
        self.assertEqual(context.specials, ())
        context = adapter.runtime_context(runtime, 'npc', primary=primary,
            specials=(replace(special, has_been_granted=True),), battle_type=1)
        self.assertEqual([row.definition_id for row in context.specials], ['specialability_zamwesell01'])
        with self.assertRaisesRegex(npc.UnsupportedNpcMove, 'Missing/cyclic'):
            adapter.select_runtime_move(runtime, 'npc', primary=primary,
                specials=(replace(special, has_been_granted=True),), battle_type=1, target_hooks=hooks)

    def test_stale_cooldown_unknown_flag_or_unready_actor_is_guarded(self):
        runtime, primary, _, _ = self.runtime()
        runtime.units['npc'].cooldowns[primary.definition_id] = 3
        with self.assertRaisesRegex(npc.UnsupportedNpcMove, 'stale'):
            adapter.runtime_context(runtime, 'npc', primary=primary, specials=(), battle_type=1)
        runtime.units['npc'].cooldowns.clear()
        with self.assertRaises(npc.UnsupportedNpcMove):
            adapter.runtime_context(runtime, 'npc', primary=replace(primary, has_been_granted=None), specials=(), battle_type=1)
        runtime.action_states['npc'].maximum = 0
        with self.assertRaisesRegex(npc.UnsupportedNpcMove, 'cannot perform'):
            adapter.runtime_context(runtime, 'npc', primary=primary, specials=(), battle_type=1)

    def retained(self):
        runtime, primary, hooks, writes = self.runtime()
        runtime.native_input_connected = True
        runtime.native_input_battle_type = 1
        runtime.native_ability_context_order = {'npc':dict(special=(),unique=())}
        row=runtime.units['npc'].abilities[primary.definition_id]
        row.update(unlockVerified=True,freshContext=True,hasBeenGranted=True)
        runtime.units['npc'].cooldowns[primary.definition_id]=0
        return runtime, primary, hooks, writes

    def test_retained_native_contexts_read_current_cooldowns_without_consuming_random(self):
        runtime, primary, hooks, writes=self.retained()
        runtime.units['npc'].cooldowns[primary.definition_id]=7
        captured,specials=adapter.retained_runtime_contexts(runtime,'npc')
        self.assertEqual(captured.cooldown,7);self.assertEqual(specials,())
        self.assertEqual(runtime.native_random_streams.opponent_ability.calls,0)
        del runtime.units['npc'].cooldowns[primary.definition_id]
        with self.assertRaisesRegex(npc.UnsupportedNpcMove,'cooldown'):adapter.retained_runtime_contexts(runtime,'npc')

    def test_retained_special_order_and_grant_flags_are_current_not_dictionary_order(self):
        runtime, primary, hooks, writes=self.retained()
        unit=runtime.units['npc']
        ids=('specialability_zamwesell01','specialability_zamwesell02')
        for id in reversed(ids):
            unit.abilities[id]=dict(kind='special',nativeSkillTier=0,unlockVerified=True,freshContext=True,hasBeenGranted=True)
            unit.cooldowns[id]=0
        runtime.native_ability_context_order['npc']['special']=ids
        unit.cooldowns[ids[0]]=2;unit.abilities[ids[1]]['hasBeenGranted']=False
        _,captured=adapter.retained_runtime_contexts(runtime,'npc')
        self.assertEqual(tuple(row.definition_id for row in captured),ids)
        self.assertEqual(tuple(row.cooldown for row in captured),(2,0))
        self.assertEqual(tuple(row.has_been_granted for row in captured),(True,False))
        self.assertEqual(len({row.context_id for row in captured}),2)

    def test_retained_context_unknown_provenance_membership_and_ultimate_charge_are_guarded(self):
        for change in ('provenance','order','unknown flag','ultimate'):
            runtime, primary, hooks, writes=self.retained()
            if change=='provenance':runtime.native_input_connected=False
            if change=='order':runtime.native_ability_context_order['npc']['special']=('invented',)
            if change=='unknown flag':runtime.units['npc'].abilities[primary.definition_id]['hasBeenGranted']=None
            if change=='ultimate':
                definition=dict(runtime.data['ability'][primary.definition_id],ultimateChargeRequired=[100])
                runtime.data=dict(runtime.data,ability=dict(runtime.data['ability'],**{primary.definition_id:definition}))
            with self.subTest(change=change),self.assertRaises(npc.UnsupportedNpcMove):adapter.select_runtime_move(runtime,'npc',battle_type=1,target_hooks=hooks)
            self.assertEqual(runtime.native_random_streams.opponent_ability.calls,0);self.assertEqual(writes,[])

    def test_actual_targeting_catalogue_preserves_verified_default_pve_weights(self):
        data = targeting_data.catalogue()
        self.assertEqual(data['version'], self.data['version'])
        self.assertEqual((len(data['targetingSet']), len(data['battleTargetingRule'])), (2, 1105))
        rows = targeting_data.weight_set('default_pve', version=data['version']).weights
        self.assertEqual([(row.parameter, row.value) for row in rows], [('role_tank',50),
            ('role_attacker',20), ('role_healer',30), ('role_support',20), ('role_horde',10),
            ('targeting_sets_exclude',0), ('50',1), ('25',2.5)])
        with self.assertRaises(targets.UnsupportedTargetSelection):
            targeting_data.weight_set('unknown', version=data['version'])


if __name__ == '__main__':
    unittest.main()
