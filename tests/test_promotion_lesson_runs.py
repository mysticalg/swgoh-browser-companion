import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questpromotions as qp,objectives,activities
from protocol import field

class Session:
 def __init__(self):
  self.current=0;self.claimed=False;self.calls=[];self.profile=dict(serverTime=1,currencies=[dict(type=2,quantity=150)],roster=[]);self.save()
 def save(self):self._initial={21:[field(1,'lesson')+field(2,self.current)+field(3,2)+field(4,int(self.claimed))]}
 def account(self):return copy.deepcopy(self.profile)

class PromotionLessonRunTests(unittest.TestCase):
 def row(self,s):
  return [dict(id='lesson',parentId='lesson',activity='Promote 2 Characters',current=s.current,target=2,requirements=[dict(base='REY',name='Rey',kind='star',target=2)],action=True)] if s.current<2 else []
 def run_fake(self,s,advance=True):
  def upgrade(*args,**kwargs):
   s.calls.append('promote')
   if advance:s.current+=1
   s.save();return s.account(),dict(results=[dict(status='upgraded')],creditsSpent=0,error=None)
  def claim(*args,**kwargs):s.calls.append('claim');s.claimed=True;s.save();return s.account(),dict(results=[],error=None)
  quote=dict(kind='star',target=3,credits=0,materials=[dict(id='unitshard_REY',quantity=40)])
  with patch.object(qp,'plans',side_effect=lambda *args:self.row(s)),patch.object(qp.upgrades,'quotes',return_value=[quote]),patch.object(qp.upgrades,'run',side_effect=upgrade),patch.object(qp.objectives,'run',side_effect=claim):return qp.run(s,{},lambda _:None)
 def test_counted_promotions_repeat_to_target_then_claim_once(self):
  s=Session();_,r=self.run_fake(s)
  self.assertIsNone(r['error']);self.assertEqual(s.calls,['promote','promote','claim']);self.assertEqual(r['promoted'],2)
  self.assertEqual(r['results'][0]['rarity'],3);self.assertEqual(r['results'][0]['materialsSpent'][0]['quantity'],40);self.assertEqual(r['crystalsSpent'],0)
 def test_stalled_counter_stops_without_retry_or_claim(self):
  s=Session();_,r=self.run_fake(s,advance=False);self.assertIsNotNone(r['error']);self.assertEqual(s.calls,['promote'])
 def test_cheapest_native_whole_chain_is_selected(self):
  s=Session();seen=[];row=self.row(s)[0];row['requirements'].append(dict(base='FINN',name='Finn',kind='star',target=2))
  def quote(*args,**kwargs):return [dict(kind='star',target=3,credits=0,materials=[dict(id='shards',quantity=40 if kwargs['requirements'][0]['base']=='REY' else 25)])]
  def upgrade(*args,**kwargs):seen.append(kwargs['requirements'][0]['base']);s.current=2;s.save();return s.account(),dict(results=[],creditsSpent=0,error=None)
  with patch.object(qp,'plans',side_effect=lambda *a:[row] if s.current<2 else []),patch.object(qp.upgrades,'quotes',side_effect=quote),patch.object(qp.upgrades,'run',side_effect=upgrade),patch.object(qp.objectives,'run',side_effect=lambda *a,**k:(s.account(),dict(results=[],error=None))):qp.run(s,{},lambda _:None)
  self.assertEqual(seen,['FINN'])
 def test_unreleased_era_units_do_not_satisfy_native_rebel_requirement(self):
  era=activities.ERAS['ERA11_ROGUEONE'];now=int(era['unitRelease']['MOROFF'])//1000+1
  desc="Promote 5 Rebels to 3 Stars to use in Emperor Palpatine's Journey"
  initial={84:[field(1,'ERA11_ROGUEONE')],21:[field(1,'quest')+field(3,1)]}
  roster=[dict(definition=b,stars=3,level=1,gear=1) for b in ('LUKESKYWALKER','OLDBENKENOBI','MOROFF','EDRIOTWOTUBES','BAILORGANA')]+[dict(definition='PRINCESSLEIA',stars=2,level=1,gear=1)]
  with patch.dict(objectives.DATA,{'quest':dict(descKey=desc,task=[])}),patch.object(objectives,'localize',side_effect=lambda x:x):rows=objectives.upgrade_targets(initial,dict(serverTime=now,roster=roster),include_journeys=False)
  self.assertEqual([(r['base'],r['target']) for r in rows],[('PRINCESSLEIA',3)])
 def test_paid_gated_and_multi_task_lessons_are_excluded(self):
  s=Session();base=dict(id='lesson',description='Promote 2 Characters',current=0,target=2)
  for flag in ('claimed','ready','passGated','claimBlocked','shardRequirements'):
   with patch.object(qp.objectives,'overview',return_value=[dict(base,**{flag:True})]):self.assertEqual(qp.plans(s._initial,s.profile),[])
  with patch.object(qp.objectives,'overview',return_value=[dict(base,tasks=[base,dict(base,id='second')])]):self.assertEqual(qp.plans(s._initial,s.profile),[])
 def test_short_faction_goal_precedes_a_longer_general_achievement(self):
  s=Session();parents=[dict(id='achievement',description='Promote 25 Characters',current=10,target=25),dict(id='faction',description="Promote 5 Jedi to 3 Stars to use in Grand Master Yoda's Journey",current=1,target=5)]
  with patch.object(qp.objectives,'overview',return_value=parents),patch.object(qp.objectives,'upgrade_targets',return_value=[]):rows=qp.plans(s._initial,s.profile)
  self.assertEqual([r['id'] for r in rows],['faction','achievement'])
 def test_ready_secondary_reward_is_claimed_before_the_primary_counter_finishes(self):
  s=Session();row=self.row(s)[0];ready=[False]
  def upgrade(*a,**k):s.calls.append('promote');s.current=1;s.save();ready[0]=True;return s.account(),dict(creditsSpent=0,results=[],error=None)
  def claim(*a,**k):s.calls.append('claim-secondary');ready[0]=False;return s.account(),dict(results=[],error=None)
  with patch.object(qp,'plans',return_value=[row]),patch.object(qp.upgrades,'quotes',return_value=[dict(kind='star',target=2,credits=0,materials=[dict(id='shards',quantity=15)])]),patch.object(qp.upgrades,'run',side_effect=upgrade),patch.object(qp.objectives,'overview',side_effect=lambda *a,**k:[dict(ready=ready[0])]),patch.object(qp.objectives,'run',side_effect=claim):
   _,result=qp.run(s,dict(maxPromotions=1),lambda _:None)
  self.assertEqual(s.calls,['promote','claim-secondary']);self.assertEqual(s.current,1);self.assertIsNone(result['error'])

if __name__=='__main__':unittest.main()
