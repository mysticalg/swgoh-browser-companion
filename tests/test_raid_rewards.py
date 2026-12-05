import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
from free_rewards import raid_actions

def snapshot(personal=150,guild=100000,claimed=b'',cache=True):
 reward=field(1,100)+field(2,199)+field(4,field(1,'reward'))
 raid=field(1,'raid')+field(11,'instance')+field(23,field(1,'self')+field(2,personal))+field(28,guild)+claimed
 if cache:raid+=field(31,field(2,reward))
 return {1:[b'self'],40:[field(4,raid)]}

class RaidRewardTest(unittest.TestCase):
 def test_claim_uses_personal_threshold_as_identifier(self):
  actions=raid_actions(snapshot());self.assertEqual(len(actions),1)
  request=decode(actions[0]['payload']);self.assertEqual(first(request,2),100)
  self.assertEqual(actions[0]['service'],'GuildRpc')
 def test_guild_score_does_not_unlock_personal_reward(self):
  self.assertEqual(raid_actions(snapshot(personal=99)),[])
 def test_claimed_threshold_is_excluded_for_both_wire_encodings(self):
  for claimed in (field(30,100),field(30,bytes([100]))):self.assertEqual(raid_actions(snapshot(claimed=claimed)),[])
 def test_missing_cache_or_member_does_not_guess_rewards(self):
  self.assertEqual(raid_actions(snapshot(cache=False)),[])
  s=snapshot();s[1]=[b'other'];self.assertEqual(raid_actions(s),[])

if __name__=='__main__':unittest.main()
