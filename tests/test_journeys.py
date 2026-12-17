import sys,unittest,gzip,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import journeys,events,objectives,upgrades,objective_resources
class JourneyTests(unittest.TestCase):
 def test_owned_character_cells_match_native_progress_flags_and_leader_role(self):
  inventory=b''.join(field(1,field(1,b)+field(2,b+':SEVEN_STAR')+field(8,7)+field(9,85)) for b in ['HERO','PARTNER'])
  entry=dict(combat=1,requirements=[dict(minimumRequiredUnitQuantity=2,maximumAllowedUnitQuantity=2)])
  with patch.object(events,'UNITS',{b:dict(type=1,categories=[]) for b in ['HERO','PARTNER']}):
   cells=[decode(c) for c in decode(events.event_squad({5:[inventory]},entry,4))[1]]
  self.assertEqual([first(c,11) for c in cells],[1,1]);self.assertEqual([first(c,12) for c in cells],[2,1])
 def test_preset_progress_flags_are_not_overwritten_by_owned_character_default(self):
  for flag in (False,True):
   cell=dict(unitId='loan',unitDefId='EVENT_HERO:SEVEN_STAR',cellIndex=0,progressItem=flag,overkillItem=True,squadUnitType=2)
   entry=dict(combat=1,forcedSquad=dict(cell=[cell]),requirements=[dict(minimumRequiredUnitQuantity=2,maximumAllowedUnitQuantity=2)])
   inventory=field(1,field(1,'partner')+field(2,'PARTNER:SEVEN_STAR')+field(8,7)+field(9,85))
   with patch.object(events,'UNITS',{'PARTNER':dict(type=1,categories=[])}):
    cells=[decode(c) for c in decode(events.event_squad({5:[inventory]},entry,4))[1]]
   self.assertEqual([first(c,11) for c in cells],[int(flag),1]);self.assertEqual(first(cells[0],17),1)
 def test_free_cleared_entry_probe_retreats_and_detects_any_resource_debit(self):
  mission='EVENTS:JOURNEY:HEROJOURNEY_JEDIKNIGHTREVAN:4:TIER01';parts=mission.split(':')
  ident=field(1,parts[0])+field(2,parts[1])+field(3,parts[2])+field(4,4)+field(5,parts[4]);parent=field(1,parts[0])+field(2,parts[1])+field(3,parts[2])+field(4,4)
  class Session:
   def __init__(self,remaining):self.remaining=remaining;self.finished=False;self.calls=[];self._initial={62:[field(1,ident)+field(2,5)]}
   def account(self):return dict(serverTime=1,roster=[],currencies=[dict(type=1,quantity=self.remaining if self.finished else 100),dict(type=2,quantity=896)],energy=[])
   def rpc(self,service,method,payload=b''):
    self.calls.append(method)
    if method=='GetEvents':return {1:[field(1,'event')+field(10,field(1,'instance')+field(7,parent))]}
    if method=='BattleStart':return {1:[field(1,123)+field(4,field(3,'1'))]}
    if method=='BattleFinish':self.finished=True;assert first(decode(payload),3)==3;return {}
    raise AssertionError('Unexpected request')
  row=dict(mission=mission,name='Revan',tier='TIER01',event='event',accountLocks=[],costs=[],serverCleared=True)
  for remaining in (100,99):
   s=Session(remaining)
   with patch.object(journeys,'coverage',return_value=[row]),patch.object(journeys.events,'event_squad',return_value=b''):
    _,r=journeys.probe_entry(s,dict(mission=mission),lambda _:None)
   self.assertEqual(s.calls,['GetEvents','BattleStart','BattleFinish']);self.assertTrue(r['results'][0]['retreatConfirmed']);self.assertFalse(r['results'][0]['mechanicsVerified']);self.assertEqual(bool(r['error']),remaining!=100);self.assertEqual(r['crystalsSpent'],0)
 def test_instant_promotion_matches_all_affordable_tiers_in_one_request(self):
  class Session:
   calls=0
   def __init__(self,observed_stars=4,remaining=45):self.observed_stars=observed_stars;self.remaining=remaining;self.update(2,100)
   def update(self,stars,shards):self._initial={5:[field(1,field(1,'unit')+field(2,'WAMPA:TWO_STAR')+field(8,stars))+field(5,field(1,'unitshard_WAMPA')+field(2,shards))]};self.stars=stars
   def account(self):return dict(roster=[dict(definition='WAMPA',stars=self.stars,gear=1,relic=0)],currencies=[dict(type=1,quantity=50000),dict(type=2,quantity=500)],level=85)
   def rpc(self,*args):
    self.calls+=1;self.update(self.observed_stars,self.remaining);return {1:[field(1,field(2,field(1,'unit')+field(8,4)))+field(2,field(4,field(1,'unitshard_WAMPA')+field(2,55)))]}
  for observed,remaining,valid in [(4,45,True),(4,60,False),(5,45,False)]:
   s=Session(observed,remaining);_,r=upgrades.run(s,dict(legendGoal='QUESTS',creditLimit=50000),lambda _:None,requirements=[dict(base='WAMPA',name='Wampa',kind='star',target=7)])
   self.assertEqual(s.calls,1);self.assertEqual(bool(r['error']),not valid);self.assertEqual(r['results'][0]['status'],'upgraded' if valid else 'unverified')
 def test_current_mando_tier_supplies_real_star_targets(self):
  ident=field(1,'EVENTS')+field(2,'JOURNEY')+field(3,'JOURNEY_MANDALORIAN')+field(4,4)+field(5,'TIER04')
  targets=journeys.prerequisite_targets({62:[field(1,ident)+field(2,3)]},dict(serverTime=1))
  self.assertIn(('THEMANDALORIAN','star',5),[(r['base'],r['kind'],r['target']) for r in targets]);self.assertIn(('CARADUNE','star',5),[(r['base'],r['kind'],r['target']) for r in targets])
  self.assertEqual(journeys.prerequisite_targets({62:[field(1,ident)+field(2,5)]},dict(serverTime=1)),[])
 def test_prerequisites_are_scoped_to_selected_guide(self):
  ident=field(1,'EVENTS')+field(2,'JOURNEY')+field(3,'JOURNEY_MANDALORIAN')+field(4,4)+field(5,'TIER04')
  initial={62:[field(1,ident)+field(2,3)]}
  self.assertTrue(journeys.prerequisite_targets(initial,dict(serverTime=1),'THEMANDALORIANBESKARARMOR'))
  self.assertEqual(journeys.prerequisite_targets(initial,dict(serverTime=1),'JEDIKNIGHTREVAN'),[])
 def test_prepare_rejects_unknown_guide_before_accessing_account(self):
  for payload in ({'guide':'missing'},{'guide':[]},{'creditLimit':1}):
   with self.subTest(payload=payload),self.assertRaises(ValueError):journeys.prepare(None,payload,lambda _:None)
 def test_prepare_passes_only_selected_requirements_to_upgrades(self):
  session=type('Session',(),{'_initial':{}})()
  profile=dict(currencies=[dict(type=1,quantity=2000),dict(type=2,quantity=5)])
  targets=[dict(base='CARADUNE',kind='star',target=5)]
  with patch.object(journeys,'account_snapshot',return_value=profile),patch.object(journeys,'prerequisite_targets',return_value=targets) as select,patch.object(__import__('modquests'),'credit_reserve',return_value=100),patch.object(upgrades,'run',return_value=(profile,{})) as run:
   _,result=journeys.prepare(session,{'guide':'THEMANDALORIANBESKARARMOR'},lambda _:None)
  self.assertEqual(select.call_args.args[2],'THEMANDALORIANBESKARARMOR')
  self.assertEqual(run.call_args.kwargs['requirements'],targets)
  self.assertEqual(run.call_args.args[1]['creditLimit'],1900)
  self.assertEqual(result['crystalsSpent'],0)

 def test_authentic_journey_runner_does_not_submit_a_generic_win(self):
  mission=next(iter(journeys.TIERS));p=mission.split(':');ident=field(1,p[0])+field(2,p[1])+field(3,p[2])+field(4,int(p[3]))+field(5,p[4])
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1)
   def rpc(self,service,method,*a):
    if method!='GetEvents':raise AssertionError('Synthetic Journey combat attempted')
    return {}
  row=dict(event='e',instance='instance',mission='t',missionName='Tier',name='Journey',identifier=ident,mode='win',progress=3)
  with patch.object(events,'event_plan',return_value=[row]),patch.object(events,'claim_all_free',return_value=(dict(serverTime=1),{})):
   _,result,_=events.run_events(Session(),authentic_only=True)
  self.assertEqual(result['results'][0]['status'],'unsupported encounter')
 def test_partial_character_preset_keeps_fixed_actor_and_required_owned_partner(self):
  cell=dict(unitId='loaned',unitDefId='EVENT_HERO:SEVEN_STAR',cellIndex=0,inheritFromDefinitionId='HERO',squadUnitType=2)
  entry=dict(combat=1,forcedSquad=dict(cell=[cell]),requirements=[dict(categoryId=['allowed'],minimumRequiredUnitQuantity=2,maximumAllowedUnitQuantity=2,mandatoryRosterUnit=[dict(id='HERO',slot=0),dict(id='PARTNER',slot=1)])])
  inventory=b''.join(field(1,field(1,b)+field(2,b+':SEVEN_STAR')+field(8,7)+field(9,85)) for b in ['HERO','PARTNER','OTHER'])
  with patch.object(events,'UNITS',{b:dict(type=1,categories=['allowed']) for b in ['HERO','PARTNER','OTHER']}):
   cells=[decode(c) for c in decode(events.event_squad({5:[inventory]},entry,4))[1]]
  self.assertEqual([text(c,1) for c in cells],['loaned','PARTNER']);self.assertEqual(text(cells[0],18),'HERO')
 def test_supplied_capital_is_merged_with_owned_ships_and_reinforcement(self):
  entry=next(t['entry'] for g in journeys.DATA['guides'] if g['unit']=='MILLENNIUMFALCON' for t in g['tiers'] if t['tier']=='TIER01')
  units=b''.join(field(1,field(1,'ship'+str(i))+field(2,'BH'+str(i)+':FOUR_STAR')+field(8,4)+field(9,85)) for i in range(4))
  meta={f'BH{i}':dict(type=2,capital=False,categories=['profession_bountyhunter'],crew=[]) for i in range(4)}
  with patch.object(events,'UNITS',meta):
   cells=[decode(c) for c in decode(events.event_squad({5:[units]},entry,15))[1]]
  self.assertEqual(len(cells),5);self.assertEqual(text(cells[0],2),'FOTF_DEVASTATOR:FOUR_STAR');self.assertEqual(first(cells[-1],12),5)
 def test_repeated_gear_uses_owned_piece_once_and_reserves_remaining_components(self):
  initial={5:[field(1,field(2,'CASSIANANDOR:SEVEN_STAR')+field(8,7)+field(19,1))+field(10,field(1,'A')+field(2,1))]}
  req=[dict(base='CASSIANANDOR',name='Cassian',kind='gear',target=2)]
  import traincraft,modquests
  with patch.object(objective_resources,'requirements',return_value=req),patch.dict(upgrades.DATA,{'units':{'CASSIANANDOR':{'1':['A','A']}},'equipment':{'A':{'level':1,'rarity':8}}}),patch.dict(traincraft.DATA,{'gearRecipes':{'A':'r'},'recipes':{'r':dict(ingredients=[dict(type=11,id='B',minQuantity=2,maxQuantity=2)])}}),patch.object(modquests,'needs',return_value={}):
   needs=objective_resources.needs(initial,dict(serverTime=1),None)
  self.assertEqual(needs['A'],2);self.assertEqual(needs['B'],2)
 def test_catalogue_keeps_starkiller_gl_and_native_loss_scripts_distinct(self):
  guide=next(g for g in journeys.DATA['guides'] if g['unit']=='STARKILLER');self.assertEqual(guide['system'],'journey-guide');self.assertEqual(len(guide['tiers']),5)
  rey=next(g for g in journeys.DATA['guides'] if g['unit']=='GLREY');self.assertEqual(rey['system'],'galactic-legend');self.assertTrue(any(t['conditionalCost'] for t in rey['tiers']))
  self.assertIn('gl_event_glahsoka_t1encounter01_lose_defeat_CE',journeys.DATA['effects']);self.assertTrue(all(not t['winMechanicsImplemented'] for g in journeys.DATA['guides'] for t in g['tiers']))
 def test_inherited_forced_squad_requires_owned_unit_and_preserves_native_fields(self):
  entry=dict(forcedSquad=dict(cell=[dict(unitId='NPC:0',unitDefId='NPC',cellIndex=0,inheritFromDefinitionId='CASSIANANDOR',progressItem=True,selectable=False)]),requirements=[dict(minimumUnitRarity=5)])
  self.assertIsNone(events.event_squad({5:[b'']},entry,4))
  initial={5:[field(1,field(1,'owned')+field(2,'CASSIANANDOR:SEVEN_STAR')+field(8,7)+field(9,85))]}
  cell=decode(first(decode(events.event_squad(initial,entry,4)),1));self.assertEqual(text(cell,18),'CASSIANANDOR');self.assertEqual(first(cell,16),0)
  self.assertTrue(events.squad_shortfalls({5:[b'']},entry))
 def test_gear_achievement_is_a_real_prerequisite_target(self):
  initial={21:[field(1,'Achievement_Fulcrum_2')+field(3,12)]}
  self.assertIn(dict(base='CASSIANANDOR',name='Cassian Andor',kind='gear',target=12),objectives.upgrade_targets(initial,dict(serverTime=1)))
 def test_gear_target_stops_at_requested_tier(self):
  initial={5:[field(1,field(1,'u')+field(2,'CASSIANANDOR:SEVEN_STAR')+field(8,7)+field(9,85)+field(19,12))]};profile=dict(roster=[dict(definition='CASSIANANDOR',stars=7,gear=12,relic=0)],level=85)
  with patch.object(objectives,'upgrade_targets',return_value=[dict(base='CASSIANANDOR',name='Cassian',kind='gear',target=12)]):self.assertEqual(upgrades.quotes(initial,profile,'QUESTS'),[])
 def test_unknown_gate_never_silently_unlocks_journey(self):
  self.assertIn('Unknown',journeys.gate({},'not-a-native-rule'))
  requirement=dict(evalType=1,requirementItem=[dict(type=105,id='prereq',value=1)])
  with patch.dict(journeys.DATA['requirements'],{'gate':requirement}):
   self.assertTrue(journeys.gate({},'gate'));self.assertIsNone(journeys.gate({21:[field(1,'prereq')+field(4,1)]},'gate'))
 def test_probe_refuses_locked_tier_without_battle_request(self):
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1,roster=[],energy=[],currencies=[])
   def rpc(self,service,method,*args):
    self.assertion=method
    if method!='GetEvents':raise AssertionError('Locked tier tried a battle')
    return {}
  s=Session();id=next(iter(journeys.TIERS));_,r=journeys.probe_entry(s,dict(mission=id),lambda _:None);self.assertEqual(r['results'][0]['status'],'blocked');self.assertEqual(s.assertion,'GetEvents')
 def test_direct_journey_runner_filters_selected_guide_and_keeps_server_verification(self):
  guide='THEMANDALORIANBESKARARMOR'
  selected=next(g for g in journeys.DATA['guides'] if g['unit']==guide)['tiers'][0]['id']
  other=next(g for g in journeys.DATA['guides'] if g['unit']!=guide)['tiers'][0]['id']
  def entry(key):
   c,m,n,d,i=key.split(':');return dict(identifier=field(1,c)+field(2,m)+field(3,n)+field(4,int(d))+field(5,i))
  claims=dict(claimed=1)
  with patch.object(journeys.events,'run_events',return_value=({},dict(results=[]),claims)) as run:
   _,result=journeys.run_tiers(type('Session',(),{'_initial':{}})(),dict(guide=guide,maxBattles=1),lambda _:None)
  self.assertFalse(run.call_args.kwargs['authentic_only'])
  self.assertEqual(run.call_args.kwargs['max_battles'],1)
  predicate=run.call_args.kwargs['event_filter']
  self.assertTrue(predicate(entry(selected)));self.assertFalse(predicate(entry(other)))
  self.assertEqual(result['rewardClaims'],claims)
 def test_journey_reward_activation_only_targets_selected_hero(self):
  import unlocks
  guide='JEDIKNIGHTREVAN';session=type('Session',(),{'_initial':{}})()
  activation=dict(unlocked=1,error=None)
  with patch.object(events,'run_events',return_value=({},dict(results=[]),{})),patch.object(unlocks,'unlock_quote',return_value={'count':1}) as quote,patch.object(unlocks,'unlock_available',return_value=({},activation)) as activate:
   _,result=journeys.run_tiers(session,dict(guide=guide,maxBattles=1),lambda _:None)
  self.assertEqual(quote.call_args.args[2],{guide})
  self.assertEqual(activate.call_args.kwargs['bases'],{guide})
  self.assertEqual(result['activation'],activation)
 def test_uncertain_journey_result_does_not_start_activation(self):
  import unlocks
  with patch.object(events,'run_events',return_value=({},dict(error='unverified'),{})),patch.object(unlocks,'unlock_available') as activate:
   journeys.run_tiers(object(),dict(guide='JEDIKNIGHTREVAN'),lambda _:None)
  activate.assert_not_called()

 def test_direct_journey_runner_rejects_invalid_selection_before_requests(self):
  for payload in (dict(guide='not-a-guide'),dict(maxBattles=True),dict(maxBattles=0),dict(maxBattles=101)):
   with patch.object(journeys.events,'run_events') as run:
    with self.assertRaises(ValueError):journeys.run_tiers(object(),payload,lambda _:None)
    run.assert_not_called()
if __name__=='__main__':unittest.main()
