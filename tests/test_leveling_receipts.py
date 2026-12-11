import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import campaigns
from test_player_level_quests import Session

class ReceiptSession(Session):
 def __init__(self,missing=False,mismatch=False):
  super().__init__(energy=100,level_bonus=0);self.level=20;self.xp=100;self.reads=0;self.missing=missing;self.mismatch=mismatch
 def account(self):
  self.reads+=1;return copy.deepcopy(super().account())
 def rpc(self,service,method,payload):
  count=first(decode(first(decode(payload),1)),2);self.calls.append(count)
  self.xp+=count*6;self.energy-=count*6;self.tickets-=count
  credit=field(1,field(1,1)+field(2,0))
  debit=field(1,field(1,15)+field(2,count))
  player=field(3,self.level)+field(2,self.xp+(1 if self.mismatch else 0))
  return {2:[field(1,credit)+field(2,debit)],3:[player]} if not self.missing else {}

class LevelingReceiptTests(unittest.TestCase):
 def test_same_level_sims_use_one_final_snapshot_instead_of_one_per_request(self):
  s=ReceiptSession();profile=s.account();s.reads=0
  p,r=campaigns.level_player(s,profile,dict(maxSims=3,batchSize=1,targetLevel=21),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(s.calls,[1,1,1]);self.assertEqual(s.reads,1)
  self.assertEqual(r['verificationRefreshes'],1);self.assertEqual(p['xp'],118)
 def test_missing_player_receipts_retain_fallback(self):
  s=ReceiptSession(missing=True);profile=s.account();s.reads=0
  _,r=campaigns.level_player(s,profile,dict(maxSims=3,batchSize=1,targetLevel=21),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(s.reads,3)
 def test_final_xp_mismatch_is_not_accepted(self):
  s=ReceiptSession(mismatch=True)
  _,r=campaigns.level_player(s,s.account(),dict(maxSims=3,batchSize=1,targetLevel=21),lambda _:None)
  self.assertIn('did not match',r['error']);self.assertEqual(len(s.calls),3)

if __name__=='__main__':unittest.main()
