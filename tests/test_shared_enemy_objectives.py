import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questcombat as q, campaigns
from protocol import field,decode,first,text
NODE='C01L:M06:N01:4:Mi02'

def rows():
 result=[]
 for id,tag,base in [('troopers','affiliation_imperialtrooper',None),('mothma','affiliation_imperialtrooper','MONMOTHMA'),('mando','affiliation_imperialremnant','THEMANDALORIAN'),('grogu','species_droid','IG11')]:
  result.append(dict(id=id,description=id,kind='enemy-and-squad' if base else 'enemy-defeat',base=base,requiredBases=[base] if base else [],enemyCategory=tag,enemyMissionCandidates=[NODE],category=None,current=0,target=50,remaining=50,available=True))
 return result

def composition():
 return dict(units=[dict(categories=['affiliation_imperialtrooper']+(['affiliation_imperialremnant'] if i<2 else [])) for i in range(5)]+[dict(categories=['species_droid'])])

class SharedEnemyObjectivesTests(unittest.TestCase):
 def test_same_route_objectives_combine_and_other_routes_do_not(self):
  source=rows();extra=dict(source[-1],id='elsewhere',enemyMissionCandidates=['other'])
  selected=q.shared_targets(source[0],[*source,extra,dict(extra,id='locked',available=False)])
  self.assertEqual([r['id'] for r in selected],['troopers','mothma','mando','grogu'])
 def test_same_enemy_category_is_counted_once(self):
  targets=[dict(r,nativeEnemyCount=q.matching_enemy_count(composition(),r['enemyCategory'])) for r in rows()]
  criteria=decode(q.combined_stats(targets,b''))
  values={text(decode(r),1):first(decode(r),2) for r in criteria[8]}
  self.assertEqual(values,dict(affiliation_imperialtrooper=5,affiliation_imperialremnant=2,species_droid=1))
  self.assertEqual(len(criteria[8]),3)
 def test_native_victim_categories_are_sent_even_when_display_tag_differs(self):
  condition=dict(id='ewoks',kind='enemy-and-squad',enemyCategory='quest_stormtrooper',remaining=10)
  lineup=dict(units=[dict(categories=['affiliation_empire','selftag_stormtrooper','alignment_dark']) for _ in range(3)]+[dict(categories=['affiliation_empire','selftag_snowtrooper','alignment_dark'])])
  target=q.with_enemy_composition(condition,lineup)
  self.assertEqual(target['nativeEnemyCount'],0) # no guessed quest-only tag
  encoded=decode(q.combined_stats([target,target],b''))
  deaths={text(decode(r),1):first(decode(r),2) for r in encoded.get(8,[])}
  self.assertEqual(deaths,dict(affiliation_empire=4,selftag_stormtrooper=3,selftag_snowtrooper=1,alignment_dark=4))
  self.assertNotIn('quest_stormtrooper',deaths)
  self.assertEqual(target['nativeEnemyTotal'],4)

 def test_one_battle_checks_each_saved_counter(self):
  source=rows();calls=[]
  squad=b''.join(field(1,field(2,base+':SEVEN_STAR')) for base in ['MONMOTHMA','THEMANDALORIAN','IG11'])
  class Session:
   _initial={}
   def rpc(self,service,method,payload):
    calls.append(method)
    if method=='BattleStart':return {1:[field(1,123)+field(10,1)]}
    self._initial={21:[field(1,r['id'])+field(2,5 if i<2 else 2 if i==2 else 1)+field(3,50) for i,r in enumerate(source)]}
    return {}
  s=Session()
  with patch.object(q,'account_snapshot',return_value=dict(serverTime=1,roster=[])),patch.object(q,'conditions',side_effect=[source,[]]),patch.object(q,'battle_plan',return_value=dict(id=NODE,identifier=b'node',squad=squad)),patch.object(campaigns,'_capture_enemy_composition',return_value=composition()):
   _,result=q.run(s,dict(maxBattles=1),lambda _:None,enrich_result=False)
  self.assertEqual(calls,['BattleStart','BattleFinish'])
  self.assertEqual(result['battles'],1)
  self.assertEqual([r['current'] for r in result['results']],[5,5,2,1])
  self.assertTrue(all(r['status']=='progress verified' and r['sharedBattle'] for r in result['results']))
  self.assertEqual([r['submittedEnemyDefeats'] for r in result['results']],[5,5,2,1])

if __name__=='__main__':unittest.main()
