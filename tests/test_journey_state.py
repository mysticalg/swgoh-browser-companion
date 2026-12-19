import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import journey_state

class NativeBattleInputTests(unittest.TestCase):
 def test_saved_lifecycle_and_signed_cooldowns_are_retained(self):
  row=journey_state.unit_state(field(8,100)+field(14,1)+field(20,1)+field(6,field(1,'move')+field(2,(1<<64)-1)))
  self.assertTrue(row['isCommander']);self.assertTrue(row['unscathed']);self.assertTrue(row['unscathedExplicit'])
  self.assertEqual(row['abilityStates'],[dict(id='move',cooldown=-1)]);self.assertTrue(row['hasAbilityState'])
  default=journey_state.unit_state(field(8,100))
  self.assertFalse(default['unscathed']);self.assertFalse(default['unscathedExplicit']);self.assertEqual(default['abilityStates'],[])
  self.assertIsNone(journey_state.unit_state(b''))
 def test_squad_position_priority_preserves_proto_default_and_signed_int32(self):
  for raw,expected in [(b'',0),(field(79,0),0),(field(79,7),7),(field(79,2147483647),2147483647),(field(79,(1<<64)-1),-1),(field(79,(1<<64)-2147483648),-2147483648)]:
   definition=field(1,'HERO:SEVEN_STAR')+raw
   parsed=journey_state.adapt(field(11,definition))
   self.assertEqual(parsed['definitions'][0]['squadPositionPriority'],expected)
   self.assertEqual(journey_state.example(parsed)['definitions'][0]['squadPositionPriority'],expected)
 def test_progress_and_overkill_flags_keep_protocol_defaults_and_are_separate(self):
  missing=journey_state.cell(field(1,'missing'))
  required=journey_state.cell(field(1,'required')+field(11,1)+field(17,0))
  overkill=journey_state.cell(field(1,'overkill')+field(11,0)+field(17,1))
  self.assertFalse(missing['deathRequiredForEncounter']);self.assertFalse(missing['overkillItem'])
  self.assertTrue(required['deathRequiredForEncounter']);self.assertFalse(required['overkillItem'])
  self.assertFalse(overkill['deathRequiredForEncounter']);self.assertTrue(overkill['overkillItem'])
 def test_explicit_fields_are_decoded_without_guessing_missing_stats(self):
  stats=field(7,field(19,field(3,1)+field(6,12345)+field(8,2)))+field(8,85)
  state=field(8,100)+field(11,200)+field(15,1)
  enemy=field(1,'enemy')+field(2,'ENEMY:SEVEN_STAR')+field(6,stats)+field(15,state)
  definition=field(1,'ENEMY:SEVEN_STAR')+field(17,2)+field(18,3)+field(26,'ENEMY')+field(34,'affiliation_test')+field(59,field(1,'basic_move'))
  data=field(1,123)+field(9,456)+field(4,field(1,field(1,enemy))+field(3,'1'))+field(11,definition)
  parsed=journey_state.adapt(data,field(1,field(1,'owned')+field(2,'HERO:SEVEN_STAR')));summary=journey_state.summary(parsed)
  self.assertEqual(parsed['definitions'][0]['categories'],['affiliation_test']);self.assertEqual(parsed['definitions'][0]['abilityReferences'][0]['id'],'basic_move')
  self.assertEqual((parsed['definitions'][0]['actionCountMin'],parsed['definitions'][0]['actionCountMax']),(2,3))
  self.assertEqual(parsed['encounters'][0]['cells'][0]['battleStats'],[dict(id=1,legacyDecimal=None,unscaled=12345,scalar=2,value=None,normalizationIssue='Unsupported stat scalar override')])
  self.assertIsNone(parsed['playerCells'][0]['state']);self.assertEqual(summary['cellsWithExplicitHealth'],1);self.assertEqual(summary['explicitStatEntries'],1);self.assertFalse(summary['computedStatsVerified'])
 def test_present_zero_health_is_not_confused_with_missing_health(self):
  dead=journey_state.cell(field(1,'dead')+field(15,field(8,0)+field(11,100)))
  unknown=journey_state.cell(field(1,'unknown'))
  self.assertEqual(dead['state']['currentHealth'],0);self.assertIsNone(unknown['state'])
 def test_live_rancor_stat_encodings_have_the_same_verified_value(self):
  for legacy,modern,expected in [(2500000000,25000000000000,'250000'),(1000000,10000000000,'100'),(8250000,82500000000,'825'),(7500,75000000,'0.75')]:
   value,error=journey_state.normalized_stat(dict(legacyDecimal=legacy,unscaled=modern,scalar=None))
   self.assertEqual(value,expected);self.assertIsNone(error)
 def test_conflicting_encodings_and_scalar_overrides_stay_unknown(self):
  self.assertIsNone(journey_state.normalized_stat(dict(legacyDecimal=10000,unscaled=200000000,scalar=None))[0])
  self.assertIsNone(journey_state.normalized_stat(dict(legacyDecimal=None,unscaled=100,scalar=3))[0])
 def test_signed_native_stat_values_remain_negative(self):
  rows=journey_state.stat_rows(field(19,field(3,5)+field(5,(1<<64)-10000)+field(6,(1<<64)-100000000)))
  self.assertEqual(rows[0]['value'],'-1')

if __name__=='__main__':unittest.main()
