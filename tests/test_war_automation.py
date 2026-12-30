"""Smart Galactic War is independent of daily credit. No tests contact the game."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
from test_war import ID,NOW,snapshot
from test_smart_war_receipts import WarSession
import war,smart,actions,account_updates,free_rewards,smart_snapshot

def state(done,sim=True,used=1,claim=False):
 initial=snapshot(complete=done==12,sim=sim,cap_used=used)
 raw=decode(initial[35][0])
 for i,n in enumerate(raw[2]):
  node=decode(n)
  node[3]=[4 if claim and i==2*done-1 else 5 if i<2*done else 3 if i==2*done and not claim else 2]
  raw[2][i]=smart_snapshot.encode(node)
 initial[35]=[smart_snapshot.encode(raw)]
 return initial

class Map:
 def __init__(self,done,sim=True,used=1,*,claim=False,after_reset=True,fault=None):
  self._initial=state(done,sim,used,claim);self.calls=[]
  self.after_reset=after_reset;self.fault=fault;self.used=used;self.crystals=100
 def account(self):
  return dict(serverTime=NOW,level=64,energy=[],roster=[],currencies=[dict(type=2,quantity=self.crystals)],
              dailies=[dict(id='complete_galactic_war',target=1,current=1,claimed=True)])
 def rpc(self,service,method,payload):
  assert service=='BattleRpc'
  q=war.war_quotes(self._initial,NOW)[0]
  self.calls.append(method);request=decode(payload)
  if self.fault=='timeout':raise TimeoutError
  if self.fault=='unchanged':return {}
  if self.fault=='debit':self.crystals-=10
  if method=='RedeemGrindTicketsMulti':
   assert first(request,2)==3 and text(decode(first(request,1)),3)==ID
   assert first(decode(first(request,1)),2)==12-q['battlesCompleted']
   self._initial=state(11 if self.fault=='partial' else 12,True,self.used,claim=self.fault in ('partial','chest'))
  elif method=='ClaimWarChest':
   assert text(request,1)==ID
   self._initial=state(q['battlesCompleted'],q['simUnlocked'],self.used)
  elif method=='ResetWar':
   assert text(request,1)==ID and q['complete'] and not self.used
   self.used=1;self._initial=state(0,self.after_reset,1)
  else:raise AssertionError('Unexpected '+method)
  return {}

class WarAutomationTests(unittest.TestCase):
 def run_map(self,s):
  _,r=war.automatic(s,lambda _:None,include_daily=True)
  return r
 def test_locked_sim_leaves_real_progress_intact_after_daily_claim(self):
  for done in (0,7):
   s=Map(done,False,0);r=self.run_map(s)
   self.assertEqual(s.calls,[]);self.assertEqual(r['sims'],0)
   self.assertIn('Battle '+str(done+1),r['results'][-1]['reason'])
   self.assertEqual(war.war_quotes(s._initial,NOW)[0]['battlesCompleted'],done)
 def test_after_daily_claim_new_sim_is_used_only_for_remaining_opponents(self):
  s=Map(7);r=self.run_map(s)
  self.assertEqual(s.calls,['RedeemGrindTicketsMulti']);self.assertEqual(r['sims'],5)
  self.assertEqual(r['results'][0]['battlesCompleted'],12)
 def test_chest_before_and_after_sim(self):
  s=Map(7,claim=True,fault='chest');r=self.run_map(s)
  self.assertEqual(s.calls,['ClaimWarChest','RedeemGrindTicketsMulti','ClaimWarChest'])
  self.assertEqual((r['sims'],r['error']),(5,None))
 def test_claim_last_chest_then_automatic_free_restart_opens_sim(self):
  s=Map(12,False,0,claim=True);r=self.run_map(s)
  self.assertEqual(s.calls,['ClaimWarChest','ResetWar','RedeemGrindTicketsMulti'])
  self.assertEqual((r['sims'],r['restarts']),(12,1))
 def test_server_can_withhold_sim_after_reset(self):
  s=Map(12,True,0,after_reset=False);r=self.run_map(s)
  self.assertEqual(s.calls,['ResetWar']);self.assertEqual(r['sims'],0)
  self.assertEqual(r['results'][-1]['status'],'waiting')
 def test_finishes_carry_over_once_then_todays_map_once(self):
  s=Map(7,True,0);r=self.run_map(s)
  self.assertEqual(s.calls,['RedeemGrindTicketsMulti','ResetWar','RedeemGrindTicketsMulti'])
  self.assertEqual((r['sims'],r['restarts']),(17,1))
  self.assertEqual(self.run_map(s)['sims'],0);self.assertEqual(len(s.calls),3)
 def test_disabled_or_unverified_wars_never_retry(self):
  for fault in ('timeout','unchanged','partial','debit'):
   with self.subTest(fault=fault):
    s=Map(7,True,0,fault=fault);r=self.run_map(s)
    self.assertTrue(r['error']);self.assertEqual(r['sims'],0);self.assertEqual(len(s.calls),1)
    self.assertEqual(r['results'][0]['status'],'unverified')
 def test_unavailable_unknown_and_duplicate_wars(self):
  for reason in ('missing','duplicate','missingNode','duplicateNode','pending','invalid'):
   s=Map(7);row=decode(s._initial[35][0])
   if reason=='missingNode':row[2].pop()
   if reason=='duplicateNode':row[2][5]=row[2][3]
   if reason=='invalid':row[4]=[1]
   s._initial[35]=[smart_snapshot.encode(row)]
   if reason=='missing':s._initial[35]=[]
   if reason=='duplicate':s._initial[35]*=2
   if reason=='pending':s._galactic_war_pending=True
   self.assertEqual(self.run_map(s)['results'][0]['status'],'waiting')
   self.assertEqual(s.calls,[])
 def test_server_caps_and_paid_restarts_are_not_used(self):
  s=Map(12,True,1);self.run_map(s);self.assertFalse(s.calls)
  s=Map(12,True,0)
  with patch.dict(war.CAPS,{'WAR_DAILY_ACTION_CAP':dict(maxActions=1,purchaseCost=[dict(quantity=50)])}):self.run_map(s)
  self.assertFalse(s.calls)
 def test_button_routes_through_the_real_action_registry(self):
  s=Map(8)
  _,r=actions.execute('war.run',s,{'warId':ID},lambda _:None)
  self.assertEqual(r['sims'],4)
  with self.assertRaises(ValueError):actions.execute('war.run',s,dict(warId=ID,sim=True),lambda _:None)
 def test_smart_with_and_without_dailies_uses_existing_server_sim_once(self):
  for steps in (['galacticWar'],['galacticWar','dailies'],['dailies']):
   s=WarSession();s.daily=1;s.claimed=True
   with self.subTest(steps=steps),patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='native-war-fixture'),patch.dict(free_rewards.CATALOGUE,{'energy':[]}),patch('quest_history.record_claims',return_value=0):
    _,r=smart.run(s,dict(steps=steps,crystalLimit=0,autoEnergyRefills=False,autoResources=False),lambda _:None)
    self.assertIsNone(r['error'],r);self.assertFalse(r.get('stageFailures'),r)
    expected=['ResetWar','RedeemGrindTicketsMulti'] if 'galacticWar' in steps else []
    self.assertEqual(s.calls,['GetInitialData',*expected,'GetInitialData'])
    self.assertEqual(r['snapshotStats']['remoteSnapshots'],2)
    if expected:self.assertEqual(sum(row['quantity'] for row in r['rewards'] if row['id']=='1'),100)
 def test_final_war_reconciliation_rejects_stale_results(self):
  s=Map(8);s._smart_snapshot=type('Tracker',(),{})()
  self.run_map(s);war.reconcile(s,s.account());s._initial=state(8)
  with self.assertRaisesRegex(RuntimeError,'final account'):war.reconcile(s,s.account())
