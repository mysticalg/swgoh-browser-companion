import sys,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_rules as rules
import journeys

class JourneyRuleTests(unittest.TestCase):
 def test_all_declared_supported_native_graphs_can_dispatch_without_guessing_context(self):
  count=0
  for g in journeys.DATA['guides']:
   for t in g['tiers']:
    for h in t['handlers']:
     if not rules.handler_support(h,journeys.DATA['effects'])['supported']:continue
     r=rules.RuleRuntime(journeys.DATA['effects'],[rules.UnitState('owner','player')]);r.install(h,'owner');r.dispatch(2);count+=1
  self.assertEqual(count,28)
 def test_death_event_timing_is_explicitly_unsupported(self):
  support=rules.handler_support(dict(effectRefs=['jkl_event_defeat_on_death']),journeys.DATA['effects'])
  self.assertFalse(support['supported']);self.assertIn('event semantics',support['error'])
 def handler(self,id):
  return next(h for g in journeys.DATA['guides'] for t in g['tiers'] for h in t['handlers'] if h['id']==id)
 def runtime(self,handler,units):
  r=rules.RuleRuntime(journeys.DATA['effects'],units);r.install(self.handler(handler),'owner');return r
 def test_native_ahsoka_required_ally_death_resolves_at_end_of_round(self):
  snips=rules.UnitState('snips','player',{'selftag_ahsokatano'});owner=rules.UnitState('owner','player')
  r=self.runtime('gl_event_glahsoka_t1encounter01_lose_condition',[owner,snips])
  self.assertIsNone(r.dispatch(2));snips.alive=False
  self.assertIsNone(r.dispatch(25,recipient='owner'));self.assertEqual(r.dispatch(2),'DEFEAT')
  counts=[x['value'] for x in r.trace if x['action']=='count'];self.assertEqual(counts,[0,1])
 def test_native_two_ally_check_uses_both_indexed_query_results(self):
  for killed in ('cat','rex',None):
   cat=rules.UnitState('cat','player',{'selftag_commanderahsoka'},alive=killed!='cat');rex=rules.UnitState('rex','player',{'selftag_ct7567'},alive=killed!='rex')
   r=self.runtime('gl_event_glahsoka_t1encounter02_lose_condition',[rules.UnitState('owner','player'),cat,rex])
   self.assertEqual(r.dispatch(2),'DEFEAT' if killed else None)
 def test_dead_enemy_or_undeployed_ally_does_not_fail_survivor_rule(self):
  for side,deployed in [('opponent',True),('player',False)]:
   r=self.runtime('gl_event_glahsoka_t1encounter01_lose_condition',[rules.UnitState('owner','player'),rules.UnitState('snips',side,{'selftag_ahsokatano'},alive=False,deployed=deployed)])
   self.assertIsNone(r.dispatch(2))
 def test_unimplemented_damage_rule_blocks_handler_before_registering_any_effect(self):
  r=rules.RuleRuntime(journeys.DATA['effects'],[rules.UnitState('owner','player')]);h={'effectRefs':['gl_event_glahsoka_t1_lose_check','gl_mandogrogu_event_jkl_unkillable']}
  with self.assertRaisesRegex(rules.UnsupportedRule,'Effect type 20'):r.install(h,'owner')
  self.assertEqual(r.bindings,[]);self.assertIsNone(r.outcome)
 def test_ability_event_requires_matching_recipient_ability_and_buff(self):
  e=copy.deepcopy(journeys.DATA['effects']['gl_event_glahsoka_t1_lose_check']);e['id']='use';e['triggerCondition']=[dict(conditionType=10,conditionValue='required_move')]
  e['target'][0]['requiredActiveEffectTagCriteria']=[dict(tag='required_buff',exclude=False)];e['effectReference']=[dict(id='player_victory',contextIndex=[])]
  r=rules.RuleRuntime(dict(journeys.DATA['effects'],use=e),[rules.UnitState('owner','player'),rules.UnitState('other','player')]);r.install(dict(effectRefs=['use']),'owner')
  with self.assertRaises(ValueError):r.dispatch(10,value='required_move')
  self.assertIsNone(r.dispatch(10,recipient='other',value='required_move'));self.assertIsNone(r.dispatch(10,recipient='owner',value='wrong_move'))
  self.assertIsNone(r.dispatch(10,recipient='owner',value='required_move'));r.units['owner'].tags.add('required_buff')
  self.assertEqual(r.dispatch(10,recipient='owner',value='required_move'),'VICTORY')
 def test_expiration_removes_registered_rule_before_next_encounter(self):
  e=copy.deepcopy(journeys.DATA['effects']['gl_event_glahsoka_t1_lose_check']);e['expirationCondition']=[dict(conditionType=24,conditionValue='')]
  r=rules.RuleRuntime({'root':e,**journeys.DATA['effects']},[rules.UnitState('owner','player'),rules.UnitState('snips','player',{'selftag_ahsokatano'},False)])
  r.install(dict(effectRefs=['root']),'owner');r.dispatch(24);self.assertEqual(r.bindings,[]);self.assertIsNone(r.dispatch(2))
 def test_missing_context_is_an_error_not_a_victory(self):
  e=copy.deepcopy(journeys.DATA['effects']['player_victory']);e['param'].append('CONTEXTUAL_EXECUTE');e['contextIndex']=[3]
  r=rules.RuleRuntime({'bad':e},[rules.UnitState('owner','player')])
  with self.assertRaisesRegex(rules.UnsupportedRule,'Context result'):r.install(dict(effectRefs=['bad']),'owner')
  self.assertIsNone(r.outcome)
 def test_compound_unknown_predicate_is_reported_as_unsupported(self):
  e=copy.deepcopy(journeys.DATA['effects']['gl_event_glahsoka_snips_lose_count']);e['target'][0]['category']['category'].append(dict(categoryId='extra',exclude=False))
  support=rules.handler_support(dict(effectRefs=['bad']),{'bad':e});self.assertFalse(support['supported']);self.assertIn('Compound',support['error'])

if __name__=='__main__':unittest.main()
