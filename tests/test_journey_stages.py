import sys,unittest,gzip,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_stages as stages


class NativeStageTests(unittest.TestCase):
 def state(self,**kw):return stages.EncounterEndState(**dict(dict(status=2,override=0,encounter_id='1',number_of_encounters=3),**kw))
 def handlers(self,seen):
  names=set(stages.COMMON_END)|{n for rows in stages.OPERATIONS.values() for n in rows}|{'process_encounter_recovery','set_next_encounter_id','clean_player_turn_state','play_encounter_victory_audio','encounter_ended','play_defeat_audio','play_draw_audio','record_encounter_result','dispatch_encounter_end_event'}
  return {name:lambda state,name=name:seen.append(name) or True for name in names}
 def test_actual_state42_skips_zero_speed_and_queues_end_round(self):
  state=self.state();self.assertEqual(stages.advance(state,{},headless=True),44)
  self.assertEqual(state.trace[-1],dict(action='native stage transition',before=42,after=44))
 def test_effective_override_only_terminal_statuses(self):
  self.assertEqual(stages.effective_status(3,2),2);self.assertEqual(stages.effective_status(2,5),2)
  self.assertEqual(stages.end_decision(2,3,'1',3).state,49);self.assertEqual(stages.end_decision(2,4,'1',3).state,48)
  with self.assertRaises(stages.UnsupportedStage):stages.end_decision(1,0,'1',3)
 def test_victory_next_id_and_last_encounter_boundary(self):
  decision=stages.end_decision(2,0,'2:2',3)
  self.assertEqual((decision.state,decision.encounter_id,decision.continuing),(51,'2:3',True))
  last=stages.end_decision(2,0,'2:3',3)
  self.assertEqual((last.state,last.encounter_id,last.continuing),(50,'2:4',False))
 def test_catalogue_bucket_rows_are_native_one_based_indices(self):
  path=Path(__file__).resolve().parents[1]/'helper/journey-catalogue.json.gz'
  with gzip.open(path,'rt',encoding='utf8') as f:data=json.load(f)
  checked=0
  for guide in data['guides']:
   for tier in guide['tiers']:
    counts=stages.encounter_counts([e['id'] for e in tier['encounters']]);checked+=len(counts)
    for bucket,count in counts.items():
     last=str(count) if bucket is None else f'{bucket}:{count}'
     self.assertEqual(stages.end_decision(2,0,last,count).state,50)
  self.assertGreater(checked,0)
  for ids in (['0'],['1','3'],['1','1']):
   with self.assertRaises(stages.UnsupportedStage):stages.encounter_counts(ids)
 def test_carry_cleanup_preserves_summoned_action_state_and_all_resource_pools(self):
  def unit(id,summoned):return stages.PlayerCarryover(id,summoned,3,4,2,{'move':2},['queued'],health=100,protection=50,speed_fill=90,speed_overflow=110,cooldowns={'special':2})
  original=[unit('a',False),unit('b',True)];clean=stages.clean_player_carryover(original)
  self.assertEqual((clean[0].actions,clean[0].maximum_actions,clean[0].move_state,clean[0].bonus_moves),(0,0,0,{}))
  self.assertEqual((clean[1].actions,clean[1].maximum_actions,clean[1].move_state,clean[1].bonus_moves),(3,4,2,{'move':2}))
  for unit in clean:
   self.assertEqual(unit.queued_moves,[]);self.assertEqual((unit.health,unit.protection,unit.speed_fill,unit.speed_overflow,unit.cooldowns),(100,50,90,110,{'special':2}))
  self.assertEqual(original[0].actions,3);self.assertEqual(original[0].queued_moves,['queued'])
 def test_pending_cutscene_callback_is_not_replayed_or_assumed_finished(self):
  state=self.state(stage=stages.Stage.RESOLVE_CUTSCENES);calls=[]
  handlers={'resolve_pending_effect_cutscenes':lambda state:calls.append('started') or False}
  self.assertEqual(stages.advance(state,handlers,headless=True),45)
  self.assertEqual(stages.advance(state,handlers,headless=True),45);self.assertEqual(calls,['started'])
  stages.finish_callback(state,'resolve_pending_effect_cutscenes')
  self.assertEqual(stages.advance(state,handlers,headless=True),46)
 def test_common_callbacks_precede_status_read_and_continue_cleanup(self):
  seen=[];handlers=self.handlers(seen);state=self.state(stage=stages.Stage.END_ENCOUNTER,round_count=12,current_unit='a',move_started=True)
  self.assertEqual(stages.advance(state,handlers,headless=True),51)
  self.assertEqual(seen[:6],list(stages.COMMON_END));self.assertEqual((state.encounter_id,state.round_count,state.current_unit,state.move_started,state.encounter_over),('2',0,None,False,True))
  self.assertLess(seen.index('process_encounter_recovery'),seen.index('set_next_encounter_id'))
  self.assertLess(seen.index('clean_player_turn_state'),seen.index('encounter_ended'))
 def test_common_rule_callback_can_override_outcome_before_route_selection(self):
  seen=[];handlers=self.handlers(seen);state=self.state(stage=stages.Stage.END_ENCOUNTER)
  def on_finish(state):state.override=3;return True
  handlers['battle_type_on_encounter_finish']=on_finish
  self.assertEqual(stages.advance(state,handlers,headless=True),49);self.assertEqual(state.encounter_id,'1');self.assertNotIn('process_encounter_recovery',seen)
 def test_terminal_victory_sets_core_status_before_second_recovery(self):
  state=self.state(stage=stages.Stage.VICTORY);seen=[]
  self.assertEqual(stages.advance(state,{'process_encounter_recovery':lambda state:seen.append(state.core_status) or True},headless=True),134)
  self.assertEqual(seen,[1])
 def test_missing_load_and_result_handlers_remain_explicitly_guarded(self):
  for stage in (stages.Stage.END_ROUND,stages.Stage.LOAD_BATTLE_LAYOUT,stages.Stage.BATTLE_END_START):
   with self.assertRaises(stages.UnsupportedStage):stages.advance(self.state(stage=stage),{},headless=True)
 def test_headless_transition_skips_view_without_inventing_other_callbacks(self):
  state=self.state(stage=stages.Stage.TRANSITION_VIEW)
  self.assertEqual(stages.advance(state,{},headless=True),54)
  with self.assertRaises(stages.UnsupportedStage):stages.advance(state,{},headless=True)
 def test_end_sequence_calls_native_module_finish_at_both_original_sites(self):
  state=self.state();seen=[];handlers=self.handlers(seen);visited=[]
  while state.stage!=stages.Stage.STILL_BATTLING:
   visited.append(int(state.stage));stages.advance(state,handlers,headless=True)
  self.assertEqual(visited,[42,44,45,46,47]);self.assertEqual(seen.count('battle_type_on_encounter_finish'),2)
  self.assertEqual(seen.count('process_encounter_recovery'),1)
  self.assertLess(seen.index('end_round'),seen.index('resolve_pending_effect_cutscenes'))


if __name__=='__main__':unittest.main()
