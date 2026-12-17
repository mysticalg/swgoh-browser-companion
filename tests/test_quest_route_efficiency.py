import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questcombat as q
from protocol import field,decode,text

TAG='species_droid'
def composition(count,campaign='C01L'):
 return dict(campaign=campaign,categories=[TAG],units=[dict(categories=[TAG]) for _ in range(count)])
def option(key,cost,priority=0):return dict(id=key,cost=cost,missionPriority=priority)

class RouteEfficiencyTests(unittest.TestCase):
 def test_more_matching_enemies_per_energy_beats_first_route(self):
  catalogue={'few':composition(1),'many':composition(8)}
  row=dict(enemyCategory=TAG,remaining=50)
  self.assertLess(q.enemy_route_rank(option('many',10,1),row,catalogue),q.enemy_route_rank(option('few',6),row,catalogue))
 def test_final_single_defeat_uses_cheaper_matching_route(self):
  catalogue={'few':composition(1),'many':composition(8)}
  row=dict(enemyCategory=TAG,remaining=1)
  self.assertLess(q.enemy_route_rank(option('few',6),row,catalogue),q.enemy_route_rank(option('many',10),row,catalogue))
 def test_capture_does_not_discard_other_matches_or_guide_fallbacks(self):
  missions={key:dict(cost=[dict(minQuantity=cost)]) for key,cost in (('few',6),('many',10),('guide',6))}
  profile=dict(_campaignEnemyCatalogue={'few':composition(1),'many':composition(8)})
  with patch.object(q,'MISSIONS',missions),patch.object(q,'ENEMY_GUIDE_ROUTES',{TAG:['guide']}):
   routes,captured=q.enemy_mission_routes(profile,TAG)
  self.assertEqual(routes,['many','few','guide'])
  self.assertEqual(len(captured['units']),8)
 def test_locked_best_route_does_not_exclude_available_route_in_another_campaign(self):
  keys=['C01L:M01:N01:4:Mi01','C01H:M01:N01:4:Mi01']
  def identifier(key):
   c,m,n,d,i=key.split(':');return field(1,c)+field(2,m)+field(3,n)+field(4,int(d))+field(5,i)
  class Session:_initial={62:[field(1,identifier(keys[0]))+field(2,3),field(1,identifier(keys[1]))+field(2,7)]}
  condition=dict(enemyCategory=TAG,remaining=50,enemyMissionCandidates=keys,battleCampaign='C01L')
  profile=dict(energy=[dict(type=1,current=100),dict(type=5,current=100)])
  entries={key:dict(combat=1,requirements=[],supplied=False) for key in keys}
  with patch.object(q,'ENTRY',entries),patch.object(q,'legacy_entry',side_effect=lambda initial,entry:entry),patch.object(q,'event_squad',return_value=b'squad'):
   plan=q.battle_plan(Session(),profile,condition)
  self.assertEqual(plan['id'],keys[1])

 def test_public_conditions_preserve_ui_state_without_internal_route_arrays(self):
  row=dict(id='q',description='Defeat enemies',available=True,remaining=10,enemyMission='selected',enemyMissionCandidates=['route'+str(i) for i in range(1000)])
  public=q.public_conditions([row])[0]
  self.assertEqual(public['candidateRouteCount'],1000)
  self.assertEqual(public['enemyMission'],'selected')
  self.assertTrue(public['available'])
  self.assertNotIn('enemyMissionCandidates',public)
  self.assertEqual(len(row['enemyMissionCandidates']),1000)

 def test_observed_wrong_enemy_lineup_overrides_stale_quest_go_link(self):
  stale='C01L:M01:N01:4:Mi04';good='C01L:M05:N01:4:Mi12';tag='selftag_stormtrooper'
  profile=dict(_campaignEnemyCatalogue={stale:dict(units=[dict(categories=['species_droid'])],categories=['species_droid']),good:dict(units=[dict(categories=[tag])],categories=[tag])})
  routes,_=q.enemy_mission_routes(profile,tag,'CAMPAIGN?element_id=C01L:M01:NORMAL_DIFF:N01:Mi04')
  self.assertNotIn(stale,routes)
  self.assertEqual(routes[0],good)

 def test_stale_ewok_link_is_excluded_on_a_new_session_without_cached_lineup(self):
  stale='C01L:M01:N01:4:Mi04'
  routes,_=q.enemy_mission_routes({},'selftag_stormtrooper','CAMPAIGN?element_id=C01L:M01:NORMAL_DIFF:N01:Mi04')
  self.assertNotIn(stale,routes)
  self.assertTrue(routes)

 def test_native_previews_add_routes_without_claiming_observed_enemy_counts(self):
  tag='selftag_fifthbrother';key='C01H:M03:N01:4:Mi03'
  routes,captured=q.enemy_mission_routes({},tag)
  self.assertEqual(routes[0],key)
  self.assertIsNone(captured)
  self.assertEqual(q.matching_enemy_count({},tag),0)
  self.assertIn('PVE_FIFTHBROTHER:ELITE',q.ENEMY_PREVIEWS['missionPreviews'][key])

 def test_mixed_survival_uses_cantina_with_one_actor_from_each_side(self):
  keys=['C01L:M01:N01:4:Mi01','C01H:M01:N01:4:Mi01']
  def identifier(key):
   c,m,n,d,i=key.split(':');return field(1,c)+field(2,m)+field(3,n)+field(4,int(d))+field(5,i)
  units=['BADBATCHECHO','GREEDO']
  initial={5:[b''.join(field(1,field(1,b)+field(2,b+':SEVEN_STAR')+field(8,7)+field(9,85)) for b in units)],62:[field(1,identifier(k))+field(2,7) for k in keys]}
  session=type('Session',(),{'_initial':initial})()
  quest=dict(id='mixed',claimed=False,ready=False,target=1,current=0,description='Win with at least 1 Light Side and 1 Dark Side character surviving',shardRequirements=[])
  profile=dict(serverTime=1,roster=[dict(definition=b) for b in units],energy=[dict(type=1,current=100),dict(type=5,current=100)])
  with patch.object(q,'overview',return_value=[quest]):row=q.conditions(initial,profile)[0]
  entries={k:dict(combat=1,requirements=[],supplied=False) for k in keys}
  with patch.object(q,'ENTRY',entries):plan=q.battle_plan(session,profile,row)
  self.assertIsNotNone(plan)
  self.assertEqual(plan['id'],keys[1])
  self.assertEqual({text(decode(c),2).split(':')[0] for c in decode(plan['squad'])[1]},set(units))


 def test_alignment_shortcut_preserves_neutral_unknown_and_dual_sided_actors(self):
  with patch.dict(q.DATA['units'],{'QA_LIGHT':dict(categories=['alignment_light']),'QA_DARK':dict(categories=['alignment_dark']),'QA_BOTH':dict(categories=['alignment_dark','alignment_light'])}):
   self.assertFalse(q.campaign_allows_required_bases('C01D:node',['QA_LIGHT']))
   self.assertFalse(q.campaign_allows_required_bases('C01L:node',['QA_DARK']))
   self.assertTrue(q.campaign_allows_required_bases('C01H:node',['QA_LIGHT','QA_DARK']))
   self.assertTrue(q.campaign_allows_required_bases('C01L:node',['QA_BOTH','UNKNOWN']))
   self.assertTrue(q.campaign_allows_required_bases('C01D:node',['QA_BOTH','UNKNOWN']))

 def test_captured_enemy_route_cannot_override_required_actor_alignment(self):
  tag='selftag_vader';dark='C01D:M06:N01:4:Mi06';neutral='C01H:M01:N01:4:Mi07'
  profile=dict(_campaignEnemyCatalogue={dark:dict(campaign='C01D',categories=[tag],units=[dict(categories=[tag])]),neutral:dict(campaign='C01H',categories=[tag],units=[dict(categories=[tag])])})
  routes,captured=q.enemy_mission_routes(profile,tag,required_bases=['CHIEFCHIRPA'])
  self.assertNotIn(dark,routes)
  self.assertEqual(routes[0],neutral)
  self.assertEqual(captured['campaign'],'C01H')

if __name__=='__main__':unittest.main()
