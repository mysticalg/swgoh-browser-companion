"""Original priority recovery effect connected to the transactional clock."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
import unittest
import journey_combat as combat
from test_journey_combat import unit


class PriorityRuntime(unittest.TestCase):
    def runtime(self,kind=combat.CombatRuntime):
        a=unit('a',**{'5':100});b=unit('b','opponent',**{'5':100})
        for actor in (a,b):actor.speed_fill=1000;actor.speed_overflow=1000
        runtime=kind([a,b]);runtime.round_state.started=True
        return runtime

    def grant(self,runtime,owner):
        effect='generic_instant_turn_CE'
        # Actual query result is explicit component input. No seeded ability
        # draw order or whole encounter is inferred from this checkpoint.
        context=[{owner:1.0}]
        runtime._effect(effect,owner,None,context,[],combat.DecisionTape())
        return context

    def test_native_priority_effect_is_admitted_and_regrant_moves_to_end(self):
        runtime=self.runtime();combat.validate_effect(runtime.data['effect'],'generic_instant_turn_CE')
        self.grant(runtime,'a');self.grant(runtime,'b');self.grant(runtime,'a')
        self.assertEqual(runtime.turn_priority,['b','a'])
        self.assertEqual(len([row for row in runtime.trace if row.get('action')=='native turn priority granted']),3)

    def test_clock_consumes_selected_priority_and_keeps_other_entries(self):
        runtime=self.runtime();runtime.turn_priority=['a','b']
        selected=runtime.select_turn(tie_index=0)
        self.assertEqual(selected['unit'],'b')
        self.assertEqual(runtime.turn_priority,['a'])

    def test_late_clock_failure_keeps_priority_membership_and_state(self):
        class Reject(combat.CombatRuntime):
            def _advance_time(self,ticks):raise combat.UnsupportedCombat('fixture late failure')
        runtime=self.runtime(Reject);runtime.turn_priority=['a','b']
        before=deepcopy((runtime.turn_priority,runtime.units,runtime.trace))
        with self.assertRaisesRegex(combat.UnsupportedCombat,'late failure'):runtime.select_turn(tie_index=0)
        self.assertEqual((runtime.turn_priority,runtime.units,runtime.trace),before)


if __name__=='__main__':unittest.main()
