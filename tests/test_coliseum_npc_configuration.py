"""Bound type-11 AI component settings, without constructing a full battle."""
from test_coliseum_upgrades import setUpModule
from dataclasses import replace
import unittest
import test_journey_npc_adapter as fixtures
import coliseum_configuration as configuration
import journey_npc_adapter as adapter
import journey_npc_moves as npc


class ColiseumNpcConfiguration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixtures.NativeNpcAdapterTests.setUpClass()

    def runtime(self, reduce):
        runtime,primary,hooks,writes=fixtures.NativeNpcAdapterTests().runtime()
        mission=dict(campaign='ERA',map='COLISEUM',difficulty=4,node='DRYAX',mission='DIFF01')
        constants=configuration.NativeConstants(runtime.data['version'],'TARGET_RANDOM_WEIGHTED_SWITCH','default_pve',reduce)
        runtime.native_coliseum_configuration=configuration.configuration(runtime.data['version'],11,mission,'1',constants=constants)
        runtime.native_input_connected=True;runtime.native_input_battle_type=11
        runtime.native_input_mission=mission;runtime.native_battle_data_encounter_id='1'
        return runtime,primary,hooks

    def test_explicit_current_coliseum_flag_resolves_actual_ai_node_chance(self):
        for reduce,expected in ((False,70),(True,100)):
            runtime,primary,_=self.runtime(reduce)
            context=adapter.runtime_context(runtime,'npc',primary=primary,specials=(),battle_type=11)
            self.assertEqual(context.chance,expected)

    def test_changed_encounter_or_mission_or_derived_field_cannot_use_stale_profile(self):
        for change in ('encounter','mission','derived'):
            runtime,primary,_=self.runtime(True)
            if change=='encounter':runtime.native_battle_data_encounter_id='2'
            elif change=='mission':runtime.native_input_mission=dict(runtime.native_input_mission,mission='DIFF02')
            else:runtime.native_coliseum_configuration=replace(runtime.native_coliseum_configuration,opponent_node_chance=1)
            with self.assertRaises(npc.UnsupportedNpcMove):
                adapter.runtime_context(runtime,'npc',primary=primary,specials=(),battle_type=11)

    def test_missing_constructor_and_missing_flag_are_distinct_from_false(self):
        runtime,primary,_=self.runtime(False);runtime.native_input_connected=False
        with self.assertRaisesRegex(npc.UnsupportedNpcMove,'connected'):
            adapter.runtime_context(runtime,'npc',primary=primary,specials=(),battle_type=11)
        runtime,primary,_=self.runtime(False)
        runtime.native_coliseum_configuration=replace(runtime.native_coliseum_configuration,reduce_coliseum_random=None)
        with self.assertRaisesRegex(npc.UnsupportedNpcMove,'boolean'):
            adapter.runtime_context(runtime,'npc',primary=primary,specials=(),battle_type=11)

    def test_coliseum_basic_selection_uses_original_separate_ai_streams(self):
        runtime,primary,hooks=self.runtime(True)
        move,_=adapter.select_runtime_move(runtime,'npc',primary=primary,specials=(),battle_type=11,target_hooks=hooks)
        self.assertEqual(move['ability'].definition_id,primary.definition_id)
        self.assertEqual(runtime.native_random_streams.battle.calls,0)
        self.assertEqual(runtime.native_random_streams.opponent_ability.calls,1)


if __name__=='__main__':unittest.main()
