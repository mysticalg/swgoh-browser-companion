import copy,sys,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questera
from protocol import field,decode,first

LESSON=dict(id='q',parentId='q',activity="Upgrade a unit's Era Level",base=None,level=None,current=0,target=1)
ERA='ERA11_ROGUEONE'

class Session:
 def __init__(self,level=0,advance=True,cost_delta=0):
  self.level=level;self.advance=advance;self.cost_delta=cost_delta;self.current=0;self.material=100;self.calls=[]
  schedule=questera.activities.ERAS[ERA]
  self.profile=dict(serverTime=int(schedule['unitRelease']['MOROFF'])//1000+1,level=85,currencies=[dict(type=50,quantity=10000),dict(type=2,quantity=150)])
  self.save()
 def save(self):
  unit=field(1,'moroff-owned-id')+field(2,'MOROFF:THREE_STAR')+field(8,3)
  self._initial={84:[field(1,ERA)+field(3,field(1,'MOROFF')+field(2,self.level))],5:[field(1,unit)+field(5,field(1,'era_upgrade_basic_1')+field(2,self.material))],21:[field(1,'q')+field(2,self.current)+field(3,1)]}
 def account(self):return copy.deepcopy(self.profile)
 def rpc(self,service,method,payload):
  self.calls.append((service,method,decode(payload)));target=first(decode(payload),2)
  q=questera.quote(self._initial,self.profile,dict(LESSON,level=target))
  self.profile['currencies'][0]['quantity']-=q['costs'][50]+self.cost_delta
  self.material-=q['materials']['era_upgrade_basic_1'];self.level=target
  if self.advance:self.current+=1
  self.save();return {}

def active_plans(initial,profile):
 state=decode(initial[21][0]);return [dict(LESSON,current=first(state,2))] if first(state,2)<1 else []

class EraLevelQuestTests(unittest.TestCase):
 def test_active_era_units_never_use_the_legacy_training_rpc(self):
  import upgrades,traincraft
  session=Session();profile=session.profile
  profile.update(level=49,currencies=[dict(type=1,quantity=10000000),dict(type=2,quantity=1000)])
  def held(base):
   table=traincraft.DATA['xpTables'][traincraft.DATA['unitXpTables'][base]]
   unit=field(1,'owned-unit')+field(2,base+':THREE_STAR')+field(8,3)+field(9,48)+field(10,table['47'])+field(19,1)
   profile['roster']=[dict(definition=base,level=48)]
   return {84:[field(1,ERA)],5:[field(1,unit)+field(5,field(1,'xp-mat-five-star')+field(2,10000))]}
  request=lambda base:[dict(base=base,name=base,kind='level',target=49)]
  initial=held('MOROFF')
  self.assertEqual(upgrades.quotes(initial,profile,'QUESTS',requirements=request('MOROFF')),[])
  initial.pop(84)
  self.assertTrue(any(row['kind']=='training' for row in upgrades.quotes(initial,profile,'QUESTS',requirements=request('MOROFF'))))
  initial=held('LUKESKYWALKER')
  self.assertTrue(any(row['kind']=='training' for row in upgrades.quotes(initial,profile,'QUESTS',requirements=request('LUKESKYWALKER'))))
 def test_quote_native_one_level_and_multi_level_costs(self):
  s=Session();q=questera.quote(s._initial,s.profile,LESSON)
  self.assertEqual(q['costs'],{50:100});self.assertEqual(q['materials'],{'era_upgrade_basic_1':5})
  q=questera.quote(s._initial,s.profile,dict(LESSON,base='MOROFF',level=3))
  self.assertEqual(q['costs'],{50:700});self.assertEqual(q['materials'],{'era_upgrade_basic_1':30})
 def test_fresh_owned_era_unit_with_no_status_row_starts_at_zero(self):
  s=Session();s._initial[84]=[field(1,ERA)]
  row=questera.quote(s._initial,s.profile,LESSON)
  self.assertEqual((row['beforeLevel'],row['level']),(0,1))
 def test_future_era_unit_is_excluded_even_when_owned(self):
  s=Session();s._initial[5][0]+=field(1,field(1,'bail-owned')+field(2,'BAILORGANA:THREE_STAR')+field(8,3))
  q=questera.quote(s._initial,s.profile,LESSON);self.assertEqual(q['base'],'MOROFF')
  self.assertIsNone(questera.quote(s._initial,s.profile,dict(LESSON,base='BAILORGANA')))
 def test_no_spend_if_full_recipe_chain_is_unaffordable(self):
  s=Session();s.profile['currencies'][0]['quantity']=200
  self.assertIsNone(questera.quote(s._initial,s.profile,dict(LESSON,level=3)))
  s=Session();s.material=1;s.save();self.assertIsNone(questera.quote(s._initial,s.profile,LESSON))
 def test_star_gate_expired_era_and_unknown_level_are_blocked(self):
  s=Session();s.profile['serverTime']=0;self.assertIsNone(questera.quote(s._initial,s.profile,LESSON))
  s=Session();self.assertIsNone(questera.quote(s._initial,s.profile,dict(LESSON,level=999)))
  s._initial[5]=[field(1,field(1,'owned')+field(2,'MOROFF:TWO_STAR')+field(8,2))]
  self.assertIsNone(questera.quote(s._initial,s.profile,LESSON))
 def test_planner_skips_entitlement_and_shard_gates(self):
  s=Session()
  for flag in ('claimed','ready','passGated','claimBlocked','shardRequirements'):
   parent=dict(id='q',description=LESSON['activity'],current=0,target=1,**{flag:True})
   with patch.object(questera.objectives,'overview',return_value=[parent]):self.assertEqual(questera.plans(s._initial,s.profile),[])
 def test_named_era_unit_uses_localized_name_and_exact_level(self):
  s=Session();parent=dict(id='named',description='Upgrade Edrio Two Tubes to Era Level 16',current=0,target=16)
  with patch.object(questera.objectives,'overview',return_value=[parent]):rows=questera.plans(s._initial,s.profile)
  self.assertEqual((rows[0]['base'],rows[0]['level']),('EDRIOTWOTUBES',16))
 def test_one_native_request_verifies_cost_level_and_quest(self):
  s=Session()
  with patch.object(questera,'plans',side_effect=active_plans):_,r=questera.run(s,{},lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(r['upgraded'],1);self.assertEqual(r['spent'],{50:100});self.assertEqual(r['crystalsSpent'],0)
  self.assertEqual(len(s.calls),1);self.assertEqual(s.calls[0][:2],('SagaRpc','LevelUpEraUnit'))
  self.assertEqual(first(s.calls[0][2],1),b'MOROFF');self.assertEqual(first(s.calls[0][2],2),1)
 def test_cost_mismatch_and_stalled_counter_never_retry(self):
  for s in (Session(cost_delta=1),Session(advance=False)):
   with patch.object(questera,'plans',side_effect=active_plans):_,r=questera.run(s,{},lambda _:None)
   self.assertIsNotNone(r['error']);self.assertEqual(len(s.calls),1)
 def test_upgrades_toggle_controls_smart_and_complete_all_integration(self):
  import smart,questcomplete
  for enabled in (False,True):
   s=Session();s._initial={};s.profile.update(roster=[],dailies=[])
   value=(s.account(),dict(results=[]))
   with ExitStack() as stack:
    stack.enter_context(patch.object(questcomplete.objectives,'overview',return_value=[]))
    for module,name in ((questcomplete.objectives,'run'),(questcomplete.questlevels,'run'),(questcomplete.questmissions,'clear_required'),(questcomplete.questmissions,'run'),(questcomplete.questcombat,'run'),(questcomplete.lightspeed,'run'),(questcomplete.upgrades,'run'),(questcomplete.questskills,'run'),(questcomplete.questgear,'run'),(questcomplete.questmodlevels,'run'),(questcomplete.modquests,'run'),(questcomplete.fleet,'quest_upgrades'),(questcomplete.questcollection,'run'),(questcomplete.smart,'run')):
     stack.enter_context(patch.object(module,name,return_value=value))
    era=stack.enter_context(patch.object(questcomplete.questera,'run',return_value=value))
    _,result=questcomplete.run(s,dict(autoUpgrades=enabled,autoResources=False,autoFarming=False,maxPasses=1),lambda _:None)
   self.assertIsNone(result['error']);self.assertEqual(era.call_count,int(enabled))

if __name__=='__main__':unittest.main()
