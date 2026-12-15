import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import gac_frozen_abilities as frozen,gac_unique_buff_providers as rare

class FrozenAbilities(unittest.TestCase):
 def test_native_unlocked_base_is_distinct_from_missing_unknown_rank(self):
  provider=next(p for p in rare.PROVIDERS if p['unit']=='ADMIRALACKBAR')
  unit=dict(definition='ADMIRALACKBAR:SEVEN_STAR',gear=5,level=40,skills={})
  admitted=frozen.admitted(provider,unit)
  self.assertEqual(admitted['abilityCatalogueTier'],0);self.assertIsNone(admitted['nativeRecordedSkillTier']);self.assertEqual(admitted['abilityTierSource'],'native-unlocked-base')
  self.assertEqual(unit['skills'],{})
  self.assertIsNone(frozen.admitted(provider,dict(unit,gear=0)))
  self.assertIsNone(frozen.admitted(provider,dict(unit,definition='UNKNOWN:SEVEN_STAR')))
 def test_native_recorded_skill_is_converted_by_required_skill_tier(self):
  p=next(p for p in rare.PROVIDERS if p['unit']=='ADMIRALACKBAR');unit=dict(definition='ADMIRALACKBAR:SEVEN_STAR',gear=5,skills={p['skill']:2})
  admitted=frozen.admitted(p,unit);self.assertEqual(admitted['abilityCatalogueTier'],3);self.assertEqual(admitted['nativeRecordedSkillTier'],2)
  for tier in (True,100,-2):self.assertIsNone(frozen.admitted(p,dict(unit,skills={p['skill']:tier})))

if __name__=='__main__':unittest.main()
