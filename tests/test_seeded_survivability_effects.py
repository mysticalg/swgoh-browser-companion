"""Original effect graphs using native current HP plus protection targeting."""
import unittest
from test_journey_combat import allow
import test_seeded_random_effects as random_fixture
import journey_combat as combat
import journey_target_rules as targeting


class SeededSurvivabilityEffectTests(unittest.TestCase):
 def runtime(self,ability,tier):
  r=random_fixture.SeededRandomEffectTests().runtime()
  r.units['caster'].abilities.clear();allow(r.units['caster'],ability,tier,'special' if ability.startswith('special') else 'basic')
  r.units['ally1'].health=1000;r.units['ally1'].protection=7000;r.units['ally1'].stats['28']=7000
  r.units['ally2'].health=3000
  return r

 def test_original_onboarding_heal_targets_lowest_combined_survivability(self):
  ability='specialability_onboarding_heallowest30pct_butself';r=self.runtime(ability,-1)
  r.execute_seeded_character_ability('caster',ability,-1,'x')
  self.assertEqual((r.units['ally1'].health,r.units['ally2'].health),(1000,6000))
  self.assertEqual(r.units['ally1'].protection,7000)
  self.assertEqual(r.criteria.effects['health_recovery'],1)
  self.assertFalse(r.full_encounter_ready)

 def test_original_visas_heal_requires_actual_sith_category_and_injured_ally(self):
  ability='basicability_visasmarr'
  for sith in (False,True):
   with self.subTest(sith=sith):
    r=self.runtime(ability,6)
    if sith:r.units['x'].categories.add('profession_sith')
    r.execute_seeded_character_ability('caster',ability,6,'x')
    self.assertEqual(r.units['ally1'].health,1000)
    self.assertEqual(r.units['ally2'].health,5500 if sith else 3000)
    # The full-health caster is excluded from this ally-only root.
    ally=[row for row in r.trace if row.get('action')=='native ability module qualified' and row.get('effect')=='basicability_visasmarr_heal_ally']
    self.assertEqual([row['targets'] for row in ally],[['ally2']] if sith else [])

 def test_health_range_excludes_full_and_overfull_health_before_reduction(self):
  r=self.runtime('basicability_visasmarr',6);id='basicability_visasmarr_heal_ally'
  r.units['ally2'].health=10000
  self.assertEqual(r._native_qualify(id,'caster',['ally1','ally2'],'x',selection_seed=0),['ally1'])
  r.units['ally1'].health=12000
  self.assertEqual(r._native_qualify(id,'caster',['ally1','ally2'],'x',selection_seed=0),[])

 def test_health_range_inclusive_and_exclusive_boundaries_are_distinct(self):
  r=self.runtime('basicability_visasmarr',6);u=r.units['ally2'];u.health=5000
  for key in ('min','max'):
   for inclusive in (False,True):
    row=dict(stat=1,battleStat=3,min=None,max=None);row[key]=dict(value=500000,inclusive=inclusive)
    ranges=targeting._health_ranges([row])
    self.assertEqual(targeting._passes_health_ranges(u,ranges),inclusive)
  self.assertEqual(targeting._health_ranges([dict(stat=1,battleStat=3,min=dict(value=333333,inclusive=True),max=None)])[0][0][0],combat.f32(33.3333))

 def test_unit_stat_precedence_and_unknown_range_encodings_are_guarded(self):
  for change in ('stat','battleStat','inclusive','value'):
   row=dict(stat=1,battleStat=3,min=None,max=dict(value=1000000,inclusive=False))
   if change=='stat':row['stat']=2
   if change=='battleStat':row['battleStat']=2
   if change=='inclusive':row['max']['inclusive']=0
   if change=='value':row['max']['value']=1<<31
   with self.subTest(change=change),self.assertRaises(ValueError):targeting._health_ranges([row])

 def test_original_highest_marker_counts_shields_and_uses_fresh_trigger_seed(self):
  r=self.runtime('basicability_visasmarr',6);id='dengar_contract_ai_assistance_marker'
  for enemy in ('x','y','z'):r.units[enemy].health=1000
  r.units['y'].health=4000;r.units['x'].protection=5000;r.units['x'].stats['28']=5000
  tape=combat.SeededAbilityDecisions(r.native_rng,r.trace)
  r._seeded_triggered_child({'id':id},r.units['caster'],combat.Persistent('observed-parent',set(),source='caster'),None,[],tape,None)
  self.assertIn('dengar_ai_assistance',r.units['x'].tags)
  self.assertNotIn('dengar_ai_assistance',r.units['y'].tags)
  self.assertEqual(len([row for row in r.trace if row.get('kind')=='moduleSelectionRoll']),1)

 def test_objective_provider_executes_original_healing_ability(self):
  import test_journey_player_policy as fixture
  ability='basicability_visasmarr';helper=fixture.ObjectivePlayerPolicyTests()
  r=helper.runtime(ability,6,extra_allies=2);r.units['ally0'].health=1000;r.units['ally1'].health=3000
  r.units['b'].categories.add('profession_sith')
  before=helper.snapshot(r);choice=helper.choose(r,'health_recovery')
  self.assertEqual(choice.ability,ability);self.assertEqual(helper.snapshot(r),before)
  helper.provider('health_recovery')(r,'a',lambda move:None)
  self.assertEqual(r.units['ally0'].health,3500)
  self.assertEqual(r.units['ally1'].health,3000)
  self.assertEqual(r.criteria.effects['health_recovery'],2)


if __name__=='__main__':unittest.main()
