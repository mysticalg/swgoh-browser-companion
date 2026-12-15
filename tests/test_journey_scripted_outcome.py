"""Source-derived override writes, not assigned battle results or scores."""
from dataclasses import FrozenInstanceError, replace
import importlib
from types import SimpleNamespace
import unittest

import journey_scripted_outcome as scripted
import journey_lifecycle as lifecycle
from journey_results import native_outcome


class NativeScriptedOutcome(unittest.TestCase):
    def plan(self,**changes):
        values=dict(victory=False,defeat=True,draw=False,additive_amount=0.0,
            qualified_targets=('player-a','boss'),chance_failures=frozenset(),native_build=scripted.BUILD)
        return scripted.resolve(**dict(values,**changes))

    def test_defeat_writes_override_without_assigning_status_score_or_completion(self):
        machine=lifecycle.TurnMachine('player-a',status=1,next_state=35)
        stars={'value':3};context=[];calls=[];score={'value':1234}
        def write(status,value):
            calls.append('override');machine.override=status;stars['value']=value
        def append(value):
            self.assertEqual((machine.status,machine.override,machine.next_state,machine.immediate_state),(1,3,35,None))
            calls.append('result');context.append(value)
        scripted.execute(self.plan(),write_override=write,append_result=append,
                         on_finish=lambda:calls.append('finished'))
        self.assertEqual(calls,['override','result','finished'])
        self.assertEqual(context,[{'player-a':1.0,'boss':1.0}])
        self.assertEqual(stars['value'],0)
        self.assertEqual(score,{'value':1234})
        self.assertEqual(native_outcome(machine.status,machine.override),1)
        self.assertEqual(machine.status,1)
        self.assertIsNone(machine.immediate_state)

    def test_actual_endless_defeat_leaf_supplies_native_flags_and_amount(self):
        from journey_combat import catalogue,amount
        effect=catalogue()['effect']['player_defeat_CE']
        self.assertEqual(effect['type'],27)
        self.assertEqual(set(effect['param']),{'DEFEAT','CONTEXTUAL_EXECUTE'})
        self.assertEqual(amount(effect,'additiveAmountDecimal'),0.0)
        params=set(effect['param'])
        # The common module owns CONTEXTUAL_EXECUTE before this operation.
        # Given an actually reached leaf, only its definition flags choose
        # the override; no planner-supplied final status or score is accepted.
        value=scripted.resolve(victory='VICTORY' in params,defeat='DEFEAT' in params,
            draw='DRAW' in params,additive_amount=amount(effect,'additiveAmountDecimal'),
            qualified_targets=('boss',),chance_failures=frozenset(('boss',)),native_build=scripted.BUILD)
        self.assertEqual((value.override,value.victory_star_override,value.results),(3,0,(('boss',1.0),)))

    def test_concrete_module_ignores_failed_target_chances_and_still_runs_when_empty(self):
        failed=self.plan(chance_failures=frozenset(('player-a','boss')))
        self.assertEqual(failed.results,(('player-a',1.0),('boss',1.0)))
        writes=[];contexts=[]
        empty=self.plan(qualified_targets=())
        scripted.execute(empty,write_override=lambda *args:writes.append(args),append_result=contexts.append)
        self.assertEqual(writes,[(3,0)])
        self.assertEqual(contexts,[{}])

    def test_native_flag_precedence_and_unclamped_cvttss2si_stars(self):
        for amount,expected in ((3.9,3),(-3.9,-3),(9.0,9),(float('nan'),-(1<<31)),(float('inf'),-(1<<31))):
            with self.subTest(amount=amount):
                value=self.plan(victory=True,defeat=True,draw=True,additive_amount=amount)
                self.assertEqual((value.override,value.victory_star_override),(2,expected))
        self.assertEqual(self.plan(defeat=True,draw=True,additive_amount=3).override,3)
        self.assertEqual(self.plan(defeat=False,draw=True,additive_amount=3).override,4)

    def test_unflagged_definition_unconditionally_clears_existing_override_and_stars(self):
        machine=SimpleNamespace(override=2,stars=3)
        def write(status,stars):machine.override=status;machine.stars=stars
        scripted.execute(self.plan(defeat=False),write_override=write,append_result=lambda value:None)
        self.assertEqual((machine.override,machine.stars),(0,0))

    def test_resolution_does_not_bypass_native_view_readiness(self):
        player=SimpleNamespace(id='player-a');boss=SimpleNamespace(id='boss')
        machine=lifecycle.TurnMachine(player.id,status=1)
        scripted.execute(self.plan(),write_override=lambda status,stars:setattr(machine,'override',status),
                         append_result=lambda value:None)
        views={player.id:lifecycle.ViewState(True,False,False),boss.id:lifecycle.ViewState(True,True,False)}
        options=dict(shutdown=False,current_status=machine.status,current_unit=player.id,portrait_animating=False)
        self.assertFalse(lifecycle.encounter_may_proceed([player],[boss],views,**options))
        views[player.id]=lifecycle.ViewState(True,True,False)
        self.assertTrue(lifecycle.encounter_may_proceed([player],[boss],views,**options))
        self.assertIsNone(machine.immediate_state)

    def test_unknown_inputs_and_tampering_fail_before_callbacks(self):
        for changes in (dict(native_build='another'),dict(victory=1),dict(qualified_targets=('player-a','player-a')),
                        dict(chance_failures=frozenset(('unknown',))),dict(additive_amount=True)):
            with self.subTest(changes=changes),self.assertRaises(scripted.UnsupportedScriptedOutcome):
                self.plan(**changes)
        calls=[]
        with self.assertRaises(scripted.UnsupportedScriptedOutcome):
            scripted.execute(replace(self.plan(),results=(('player-a',0.0),)),
                write_override=lambda *args:calls.append('write'),append_result=lambda result:calls.append('append'))
        self.assertEqual(calls,[])

    def test_fixed_schema_resolution_and_exception_identity_survive_reload(self):
        value=self.plan();kind=type(value);error=scripted.UnsupportedScriptedOutcome
        execution=scripted.NativeExecution('effect','player-a',scripted.BUILD,'pinned','digest',
            1.0,('player-a','boss'),frozenset(),value,None,None)
        execution_kind=type(execution)
        importlib.reload(scripted)
        self.assertIs(type(self.plan()),kind)
        self.assertIs(scripted.NativeExecution,execution_kind)
        self.assertIsInstance(execution,scripted.NativeExecution)
        self.assertIs(scripted.UnsupportedScriptedOutcome,error)
        with self.assertRaises(FrozenInstanceError):value.override=2
        contexts=[]
        scripted.execute(value,write_override=lambda *args:None,append_result=contexts.append)
        self.assertEqual(contexts,[dict(value.results)])


if __name__ == '__main__':unittest.main()
