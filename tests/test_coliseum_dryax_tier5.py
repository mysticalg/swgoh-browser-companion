"""Source-bound new boss kit, executed offline with counterfactual player inputs."""
import json,unittest
from pathlib import Path
from copy import deepcopy
from unittest.mock import patch
from test_coliseum_upgrades import setUpModule
from test_coliseum_runtime_inputs import native_battle,NOW
from test_coliseum_combat_runtime import fixture,current_settings,current_finish_settings,window
from test_coliseum_data_qualification import PARTY,configured
import coliseum_data_qualification as q,coliseum_enemy_inputs as enemies
import coliseum_combat_runtime as runtime,coliseum_combat_admission as admission
import gac_buff_criteria
from coliseum_configuration import NativeConstants,DATA_VERSION

SOURCE=json.loads((Path(__file__).parent/'fixtures/coliseum-dryax-tier5.json').read_text())
MISSION=dict(campaign='ERA',map='COLISEUM',difficulty=4,node='DRYAX',mission='DIFF05')

class DryaxTier5(unittest.TestCase):
 def test_exact_current_missions_qualify_all_consumed_graph_inputs(self):
  proof=q._load('coliseum-dryax-tier5-qualification.json.gz');continuity=q._load('coliseum-current-source-continuity.json.gz')
  version=proof['metadataVersion'];segment=continuity['segment'];data=gac_buff_criteria.data()
  for identity in proof['missionInputs']:
   mission=dict(MISSION,mission=identity);bound=q.current_data(data,mission,metadata_version=version,segmented_content_version=segment)
   result=q.qualify(bound,mission,metadata_version=version,segmented_content_version=segment,configuration=configured(identity),party=PARTY)
   self.assertTrue(result['qualified']);self.assertEqual(result['sourceMission'],proof['missionInputs'][identity])
  self.assertIn('DIFF11',q.playable_missions('DRYAX'));self.assertNotIn('DIFF12',q.playable_missions('DRYAX'))
  state=dict(battleType=11,definitions=SOURCE['definitions'],encounters=SOURCE['enemyEncounters'])
  self.assertTrue(enemies.resolve(state)['nativeKnown'])
  for definition in state['definitions']:
   for ref in definition['abilityReferences']:
    if ref['kind']=='leader':continue
    ability=data['ability'][ref['id']]
    self.assertEqual(admission.graph_issues(ref['id'],0 if ability.get('tier') else -1,data=data,passive=ref['kind']=='unique'),[])

 def test_new_hero_handler_runs_to_a_terminal_outcome_without_submission(self):
  initial,squad=fixture(era_level=100)
  result=runtime.run(native_battle(source=SOURCE),squad,initial,NOW,MISSION,
   targeting_constants=NativeConstants(DATA_VERSION,'TARGET_RANDOM_WEIGHTED_SWITCH','default_pve',True),
   settings=current_settings(),finish_settings=current_finish_settings(),event_window=window(),data=gac_buff_criteria.data())
  self.assertTrue(result['completedEncounter'],result['blockers']);self.assertFalse(result['resultSubmitted'])
  self.assertGreater(result['turns'],0);self.assertGreater(result['actions'],0)
  self.assertTrue(any('t5tot8' in key for u in result['runtime'].units.values() for key in u.abilities))

 def test_mixed_or_changed_definitions_and_modified_source_proofs_fail_closed(self):
  original=dict(battleType=11,definitions=SOURCE['definitions'],encounters=SOURCE['enemyEncounters'])
  state=deepcopy(original);state['definitions'][0]['actionCountMax']+=1
  self.assertFalse(enemies.resolve(state)['nativeKnown'])
  state=deepcopy(original);state['encounters'][0]['cells'][0]['definition']='PVE_DRYAX:COLISEUM_A_NORMAL_T1_T4'
  self.assertFalse(enemies.resolve(state)['nativeKnown'])
  loader=q._load;proof=deepcopy(loader('coliseum-dryax-tier5-qualification.json.gz'));proof['currentProofSha256']='0'*64
  with patch.object(q,'_load',side_effect=lambda name:proof if name=='coliseum-dryax-tier5-qualification.json.gz' else loader(name)):
   with self.assertRaises(ValueError):q.boss_catalogue('DRYAX',proof['metadataVersion'])
