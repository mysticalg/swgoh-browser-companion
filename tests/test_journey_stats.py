import sys,unittest,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,varint
import journey_stats as stats
import journey_state
import journey_native_stats

def unit(base='MISSIONVAO',**kwargs):
 return dict(base=base,level=60,rarity=3,gear=4,relic=1,equipment=[],mods=[],**kwargs)

class JourneyStatsTests(unittest.TestCase):
 def test_native_mission_vao_display_values(self):
  computed=stats.character(unit())
  self.assertEqual({k:computed['stats'][k] for k in ('1','2','3','4','5')},{'1':4233,'2':197,'3':324,'4':165,'5':117})
  self.assertEqual(stats.initialize(computed)['currentProtection'],0)
 def test_native_unmodified_wampa_and_protocol_shield_id(self):
  u=unit('WAMPA');u.update(level=1,rarity=4,gear=1)
  c=stats.character(u);self.assertEqual(c['stats']['1'],676);self.assertEqual(c['stats']['6'],49)
  state=stats.initialize(dict(stats={'1':100,'28':45,'25':999}))
  self.assertEqual(state['maxProtection'],45);self.assertEqual(state['turnPercent'],0)
 def test_percent_mods_and_sets_apply_to_progression_before_current_gear(self):
  u=unit('ZAALBAR');u.update(level=70,rarity=4,gear=8)
  plain=stats.character(u);gear=stats.DATA['unitData']['ZAALBAR']['gearLvl']['8']['gear'][0]
  u['equipment']=[gear];u['mods']=[dict(set=1,level=15,stats=[(55,10000000)]) for _ in range(2)]
  c=stats.character(u);base=c['contributions']['base']['1']
  self.assertEqual(c['contributions']['mods']['1'],int(base*.3)) # 20% primaries + 10% set
  self.assertGreaterEqual(c['stats']['1'],plain['stats']['1'])
 def test_relic_mastery_changes_health_and_survival_state(self):
  u=unit('ZAALBAR');u.update(level=85,rarity=7,gear=13)
  low=stats.character(u);u['relic']=9;high=stats.character(u)
  self.assertGreater(high['stats']['1'],low['stats']['1']);self.assertGreater(high['stats']['61'],0)
  self.assertEqual(stats.initialize(high)['currentHealth'],high['stats']['1'])
 def test_resumed_zero_health_and_protection_are_preserved(self):
  c=dict(stats={'1':100,'28':50});resume=dict(currentHealth=0,maxHealth=120,currentProtection=0,maxProtection=55,turnPercent='12.5')
  r=stats.initialize(c,resume);self.assertEqual(r['currentHealth'],0);self.assertFalse(r['alive']);self.assertEqual(r['maxHealth'],120)
  self.assertEqual(r['currentProtection'],0);self.assertEqual(r['turnPercent'],12.5)
 def test_resume_percentages_and_incomplete_resume_are_distinct(self):
  c=dict(stats={'1':200,'28':80});r=stats.initialize(c,dict(healthPercent='25',protectionPercent='50',turnPercent='0'))
  self.assertEqual((r['currentHealth'],r['currentProtection']),(50,40))
  with self.assertRaises(stats.UnsupportedStats):stats.initialize(c,dict(currentHealth=1))
  with self.assertRaises(stats.UnsupportedStats):stats.initialize(c,dict(healthPercent='NaN',protectionPercent='50',turnPercent='0'))
 def test_raw_mod_fixed_point_decode_and_unknown_scalar_refusal(self):
  raw=field(2,'151')+field(4,15)+field(12,field(2,field(3,55)+field(6,10000000)))
  self.assertEqual(stats.mod_input(raw)['stats'],[(55,10000000)])
  with self.assertRaises(stats.UnsupportedStats):stats.mod_input(raw+field(13,field(2,field(3,5)+field(6,100)+field(8,2))))
 def test_adapter_resolves_owned_ids_and_does_not_initialize_event_overrides(self):
  raw=field(1,'owned')+field(2,'MISSIONVAO:THREE_STAR')+field(8,3)+field(9,60)+field(19,4)
  initial={5:[field(1,raw)]};state=journey_state.adapt(b'',field(1,field(1,'owned')+field(2,'MISSIONVAO:THREE_STAR')))
  self.assertTrue(stats.resolve(state,initial)['playerStatsReady'])
  state['playerCells'][0]['statControls']={'table':'level_scaled'}
  self.assertFalse(stats.resolve(state,initial)['playerStatsReady'])
 def test_missing_owned_units_and_unsupported_ships_remain_blocked(self):
  state=journey_state.adapt(b'',field(1,field(1,'unknown')+field(2,'MISSIONVAO:THREE_STAR')))
  self.assertFalse(stats.resolve(state,{})['playerStatsReady'])
  with self.assertRaises(stats.UnsupportedStats):stats.character(unit('MILLENNIUMFALCON'))
 def test_separate_encounter_resume_state_wins_over_fresh_defaults(self):
  raw=field(1,'owned')+field(2,'MISSIONVAO:THREE_STAR')+field(8,3)+field(9,60)+field(19,4)
  resume=field(1,'owned')+field(8,100)+field(16,0)+field(10,'25')
  state=journey_state.adapt(field(4,field(2,resume)),field(1,field(1,'owned')+field(2,'MISSIONVAO:THREE_STAR')))
  r=stats.resolve(state,{5:[field(1,raw)]})['players'][0]
  self.assertTrue(r['supported']);self.assertEqual(r['initialState']['currentHealth'],100)
 def test_native_override_controls_cannot_disappear(self):
  override=varint(17*8+1)+struct.pack('<d',1.5)+field(22,'scaled_table')+field(23,65)
  c=journey_state.cell(field(6,override))
  self.assertEqual(c['statControls']['multiplier'],1.5);self.assertEqual(c['statControls']['eraLevel'],65)
 def test_native_rancor_replacement_stats_and_empty_progression(self):
  # Read-only Revan Tier I input: base definition has 100k HP and 85 speed;
  # native ApplyUnitBattleStat replaces those with 250k/100, not their sum.
  replacement=field(19,field(3,1)+field(6,25000000000000))+field(19,field(3,5)+field(6,10000000000))
  enemy=field(1,'npc')+field(2,'PVE_RANCOR:JOURNEY_REVAN')+field(6,field(7,replacement)+field(8,50)+field(9,4))
  definition=field(1,'PVE_RANCOR:JOURNEY_REVAN')+field(19,1)+field(33,'standard-stat-table')+field(65,2)+field(50,field(19,field(3,1)+field(6,10000000000000)))
  state=journey_state.adapt(field(11,definition)+field(4,field(1,field(1,enemy))))
  r=stats.resolve(state,{})['enemies'][0]
  self.assertTrue(r['poolsSupported']);self.assertEqual(r['initialState']['currentHealth'],250000)
  self.assertEqual(r['computed']['stats']['5'],100);self.assertTrue(r['computed']['partial'])
  self.assertEqual(len(r['computed']['nativeStats']),62)
  state['definitions'][0]['progression']='unknown'
  self.assertFalse(stats.resolve(state,{})['enemyPoolsReady'])
 def test_event_overwrite_and_growth_are_not_silently_ignored(self):
  cell=dict(battleStats=[],statControls={});definition=dict(progression='standard-stat-table',combatType=1)
  with self.assertRaises(stats.UnsupportedStats):stats.event_pools(cell,definition)
  cell['statControls']['skipOverwrite']=True
  with self.assertRaises(stats.UnsupportedStats):stats.event_pools(cell,definition)
 def test_native_float_growth_and_percent_compounding_boundaries(self):
  # Original client capture: float32 8.4*85 truncates below714. The reference
  # calculator's decimal growth gives one extra STR and therefore extra HP.
  u=unit('ANAKINKNIGHT');u.update(level=85,rarity=7,gear=11)
  c=stats.character(u)
  self.assertEqual(c['nativeStats']['2'],976);self.assertEqual(c['stats']['2'],977)
  # Native compounds before truncation. This exact captured protection input
  # produces57193, while base + floor(base*percent) produces57192.
  u=unit('BASTILASHAN');u.update(level=85,rarity=7,gear=11,mods=[dict(set=4,level=15,stats=[(56,74454000)])])
  c=stats.character(u)
  self.assertEqual(c['nativeStats']['28'],57193);self.assertEqual(c['stats']['28'],57192)
  self.assertEqual(stats.initialize(c)['currentProtection'],57193)
 def test_native_query_defaults_and_protocol_aliases_are_distinct(self):
  c=stats.character(unit());self.assertEqual(c['nativeStats']['16'],0);self.assertEqual(c['stats']['16'],1.5)
  self.assertEqual(c['nativeStats']['18'],0);self.assertEqual(c['stats']['18'],.15)
  self.assertEqual(journey_native_stats.PROTOCOL_TO_INTERNAL[62],17)
  self.assertEqual(journey_native_stats.PROTOCOL_TO_INTERNAL[28],25)
 def test_native_relic_mastery_and_alias_queries(self):
  u=unit('KYLORENUNMASKED');u.update(level=85,rarity=7,gear=13,relic=7)
  c=stats.character(u);self.assertEqual(c['nativeStats']['61'],25)
  u['mods']=[dict(set=1,level=15,stats=[(41,5700000000),(48,25000000)])]
  modded=stats.character(u)['nativeStats']
  self.assertEqual(modded['41'],57);self.assertEqual(modded['31'],.25);self.assertEqual(modded['32'],.25)
  self.assertGreater(modded['6'],c['nativeStats']['6']);self.assertEqual(set(journey_native_stats.PROTOCOL_TO_INTERNAL.values()),set(range(1,63)))

if __name__=='__main__':unittest.main()
