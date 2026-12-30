"""Current public-source continuity stays narrow and preserves prior proofs."""
from copy import deepcopy
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import coliseum_data_qualification as q,gac_buff_criteria,coliseum_era_inputs as era

NAME='coliseum-current-source-continuity.json.gz'

class SourceContinuity(unittest.TestCase):
 def test_all_supported_bosses_bind_exact_compared_missions_and_overcharge(self):
  cert=q._load(NAME);data=gac_buff_criteria.data()
  for boss in ('DRYAX','TERENTATEK','PIRATEATST'):
   with self.subTest(boss=boss):
    prior=q.boss_catalogue(boss,cert['priorMetadataVersion']);current=q._continuity_boss_proof(boss,cert['metadataVersion'])
    self.assertEqual(current['metadataVersion'],cert['metadataVersion'])
    self.assertEqual(current['compiledChecks'],prior['compiledChecks'])
    self.assertEqual(current['dailyActionCaps'],prior['dailyActionCaps'])
    self.assertEqual(current['missionInputs'],prior['missionInputs'])
    self.assertEqual(set(cert['bosses'][boss]['fullMissions']),set(current['missionInputs'])-({'DIFF12'} if boss in ('TERENTATEK','PIRATEATST') else set()))
    mission=dict(campaign='ERA',map='COLISEUM',difficulty=4,node=boss,mission='DIFF01')
    bound=q.current_data(data,mission,metadata_version=cert['metadataVersion'],segmented_content_version=cert['segment'])
    values,proof=era.overcharge_stats('ERA11_ROGUEONE',{'max_health_percent_speed_stat_group_01':1},enabled=True,data=bound)
    self.assertGreater(values[55],0);self.assertEqual(proof['metadataVersion'],cert['metadataVersion'])
    self.assertNotIn('coliseumCurrentData',data)
    with self.assertRaises(ValueError):q.current_data(data,mission,metadata_version='0.41.1:unobserved',segmented_content_version=cert['segment'])
    with self.assertRaises(ValueError):q.current_data(data,mission,metadata_version=cert['metadataVersion'],segmented_content_version='unobserved')

 def test_incomplete_consumed_inputs_or_changed_prior_proof_cannot_bind(self):
  original=q._load;cert=deepcopy(original(NAME))
  for kind in ('prior','table','effect','mission'):
   bad=deepcopy(cert)
   if kind=='prior':bad['bosses']['DRYAX']['priorProofSha256']='0'*64
   elif kind=='table':bad['sourceTables']['4024']['equal']=False
   elif kind=='effect':bad['bosses']['DRYAX']['comparisons']['effects'].popitem()
   else:bad['bosses']['DRYAX']['fullMissions'].popitem()
   # Even a self-consistent altered certificate cannot omit consumed rows.
   bad['segments'][bad['segment']]['sourceGameplaySha256']=q._digest(dict(tables=bad['sourceTables'],bosses=bad['bosses']))
   with self.subTest(kind=kind),patch.object(q,'_load',side_effect=lambda name:bad if name==NAME else original(name)):
    with self.assertRaises(q.UnsupportedQualification):q.boss_catalogue('DRYAX',cert['metadataVersion'])
