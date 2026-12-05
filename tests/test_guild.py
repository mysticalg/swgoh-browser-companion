import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import guild

def snapshot(claimed=False):
 tier=field(1,100)+field(3,b'reward')
 raid=field(1,'raid')+field(11,'instance')+field(23,field(1,'self')+field(2,150))+field(28,500)+field(31,field(2,tier))
 if claimed:raid+=field(30,100)
 return {1:[b'self'],40:[field(1,field(1,'guild')+field(2,'Test guild'))+field(4,raid)]}

class GuildTests(unittest.TestCase):
 def test_overview_uses_personal_points_and_claim_status(self):
  quote=guild.overview(snapshot());self.assertEqual(quote['claimable'],1);self.assertEqual(quote['name'],'Test guild')
  self.assertEqual(quote['raids'][0]['personalPoints'],150);self.assertTrue(quote['raids'][0]['tiers'][0]['earned'])
  self.assertEqual(guild.overview(snapshot(True))['claimable'],0)
 def test_claim_sends_threshold_and_confirms_refreshed_claimed_state(self):
  class Session:
   def __init__(self):self._initial=snapshot();self.calls=[]
   def account(self):return {}
   def rpc(self,service,method,payload):
    self.calls.append((service,method));self.request=decode(payload);self._initial=snapshot(True)
    return {1:[field(1,field(1,field(1,1)+field(2,50)))]}
  session=Session();_,result=guild.claim_rewards(session,{},lambda _:None)
  self.assertEqual(session.calls,[('GuildRpc','ClaimImmediateReward')]);self.assertEqual(first(session.request,2),100)
  self.assertEqual(result['results'][0]['status'],'claimed');self.assertEqual(result['rewards'][0]['quantity'],50)
 def test_unverified_claim_stops_without_retry(self):
  class Session:
   _initial=snapshot()
   def account(self):return {}
   def rpc(self,*args):return {}
  _,result=guild.claim_rewards(Session(),{},lambda _:None)
  self.assertEqual(len(result['results']),1);self.assertEqual(result['results'][0]['status'],'unverified');self.assertTrue(result['error'])
 def test_no_guild_and_browser_options_cannot_select_claims(self):
  self.assertFalse(guild.overview({})['inGuild'])
  with self.assertRaises(ValueError):guild.claim_rewards(None,{'rank':1},lambda _:None)

if __name__=='__main__':unittest.main()
