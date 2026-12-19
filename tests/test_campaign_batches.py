import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import campaigns,battles

class Session:
 def __init__(self,count=12,missing=None):
  self.rows=[dict(id=f'node{i}',identifier=field(1,'C01L')+field(5,f'Mi{i}'),squad=b'team',energyType=1,cost=6,progress=3,reason=None) for i in range(count)]
  self.ratings={r['identifier']:3 for r in self.rows};self.reads=0;self.calls=[];self.actual_energy=600;self.missing=missing;self.refresh()
 def refresh(self):self._initial={62:[field(1,k)+field(2,v) for k,v in self.ratings.items()]}
 def account(self):
  self.reads+=1;self.refresh();return dict(allyCode='fixture',serverTime=1,energy=[dict(type=1,current=self.actual_energy)],currencies=[])
 def rpc(self,service,method,payload):
  self.calls.append(method)
  if method=='BattleStart':self.active=first(decode(payload),1);return {1:[field(1,123)+field(10,1)]}
  if method=='BattleFinish':
   self.actual_energy-=6
   if self.active!=self.missing:self.ratings[self.active]=7
   return {}
  raise AssertionError('Unexpected request')

class CampaignBatchTests(unittest.TestCase):
 def run_campaign(self,s):
  with patch.object(campaigns,'options',side_effect=lambda session,profile:[r for r in session.rows if campaigns.stored_progress(session,r['identifier'])<7]):
   return campaigns.run(s,dict(maxBattles=100),lambda _:None)
 def test_twelve_battles_use_one_final_verification_read(self):
  s=Session();p,r=self.run_campaign(s)
  self.assertIsNone(r['error']);self.assertEqual(s.reads,2)
  self.assertEqual(s.calls,['BattleStart','BattleFinish']*12)
  self.assertEqual(r['verificationRefreshes'],1);self.assertEqual(r['battlesStarted'],12)
  self.assertTrue(all(row['status']=='three stars' for row in r['results']))
  self.assertEqual(p['energy'][0]['current'],528)
 def test_twenty_is_the_batch_boundary_and_each_mission_is_attempted_once(self):
  s=Session(25);_,r=self.run_campaign(s)
  self.assertIsNone(r['error']);self.assertEqual(s.reads,3)
  self.assertEqual(r['verificationRefreshes'],2);self.assertEqual(r['battlesStarted'],25)
 def test_unconfirmed_star_at_checkpoint_stops_remaining_battles(self):
  s=Session(25);s.missing=s.rows[0]['identifier'];_,r=self.run_campaign(s)
  self.assertEqual(r['battlesStarted'],20);self.assertIn('not confirmed',r['error'])
  self.assertEqual(r['results'][0]['status'],'unverified')
 def test_default_battle_helper_still_refreshes_for_other_modes(self):
  s=Session();battles.enter_and_report_win(s,field(1,s.rows[0]['identifier']),stars=3)
  self.assertEqual(s.reads,1)

if __name__=='__main__':unittest.main()
