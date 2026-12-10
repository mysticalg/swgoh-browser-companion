import sys,unittest,copy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import galactic_power as gp
from protocol import field

def unit(base='ANAKINKNIGHT',level=1,stars=1,gear=1,extra=b''):
 return field(1,'unit')+field(2,base+':'+gp.RARITIES[stars])+field(9,level)+field(8,stars)+field(19,gear)+extra
def initial(*units):return {5:[b''.join(field(1,u) for u in units)]}

class GalacticPowerTests(unittest.TestCase):
 def test_native_table_baselines_and_relic_level_factor(self):
  self.assertEqual(gp.roster(initial(unit()))['ANAKINKNIGHT']['galacticPower'],301)
  self.assertEqual(gp.roster(initial(unit(stars=2)))['ANAKINKNIGHT']['galacticPower'],451)
  self.assertEqual(gp.roster(initial(unit(level=85,stars=7,gear=13)))['ANAKINKNIGHT']['galacticPower'],14145)
  self.assertEqual(gp.roster(initial(unit(level=85,stars=7,gear=13,extra=field(22,field(1,3)))))['ANAKINKNIGHT']['galacticPower'],14904)
 def test_equipped_mods_add_power_but_stored_mods_do_not(self):
  mod=field(1,'mod')+field(2,'151')+field(4,15)+field(5,1)
  raw=initial(unit(level=85,stars=7,gear=13,extra=field(21,mod)))
  self.assertEqual(gp.roster(raw)['ANAKINKNIGHT']['galacticPower'],14325)
  raw=initial(unit(level=85,stars=7,gear=13));raw[5][0]+=field(13,mod)
  self.assertEqual(gp.roster(raw)['ANAKINKNIGHT']['galacticPower'],14145)
 def test_gear_slots_and_displayed_ability_tier_are_not_off_by_one(self):
  raw=initial(unit(extra=field(18,field(1,'gear')+field(2,0))))
  self.assertEqual(gp.roster(raw)['ANAKINKNIGHT']['galacticPower'],312)
  raw=initial(unit(extra=field(16,field(1,'basicskill_ANAKINKNIGHT')+field(2,0))))
  self.assertEqual(gp.roster(raw)['ANAKINKNIGHT']['galacticPower'],343)
 def test_tagged_skill_uses_its_native_override_value(self):
  id=next(id for id,tags in gp.DATA['skills'].items() if tags.get('8')=='zeta')
  raw=initial(unit(level=85,stars=7,gear=13,extra=field(16,field(1,id)+field(2,6))))
  self.assertEqual(gp.roster(raw)['ANAKINKNIGHT']['galacticPower'],17125)
 def test_crew_ships_use_current_character_power_and_native_rounding(self):
  raw=initial(unit('WEDGEANTILLES'),unit('XWINGRED2'))
  self.assertEqual(gp.roster(raw)['XWINGRED2']['galacticPower'],453)
  mod=field(2,'151')+field(4,1)+field(5,1)
  raw=initial(unit('WEDGEANTILLES',extra=field(21,mod)),unit('XWINGRED2'))
  self.assertEqual(gp.roster(raw)['XWINGRED2']['galacticPower'],456)
 def test_two_crew_rarity_and_size_modifiers_are_applied_before_final_floor(self):
  from protocol import decode
  self.assertEqual(gp.ship(decode(unit(stars=4)),dict(base='ship',crew=['A','B']),dict(A=301,B=301)),624)
 def test_crewless_ships_use_native_simulated_crew(self):
  self.assertEqual(gp.roster(initial(unit('HYENABOMBER')))['HYENABOMBER']['galacticPower'],6)
 def test_unknown_inputs_stay_unavailable_instead_of_becoming_zero(self):
  result=gp.roster(initial(unit('UNKNOWN')))
  self.assertIsNone(result['UNKNOWN']['galacticPower']);self.assertIn('unavailable',result['UNKNOWN']['powerUnavailable'])
  result=gp.roster(initial(unit('XWINGRED2')))
  self.assertIsNone(result['XWINGRED2']['galacticPower']);self.assertIn('crew',result['XWINGRED2']['powerUnavailable'])
 def test_published_and_adjacent_cached_profiles_receive_the_same_fresh_gp(self):
  import account_updates as updates
  p=dict(allyCode='123456789',roster=[dict(definition='ANAKINKNIGHT')]);s=SimpleNamespace(_initial=initial(unit()),_account_read_cache=('scope',1,copy.deepcopy(p)))
  with patch.object(updates,'_state',None):updates.publish(s,p)
  self.assertEqual(p['roster'][0]['galacticPower'],301);self.assertEqual(s._account_read_cache[2]['roster'][0]['galacticPower'],301)
  mod=field(2,'151')+field(4,1)+field(5,1);s._initial=initial(unit(extra=field(21,mod)))
  with patch.object(updates,'_state',None):updates.publish(s,p)
  self.assertEqual(p['roster'][0]['galacticPower'],303)

if __name__=='__main__':unittest.main()
