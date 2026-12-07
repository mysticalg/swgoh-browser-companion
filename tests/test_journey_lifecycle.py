"""Native status and view predicates; no automatic stage/clear claim."""
import sys,unittest
from copy import deepcopy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_lifecycle as l
import journey_combat as j
from test_journey_combat import unit,allow,hit

class NativeEncounterTests(unittest.TestCase):
 def actor(self,id='a',side='player',health=1000,required=True,**flags):
  u=unit(id,side,health);u.alive=health>0;u.death_required_for_encounter=required
  for key,value in flags.items():setattr(u,key,value)
  return u
 def test_native_progress_predicate_ignores_visibility_deployment_and_selectability(self):
  u=self.actor();u.deployed=False;u.alive=False;u.selectable=False
  self.assertFalse(l.progress_complete(u))
  u.death_required_for_encounter=False;self.assertTrue(l.progress_complete(u))
  u.death_required_for_encounter=None
  with self.assertRaisesRegex(l.UnsupportedLifecycle,'required-for-progress'):l.progress_complete(u)
  u.fled=True;self.assertTrue(l.progress_complete(u))
  u.fled=False;u.health=0;self.assertTrue(l.progress_complete(u))
 def test_both_sides_finished_prefers_victory_and_empty_lists_follow_true_for_all(self):
  a=self.actor(health=0);b=self.actor('b','opponent',health=0)
  self.assertEqual(l.update_status(1,1,[a],[b]),l.EncounterStatus.VICTORY)
  self.assertEqual(l.update_status(1,1,[],[]),l.EncounterStatus.VICTORY)
  self.assertEqual(l.update_status(1,1,[],[self.actor('b','opponent')]),l.EncounterStatus.DEFEAT)
 def test_module_overrides_and_nonprogress_current_skip_unit_predicates(self):
  unknown=self.actor(required=None)
  for result in (2,3):self.assertEqual(l.update_status(1,result,[unknown],[unknown]),result)
  for result in (0,2,3,4,5):self.assertEqual(l.update_status(result,None,[unknown],[unknown]),result)
 def test_draw_is_retained_only_when_neither_squad_finished(self):
  a=self.actor();b=self.actor('b','opponent')
  self.assertEqual(l.update_status(1,4,[a],[b]),4)
  self.assertEqual(l.update_status(1,5,[a],[b]),1)
  self.assertEqual(l.update_status(1,0,[a],[b]),1)
  a.health=0;self.assertEqual(l.update_status(1,4,[a],[b]),3)
  b.health=0;self.assertEqual(l.update_status(1,4,[a],[b]),2)
 def test_player_predicate_precedes_opponent_and_short_circuits_within_each_list(self):
  a=self.actor(required=None);dead=self.actor('b','opponent',health=0)
  with self.assertRaises(l.UnsupportedLifecycle):l.update_status(1,1,[a],[dead])
  self.assertEqual(l.update_status(1,1,[self.actor(),a],[dead]),2)
 def test_pve_timer_leaves_current_status_unchanged_before_expiry(self):
  unknown=self.actor(summoned=None,unit_class=None)
  self.assertEqual(l.pve_timeout_status(4,[unknown],time_ran_out=False),4)
  with self.assertRaises(l.UnsupportedLifecycle):l.pve_timeout_status(1,[unknown],time_ran_out=None)
 def test_timer_ignores_dead_and_untransformed_summons_and_commanders(self):
  dead=self.actor(health=0)
  summon=self.actor('s',summoned=True,transformed=False,unit_class=None)
  commander=self.actor('c',summoned=False,transformed=None,unit_class=1)
  self.assertEqual(l.pve_timeout_status(1,[dead,summon,commander],time_ran_out=True),2)
  summon.transformed=True;summon.unit_class=0
  self.assertEqual(l.pve_timeout_status(1,[summon],time_ran_out=True),3)
 def test_timeout_uses_living_enemy_even_if_fled_or_not_required_for_progress(self):
  u=self.actor(required=False,fled=True,summoned=False,unit_class=0)
  self.assertEqual(l.pve_timeout_status(1,[u],time_ran_out=True),3)
  u.unit_class=None
  with self.assertRaisesRegex(l.UnsupportedLifecycle,'UnitClass'):l.pve_timeout_status(1,[u],time_ran_out=True)
 def test_readiness_uses_observed_fsm_and_not_hitpoints(self):
  a=self.actor();dead=self.actor('b','opponent',health=0)
  views={'a':l.ViewState(True,True),'b':l.ViewState(True,False,False)}
  self.assertFalse(l.all_idle_or_destroyed([a],[dead],views))
  views['b']=l.ViewState(True,False,True);self.assertTrue(l.all_idle_or_destroyed([a],[dead],views))
  views['a']=l.ViewState(False);self.assertTrue(l.all_idle_or_destroyed([a],[dead],views))
  with self.assertRaisesRegex(l.UnsupportedLifecycle,'view state'):l.all_idle_or_destroyed([a],[dead],{})
 def test_readiness_short_circuits_shutdown_notstarted_and_busy_unit(self):
  a=self.actor();kwargs=dict(shutdown=True,current_status=1,current_unit=None,portrait_animating=None)
  self.assertFalse(l.encounter_may_proceed([a],[],{},**kwargs))
  kwargs.update(shutdown=False,current_status=0);self.assertFalse(l.encounter_may_proceed([a],[],{},**kwargs))
  kwargs['current_status']=1
  views={'a':l.ViewState(True,False,False)}
  self.assertFalse(l.encounter_may_proceed([a],[],views,**kwargs))
  views['a']=l.ViewState(True,True)
  self.assertFalse(l.encounter_may_proceed([a],[],views,**kwargs))
  kwargs.update(current_unit='a',portrait_animating=True);self.assertFalse(l.encounter_may_proceed([a],[],views,**kwargs))
  kwargs['portrait_animating']=False;self.assertTrue(l.encounter_may_proceed([a],[],views,**kwargs))
 def runtime(self):
  units=[self.actor(),self.actor('b','opponent'),self.actor('reserve','opponent')]
  units[-1].squad_role=5
  r=j.CombatRuntime(units)
  r.configure_native_targeting(dict(player=[dict(id='a',slot=0,role=1)],opponent=[dict(id='b',slot=0,role=1),dict(id='reserve',slot=1,role=5)]),dict(player=4,opponent=0))
  return r
 def test_runtime_uses_native_main_members_and_committed_damage_without_mutation(self):
  r=self.runtime();allow(r.units['a'],'basicability_zaalbar',5)
  r.execute('a','basicability_zaalbar',5,'b',[hit('basicability_zaalbar_damage_u06','b')])
  before=deepcopy((r.units,r.trace,r.outcome,r.deaths,r.criteria))
  result=r.encounter_checkpoint(current_status=1,module='pve',time_ran_out=False)
  self.assertEqual(result,dict(status=2,name='VICTORY',mayProceed=None,fullCombatReady=False,stageAdvanced=False))
  self.assertEqual((r.units,r.trace,r.outcome,r.deaths,r.criteria),before)
  self.assertFalse(r.full_encounter_ready);self.assertFalse(r.deaths['b'].conditions_replayed)
 def test_runtime_view_gate_does_not_finish_pending_death_and_unknown_modules_guard(self):
  r=self.runtime();r.units['b'].health=0;r.units['b'].alive=False
  views={'a':l.ViewState(True,True),'b':l.ViewState(True,False,False)}
  kwargs=dict(current_status=1,module_status=1,views=views,current_unit='a',portrait_animating=False)
  self.assertFalse(r.encounter_checkpoint(**kwargs)['mayProceed'])
  views['b']=l.ViewState(True,False,True);self.assertTrue(r.encounter_checkpoint(**kwargs)['mayProceed'])
  with self.assertRaisesRegex(j.UnsupportedCombat,'battle-type'):r.encounter_checkpoint(current_status=1,module='arena')
  with self.assertRaisesRegex(j.UnsupportedCombat,'status is absent'):r.encounter_checkpoint(current_status=1)
  r.native_targeting=None
  with self.assertRaisesRegex(j.UnsupportedCombat,'main-squad'):r.encounter_checkpoint(current_status=1,module_status=1)

if __name__=='__main__':unittest.main()
