"""Current Dryax source comparison; no version alias or relaxed input checks."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import coliseum_data_qualification as q,gac_buff_criteria

class CurrentDryax(unittest.TestCase):
 def test_current_dryax_binds_owned_and_loaned_overcharge_without_changing_levels(self):
  import coliseum_era_inputs as era
  extension=q._load('coliseum-dryax-current-qualification.json.gz');mission=dict(campaign='ERA',map='COLISEUM',difficulty=4,node='DRYAX',mission='DIFF01')
  bound=q.current_data(gac_buff_criteria.data(),mission,metadata_version=extension['metadataVersion'],segmented_content_version=next(iter(extension['segments'])))
  groups={'max_health_percent_speed_stat_group_01':1};before=deepcopy(groups)
  values,proof=era.overcharge_stats('ERA11_ROGUEONE',groups,enabled=True,data=bound)
  self.assertEqual(groups,before);self.assertGreater(values[55],0);self.assertEqual(proof['metadataVersion'],extension['metadataVersion'])
  with self.assertRaises(ValueError):era.overcharge_stats('ERA11_ROGUEONE',groups,enabled=True,data=dict(bound,coliseumCurrentData=dict(bound['coliseumCurrentData'],segmentedContentVersion='unknown')))

 def test_current_four_missions_bind_exact_compared_gameplay_and_shared_sources(self):
  extension=q._load('coliseum-dryax-current-qualification.json.gz');data=gac_buff_criteria.data()
  party=[dict(definition='MOROFF:THREE_STAR',role=2,slot=0)]+[dict(definition=d,role=1,slot=i) for i,d in enumerate(('PAO:LOANED','SAWGERRERA:LOANED','K2SO:LOANED','BAZEMALBUS:LOANED'),1)]
  for identity,source in extension['missionInputs'].items():
   mission=dict(campaign='ERA',map='COLISEUM',difficulty=4,node='DRYAX',mission=identity)
   config=dict(version=data['version'],battle_type=11,**mission,encounter_id='1',allow_chance_mechanics=True,max_deployed_squad_size=6,encounter_duration_limit=0,auto_battle_enabled=True,battle_duration_limit=0,reduce_coliseum_random=True,player_tactic=4,player_weight_set_id='default_pve',opponent_node_chance=100)
   config.pop('difficulty');config['difficulty']=4
   bound=q.current_data(data,mission,metadata_version=extension['metadataVersion'],segmented_content_version=next(iter(extension['segments'])))
   receipt=q.qualify(bound,mission,metadata_version=extension['metadataVersion'],segmented_content_version=next(iter(extension['segments'])),configuration=config,party=party)
   self.assertTrue(receipt['qualified']);self.assertEqual(receipt['metadataVersion'],extension['metadataVersion'])
   self.assertEqual(bound['coliseumCurrentData']['boss'],'DRYAX');self.assertNotIn('coliseumCurrentData',data)
   with self.assertRaises(q.UnsupportedQualification):q.qualify(data,mission,metadata_version=extension['metadataVersion'],segmented_content_version='unobserved-segment',configuration=config,party=party)

 def test_changed_shared_source_or_incomplete_ability_comparison_is_rejected(self):
  original=q._load;current=deepcopy(original('coliseum-dryax-current-qualification.json.gz'));version=current['metadataVersion']
  for field in ('sharedProofSha256','comparisons'):
   bad=deepcopy(current)
   if field=='sharedProofSha256':bad[field]='0'*64
   else:bad[field]['ability'].pop()
   with self.subTest(field=field),patch.object(q,'_load',side_effect=lambda name:bad if name=='coliseum-dryax-current-qualification.json.gz' else original(name)):
    with self.assertRaises(q.UnsupportedQualification):q._boss_proof('DRYAX',version)
  self.assertNotEqual(q._boss_proof('DRYAX')['metadataVersion'],version)

 def test_current_terentatek_binding_keeps_native_bleed_overlay_and_endless_exclusion(self):
  extension=q._load('coliseum-terentatek-current-qualification.json.gz');data=gac_buff_criteria.data()
  mission=dict(campaign='ERA',map='COLISEUM',difficulty=4,node='TERENTATEK',mission='DIFF01');segment=next(iter(extension['segments']))
  bound=q.current_data(data,mission,metadata_version=extension['metadataVersion'],segmented_content_version=segment)
  identity='generic_bleed_part1of3_single_physical_unresistable_CE'
  self.assertIn('featcounter_bleed_debuff',[t['tag'] for t in bound['effect'][identity]['descriptiveTag']])
  self.assertEqual(q._digest(bound['effect'][identity]),extension['compiledChecks']['effect'][identity])
  self.assertNotIn('DIFF12',q.playable_missions('TERENTATEK'));self.assertEqual(bound['coliseumCurrentData']['boss'],'TERENTATEK')
  import coliseum_era_inputs as era
  values,proof=era.overcharge_stats('ERA11_ROGUEONE',{'max_health_percent_speed_stat_group_01':1},enabled=True,data=bound)
  self.assertGreater(values[55],0)
