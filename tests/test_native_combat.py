import sys,unittest,time,types
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import native_combat as nc
from protocol import field
PLAN=dict(ready=True,mission='LS1A',energyType=1,energyCost=6,targets=[dict(id='kx',current=3,target=10)],units=[dict(base='K2SO',name='K-2SO')])
class Fake:
 def __init__(self):self.current=3;self.p=dict(allyCode='123',serverTime=1,currencies=[dict(type=1,quantity=1000),dict(type=2,quantity=20)],energy=[dict(type=1,current=100)],roster=[]);self._initial={}
 def account(self):self._initial={21:[field(1,'kx')+field(2,self.current)+field(3,10)]};return self.p
class NativeTests(unittest.TestCase):
 def setUp(self):
  self.patches=[patch.object(nc,'plan',return_value=PLAN),patch.object(nc,'finish_snapshot',side_effect=lambda s,p:p),patch.object(sys.modules['__main__'],'Handler',types.SimpleNamespace(native_combat_guard=True),create=True)]
  for p in self.patches:p.start()
  self.addCleanup(lambda:[p.stop() for p in reversed(self.patches)])
 def arm(self,limit=42):
  s=Fake();_,p=nc.prepare(s,{},None);nc.heartbeat(s,dict(driver='codex-sky-v1',observedAllyCode='123'),None);nc.start(s,dict(token=p['token'],confirm='RUN REAL CLIENT BATTLES',maxBattles=7,energyLimit=limit),None);return s,s._native_job
 def before(self,s,j):return nc.before(s,dict(token=j['token'],mission='LS1A',squad=['K2SO']),None)[1]
 def test_planning_and_reservation_do_not_send_battle_rpcs(self):
  s,j=self.arm();r=self.before(s,j);self.assertTrue(r['permit']);self.assertEqual(j['reservedEnergy'],6);self.assertEqual(s.p['energy'][0]['current'],100)
  with self.assertRaises(ValueError):self.before(s,j)
 def test_confirmation_driver_and_exclusive_guard_required(self):
  s=Fake();_,p=nc.prepare(s,{},None)
  with self.assertRaises(ValueError):nc.start(s,dict(token=p['token']),None)
  nc.heartbeat(s,dict(driver='codex-sky-v1',observedAllyCode='123'),None);sys.modules['__main__'].Handler.native_combat_guard=False
  with self.assertRaisesRegex(ValueError,'Restart'):nc.start(s,dict(token=p['token'],confirm='RUN REAL CLIENT BATTLES'),None)
 def test_observed_official_account_must_match_and_mismatch_revokes_driver(self):
  s=Fake()
  with self.assertRaisesRegex(ValueError,'ally code'):nc.heartbeat(s,dict(driver='codex-sky-v1'),None)
  nc.heartbeat(s,dict(driver='codex-sky-v1',observedAllyCode='123'),None)
  with self.assertRaisesRegex(ValueError,'ally code'):nc.heartbeat(s,dict(driver='codex-sky-v1',observedAllyCode='456'),None)
  self.assertEqual(s._native_driver_seen,0)
  self.assertIsNone(s._native_driver_ally)
 def test_energy_preflight_only_buys_needed_observed_50_refill_once(self):
  s,j=self.arm();s.p['energy'][0]['current']=0
  payload=dict(token=j['token'],mission='LS1A',observedRefillPrice=50)
  def refill(*args):s.p['energy'][0]['current']=120
  with patch('refill_policy.purchase',side_effect=refill) as buy:
   _,r=nc.preflight(s,payload,None);self.assertEqual(r['crystalsSpent'],50)
   nc.preflight(s,payload,None);self.assertEqual(buy.call_count,1)
  self.assertEqual(j['battles'],0);self.assertEqual(j['reservedEnergy'],0)
  self.assertEqual(j['refillCrystalsSpent'],50)
 def test_energy_preflight_rejects_wrong_price_limits_and_ambiguous_purchase(self):
  s,j=self.arm();s.p['energy'][0]['current']=0
  payload=dict(token=j['token'],mission='LS1A',observedRefillPrice=100)
  with patch('refill_policy.purchase') as buy:
   with self.assertRaises(ValueError):nc.preflight(s,payload,None)
   j['reservedEnergy']=42;payload['observedRefillPrice']=50
   with self.assertRaises(ValueError):nc.preflight(s,payload,None)
   buy.assert_not_called()
  j['reservedEnergy']=0
  with patch('refill_policy.purchase',side_effect=RuntimeError('uncertain')):
   with self.assertRaises(RuntimeError):nc.preflight(s,payload,None)
  self.assertEqual(j['status'],'stopped')
 def test_bounded_real_results_require_fresh_server_advancement(self):
  s,j=self.arm(limit=6);r=self.before(s,j);s.current=4;s.p['energy'][0]['current']=94
  _,v=nc.verify(s,dict(token=j['token'],ticket=r['ticket'],observedOutcome='victory'),None)
  self.assertEqual(v['job']['status'],'stopped');self.assertEqual(v['job']['results'][0]['status'],'server-progress-verified')
  with self.assertRaises(ValueError):self.before(s,j)
 def test_unchanged_counter_never_counts_a_claimed_victory(self):
  s,j=self.arm();r=self.before(s,j);_,v=nc.verify(s,dict(token=j['token'],ticket=r['ticket'],observedOutcome='victory'),None)
  self.assertEqual(v['job']['status'],'stopped');self.assertEqual(v['job']['results'][0]['status'],'unverified')
 def test_actual_completed_counter_remains_visible_and_completes_job(self):
  s,j=self.arm();r=self.before(s,j);s.current=10;_,v=nc.verify(s,dict(token=j['token'],ticket=r['ticket'],observedOutcome='victory'),None)
  self.assertEqual(v['job']['status'],'completed')
 def test_cancellation_prevents_next_battle_after_verifying_current(self):
  s,j=self.arm();r=self.before(s,j);nc.cancel(s,dict(token=j['token']),None);s.current=4
  _,v=nc.verify(s,dict(token=j['token'],ticket=r['ticket'],observedOutcome='victory'),None);self.assertEqual(v['job']['status'],'stopped')
 def test_cancel_still_stops_when_official_session_expired(self):
  s,j=self.arm()
  with patch.object(s,'account',side_effect=RuntimeError('expired')):
   _,r=nc.cancel(s,dict(token=j['token']),None)
  self.assertEqual(r['job']['status'],'stopped')
 def test_wrong_squad_premium_change_and_synthetic_stats_are_rejected(self):
  s,j=self.arm()
  with self.assertRaises(ValueError):nc.before(s,dict(token=j['token'],mission='LS1A',squad=['OTHER']),None)
  r=self.before(s,j);s.current=4;s.p['currencies'][1]['quantity']=19
  _,v=nc.verify(s,dict(token=j['token'],ticket=r['ticket'],observedOutcome='victory'),None);self.assertEqual(v['job']['results'][0]['status'],'unverified')
  with self.assertRaises(ValueError):nc.verify(s,dict(token=j['token'],ticket=r['ticket'],observedOutcome='victory',effectCount=100),None)
if __name__=='__main__':unittest.main()

