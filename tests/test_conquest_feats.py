"""Feat squad planning, earned claims, observed counters and shared refill cap."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import conquest,conquest_feats,events
from protocol import field,decode,first,text

ROOT='CONQUEST:CONQUEST_VOL25:I_DIFF';EVENT='CONQUEST_VOL25:instance';NODE=ROOT+':S0:N29A'
def challenge(id,current=0,target=1,claimed=False,scope=NODE):
 return field(1,id)+field(2,current)+field(3,target)+field(4,int(claimed))+field(6,EVENT)+field(7,scope)
def meta(description,points=3):return dict(nameKey=description,descKey=description,claimType=1,reward=[dict(type=22,minQuantity=points,maxQuantity=points)])
def roster(bases):return b''.join(field(1,field(1,b+'-owned')+field(2,b+':SEVEN_STAR')+field(8,7)+field(9,85)+field(19,10)) for b in bases)

class Session:
 def __init__(self,energy=30):
  bases=[b for b,m in events.UNITS.items() if m.get('type')==1 and 'alignment_light' in m.get('categories',[]) and 'role_tank' not in m.get('categories',[])][:5]
  self._initial={5:[roster(bases)],71:[field(6,EVENT)+field(7,8)+field(8,'CONQUEST_VOL25')+field(11,field(1,7)+field(2,'N29A')+field(3,'S0'))+field(11,field(1,4)+field(2,'N30A')+field(3,'S0'))],21:[challenge('light')]}
  # These fixtures isolate feat replays after the forward route is finished.
  self._initial[71][0]+=b''.join(field(11,field(1,4)+field(2,'N30A')+field(3,'S'+str(i))) for i in range(1,5))
  self.profile=dict(serverTime=1700000000,energy=[dict(type=7,current=energy)],currencies=[dict(type=2,quantity=1000)]);self.calls=[];self.battles=[]
 def account(self):return self.profile
 def rpc(self,service,method,payload=b''):
  d=decode(payload);self.calls.append((method,d))
  if method=='ClaimChallenge':
   id=text(d,1);self._initial[21]=[challenge(id,first(decode(r),2),first(decode(r),3),True,text(decode(r),7)) if text(decode(r),1)==id else r for r in self._initial[21]]
  elif method=='ClaimImmediateReward':self._initial[71][0]+=field(18,first(d,2))
  elif method=='RefreshEnergy':self.profile['currencies'][0]['quantity']-=50;self.profile['energy'][0]['current']+=120
  return {}
 def win(self,session,start,battle_type,stars):
  self.battles.append(decode(start));self.profile['energy'][0]['current']-=15
  self._initial[21]=[challenge(text(decode(r),1),first(decode(r),2)+1,first(decode(r),3),False,text(decode(r),7)) for r in self._initial[21]]
  return self.profile,{}

class ConquestFeatTests(unittest.TestCase):
 def test_live_style_claimed_flag_with_reset_counter_still_confirms_feat_progress(self):
  before=[dict(id='light',description='Light Side boss',current=0,target=1,claimed=False)]
  after=[dict(id='light',description='Light Side boss',current=0,target=1,claimed=True)]
  self.assertEqual(conquest_feats.advances(before,after),[dict(id='light',description='Light Side boss',before=0,current=0,claimed=True)])

 def test_full_squad_and_no_tanks_can_share_one_actual_native_formation(self):
  s=Session();s._initial[21].append(challenge('no-tanks'));defs={'light':meta('Win with a full squad of Light Side units'),'no-tanks':meta('Win the battle with no Tanks in your squad')}
  with patch.object(conquest,'FEATS',defs):
   q=conquest.overview(s._initial);plans=conquest.feat_plan(s,s.profile,q);team,feats=conquest.feat_team(s,s.profile,q,plans[0]['node'])
  cells=[decode(r) for r in decode(team).get(1,[])];bases=[text(c,2).split(':')[0] for c in cells]
  self.assertEqual(len(set(bases)),5);self.assertEqual(len(feats),2)
  self.assertTrue(all('alignment_light' in events.UNITS[b]['categories'] and 'role_tank' not in events.UNITS[b]['categories'] for b in bases))
 def test_same_required_unit_in_multiple_feats_is_only_submitted_once(self):
  rules=conquest_feats.merge_rules([dict(mandatoryRosterUnit=[dict(id='R5D4',slot=-1)]),dict(mandatoryRosterUnit=[dict(id='R5D4',slot=0)])])
  s=Session();s._initial[5]=[roster(['R5D4']+[text(decode(r),2).split(':')[0] for r in decode(s._initial[5][0]).get(1,[])])]
  q=conquest.overview(s._initial);row=conquest.node_row(q['definition'],8,'S0',next(n for sec in conquest.DATA['definitions'][q['definition']]['difficulties']['8']['sectors'] if sec['id']=='S0' for n in sec['nodes'] if n['id']=='N29A'),7)
  team=conquest.squad(s,q,row,extra_rules=rules);bases=[text(decode(r),2).split(':')[0] for r in decode(team).get(1,[])]
  self.assertEqual(bases.count('R5D4'),1);self.assertEqual(bases[0],'R5D4')
 def test_already_three_star_boss_replays_for_verified_feat_then_claims_its_keys(self):
  s=Session()
  with patch.object(conquest,'FEATS',{'light':meta('Win with a full squad of Light Side units')}),patch('battles.enter_and_report_win',side_effect=s.win):_,r=conquest.execute(s,dict(maxBattles=1,crystalLimit=0),lambda _:None,'run')
  self.assertEqual(len(s.battles),1);self.assertIsNone(r['error']);self.assertEqual(r['quote']['totalKeycards'],6)
  self.assertEqual(r['results'][0]['featProgress'][0]['current'],1);self.assertTrue(any(x.get('bonusKeycardsGained')==3 for x in r['results']))
  self.assertEqual(r['crystalsSpent'],0);self.assertFalse(any(m=='RefreshEnergy' for m,_ in s.calls))
 def test_multibattle_sector_feat_repeats_only_with_real_saved_counter_progress(self):
  s=Session(30);s._initial[5]=[roster(['R5D4'])];s._initial[21]=[challenge('light',target=2,scope=ROOT+':S0')]
  with patch.object(conquest,'FEATS',{'light':meta('Win 2 battles with R5-D4 in your squad')}),patch('battles.enter_and_report_win',side_effect=s.win):_,r=conquest.execute(s,dict(maxBattles=10,crystalLimit=0),lambda _:None,'run')
  self.assertEqual(len(s.battles),2);self.assertIsNone(r['error']);self.assertEqual(r['quote']['bonusKeycards'],3)
 def test_no_saved_feat_progress_pauses_replay_without_spending_on_more_attempts(self):
  s=Session(30)
  def no_progress(session,start,*a,**kw):s.battles.append(decode(start));s.profile['energy'][0]['current']-=15;return s.profile,{}
  with patch.object(conquest,'FEATS',{'light':meta('Win with a full squad of Light Side units')}),patch('battles.enter_and_report_win',side_effect=no_progress):_,r=conquest.execute(s,dict(maxBattles=100,crystalLimit=300),lambda _:None,'run')
  self.assertEqual(len(s.battles),1);self.assertEqual(r['results'][0]['status'],'no feat progress');self.assertEqual(r['quote']['bonusKeycards'],0)
  self.assertIn('paused',r['quote']['featPlan'][0]['reason']);self.assertFalse(any(m=='RefreshEnergy' for m,_ in s.calls))
 def test_required_unowned_character_or_unsupported_effect_never_enters_a_feat_replay(self):
  for description in ('Win with Snowtrooper Commander in your squad','Gain Heal Over Time 100 times'):
   s=Session();s._initial[5]=[roster(['R5D4'])]
   with patch.object(conquest,'FEATS',{'light':meta(description)}),patch('battles.enter_and_report_win') as battle:_,r=conquest.execute(s,dict(maxBattles=1,crystalLimit=0),lambda _:None,'run')
   battle.assert_not_called();self.assertFalse(r['quote']['featPlan'][0]['available']);self.assertTrue(r['quote']['featPlan'][0]['reason'])
 def test_feat_replay_refill_uses_the_same_exact_run_limit(self):
  for budget,cost,battles in ((0,0,0),(49,0,0),(50,50,1)):
   s=Session(0)
   with patch.object(conquest,'FEATS',{'light':meta('Win with a full squad of Light Side units')}),patch('battles.enter_and_report_win',side_effect=s.win),patch.object(conquest,'refill_quote',return_value=dict(price=50)):_,r=conquest.execute(s,dict(maxBattles=1,crystalLimit=budget),lambda _:None,'run')
   self.assertEqual(r['crystalsSpent'],cost);self.assertLessEqual(cost,budget);self.assertEqual(len(s.battles),battles)
 def test_large_earned_batch_claims_every_feat_and_newly_unlocked_milestones(self):
  s=Session();s._initial[21]=[challenge(str(n),current=1,scope=ROOT) for n in range(41)];defs={str(n):meta('Earned feat',1) for n in range(41)}
  with patch.object(conquest,'FEATS',defs):_,r=conquest.execute(s,{},lambda _:None,'claim')
  self.assertIsNone(r['error']);self.assertEqual(sum(m=='ClaimChallenge' for m,_ in s.calls),41);self.assertEqual(r['quote']['bonusKeycards'],41)
  self.assertTrue(any(m=='ClaimImmediateReward' for m,_ in s.calls))
 def test_duplicate_node_records_do_not_inflate_keycards_or_milestones(self):
  s=Session();s._initial[21]=[];s._initial[71][0]+=field(11,field(1,7)+field(2,'N29A')+field(3,'S0'))+field(11,field(1,5)+field(2,'N29A')+field(3,'S0'))
  q=conquest.overview(s._initial);self.assertEqual(q['battleKeycards'],3);self.assertEqual(q['threeStarBattles'],1);self.assertEqual(conquest.free_actions(s._initial),[])
 def test_scope_and_pause_are_event_bound_and_expire_without_new_budget(self):
  s=Session();f=dict(id='f',current=0,target=1,scope=NODE);q=conquest.overview(s._initial)
  self.assertTrue(conquest_feats.applies(f,dict(id=NODE,sector='S0')));self.assertFalse(conquest_feats.applies(f,dict(id=ROOT+':S1:N29A',sector='S1')))
  conquest_feats.pause(s,q,f,1700000000);self.assertTrue(conquest_feats.paused(s,q,f,1700000000));self.assertFalse(conquest_feats.paused(s,q,f,1700001000));self.assertFalse(conquest_feats.paused(s,dict(q,event='new'),f,1700000000))

if __name__=='__main__':unittest.main()
