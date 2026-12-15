import sys,unittest,copy
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import grand_arena as ga,grand_arena_quests as quests,gac_effect_criteria as effects,questcombat as qc
from protocol import decode,first,text

DESCRIPTIONS=[('debuff','Inflict 100 debuffs in Grand Arena',2,100),('bonus','Gain 20 bonus moves or assists in Grand Arena',0,20),('stun','Stun enemies 20 times in Grand Arena',0,20),('dispel','Dispel allies 20 times in Grand Arena',0,20),('daze','Daze enemies 20 times in Grand Arena',0,20)]
def rows():return [dict(id=key,description=description,current=current,target=target,remaining=target-current,gacRequirement=quests.requirement(description,set())) for key,description,current,target in DESCRIPTIONS]
def match():return dict(mapId='map',defenses=[{}],usedUnitIds=[],frozenRoster=[dict(id=base,definition=base+':SEVEN_STAR',skills={skill:tier} if skill else {},level=85,gear=13) for base,skill,tier in (('ASAJVENTRESS','basicskill_ASAJVENTRESS',5),('CANDEROUSORDO','basicskill_CANDEROUSORDO',1),('T3_M4','specialskill_t3_m4_01',1),('MISSIONVAO','basicskill_MISSIONVAO',2),('ZAALBAR',None,0))])

class RemainingEffects(unittest.TestCase):
 def test_related_meta_reward_has_an_exact_scope_without_broadening_other_claims(self):
  self.assertTrue(quests.related_reward(dict(id='Achievement_Prestigious_TacticalGenius',name='Prestigious Tactical Genius',description='Complete all Tactical Genius achievements')))
  self.assertFalse(quests.related_reward(dict(id='unrelated',name='Prestigious Combat',description='Complete other objectives')))
 def test_daze_survives_the_real_pending_quest_classifier(self):
  import types
  objective=dict(id='Achievement_TacticalGenius_8',parentId='Achievement_TacticalGenius_8',name='Tactical Genius: Daze Enemies',description='Daze enemies 20 times in Grand Arena',current=0,target=20,ready=False,claimed=False,shardRequirements=[])
  with patch.object(qc,'candidates',return_value=[objective]):
   pending=quests.pending(types.SimpleNamespace(_initial={}),dict(serverTime=1000,roster=[]))
  self.assertEqual(len(pending),1);self.assertEqual(pending[0]['gacRequirement']['nativeEffect'],'daze_debuff');self.assertEqual(pending[0]['kind'],'manual-gac')
 def test_native_party_covers_five_families_with_exact_effect_tags(self):
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='5v5')}}):plan,reason=quests.select_squad(match(),rows())
  self.assertIsNone(reason);self.assertEqual({r['id'] for r in plan['targets']},{r['id'] for r in rows()});self.assertLessEqual(len(plan['units']),5)
  for row in plan['targets']:
   proof=row['gacProvider'];self.assertIn(row['gacRequirement']['nativeEffect'],proof['tags']);self.assertTrue(proof['effects'])
   side=2 if row['id'] in ('bonus','dispel') else 3
   self.assertTrue(all(t['battleSide']==side for grant in proof['effectEvidence'] for t in grant['targets']))
  stats=decode(quests.criteria(plan['targets'],plan['squad'],3));counters={text(decode(v),1):first(decode(v),2) for v in stats[3]}
  self.assertEqual(counters['countable_debuff'],98);self.assertGreaterEqual(counters['paralysis_debuff'],20);self.assertEqual(counters['daze_debuff'],20);self.assertEqual(counters['dispel_ally'],20);self.assertEqual(first(stats,21),20)
  self.assertNotIn('debuff',counters) # No invented generic alias.
 def test_wrong_side_and_unmapped_locked_ability_never_admit(self):
  unit=dict(match()['frozenRoster'][0],base='ASAJVENTRESS')
  selected,proof=effects.choose([unit],[],'paralysis_debuff',qc.DATA['abilities'],qc.DATA['units'])
  self.assertIsNotNone(proof)
  provider={k:proof[k] for k in ('unit','ability','skill')}
  graph=copy.deepcopy(effects.graph(provider['ability'],proof['abilityCatalogueTier']))
  for effect,path in graph:
   for target in effect.get('target',[]):target['battleSide']=2
  with patch.object(effects,'graph',return_value=graph):self.assertIsNone(effects.proof(provider,unit,'paralysis_debuff',qc.DATA['units'][unit['base']]['categories']))
  self.assertIsNone(effects.proof(dict(provider,ability='invented'),unit,'paralysis_debuff',[]))
 def test_mode_boundaries_and_unknown_family_remain_closed(self):
  for _,description,_,_ in DESCRIPTIONS:
   self.assertTrue(quests.requirement(description,set())['supported'])
   self.assertIsNone(quests.requirement(description.replace('Grand Arena','Squad Arena'),set()))
  self.assertIsNone(quests.requirement('Conquer 10 Territories in Grand Arena',set()))

if __name__=='__main__':unittest.main()
