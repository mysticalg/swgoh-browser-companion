"""Tournament final states and actual native delay-provider admission."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import gac_result_payload as result,gac_effect_criteria as effects

def squad(identity='enemy',definition='VADER:SEVEN_STAR'):
 return field(1,field(1,identity)+field(2,definition))

class GacResult(unittest.TestCase):
 def test_uses_entered_opponents_and_keeps_unknown_player_health_absent(self):
  packet=field(1,12)+field(10,0)+field(4,field(1,squad()))
  finish=decode(result.victory(packet,dict(squad=squad('target-display-id'))));state=decode(first(finish,2))
  self.assertEqual(first(finish,7),9);self.assertEqual(first(finish,3),1);self.assertNotIn(11,finish)
  self.assertEqual(first(state,4),packet);self.assertNotIn(6,state);self.assertNotIn(7,state)
  defeated=decode(first(state,5));self.assertEqual(text(defeated,1),'enemy');self.assertEqual(text(defeated,5),'0');self.assertEqual(first(defeated,8),0)
 def test_mismatched_duplicate_or_unidentified_enemies_cannot_be_reported(self):
  for entered,target in [(squad(),squad(definition='HANSOLO:SEVEN_STAR')),(squad()+squad(),squad()+squad()),(squad(identity=''),squad())]:
   with self.subTest(entered=entered),self.assertRaises(ValueError):result.victory(field(1,1)+field(10,0)+field(4,field(1,entered)),dict(squad=target))
 def test_delay_requires_a_real_owned_tier_enemy_turn_meter_removal(self):
  data=effects.catalogue.data();ability='basicability_teebo';skill=next(k for k,v in data['skill'].items() if v.get('abilityReference')==ability)
  provider=dict(unit='TEEBO',ability=ability,skill=skill);unit=dict(definition='TEEBO:SEVEN_STAR',gear=13,skills={skill:6})
  proof=effects.proof(provider,unit,'delay',[])
  self.assertIsNotNone(proof);self.assertIn('delay',proof['tags'])
  self.assertTrue(all(g['type']==2 and 'SPEED_FILL' in data['effect'][g['id']]['param'] for g in proof['effectEvidence']))
