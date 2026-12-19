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

 def test_settings_reads_live_profile_and_leader_role(self):
  class Session:
   _initial={1:[b'self'],2:[field(7,'self')]}
   def rpc(self,service,method,payload):
    self.call=(service,method,payload)
    profile=field(1,'guild-1')+field(2,'Knights')+field(3,'Welcome')+field(7,1)+field(9,12)+field(10,50)+field(11,25)+field(13,85)
    return {1:[field(1,profile)+field(2,field(1,'self')+field(2,'self')+field(4,4))]}
  result=guild.settings(Session())
  self.assertEqual(result['name'],'Knights');self.assertEqual(result['description'],'Welcome')
  self.assertEqual(result['levelRequirement'],85);self.assertTrue(result['canEdit']);self.assertEqual(result['memberRole'],'Leader')

 def test_update_settings_sends_native_profile_with_existing_recruitment_and_confirms(self):
  class Session:
   _initial={1:[b'self'],2:[field(7,'self')]}
   def __init__(self):self.calls=[];self.updated=False
   def rpc(self,service,method,payload):
    self.calls.append((service,method,payload))
    if method=='UpdateGuild':self.updated=True;return {}
    name='New title' if self.updated else 'Knights';desc='New description' if self.updated else 'Welcome';level=75 if self.updated else 85
    profile=field(1,'guild-1')+field(2,name)+field(3,desc)+field(7,1)+field(9,12)+field(10,50)+field(11,25)+field(13,level)
    return {1:[field(1,profile)+field(2,field(1,'self')+field(2,'self')+field(4,4))]}
  session=Session();result=guild.update_settings(session,{'name':'New title','description':'New description','levelRequirement':75})
  self.assertEqual(result['name'],'New title');self.assertEqual(result['levelRequirement'],75)
  self.assertEqual([c[:2] for c in session.calls],[('GuildRpc','GetGuild'),('GuildRpc','UpdateGuild'),('GuildRpc','GetGuild')])
  sent=decode(session.calls[1][2]);profile=decode(first(sent,1));self.assertEqual(first(profile,1),b'guild-1');self.assertEqual(first(profile,2),b'New title');self.assertEqual(first(profile,3),b'New description');self.assertEqual(first(profile,13),75)
  self.assertEqual(first(profile,7),1);self.assertEqual(first(profile,9),12);self.assertEqual(first(profile,10),50);self.assertEqual(first(profile,11),25)

 def test_update_settings_rejects_non_leader_before_write(self):
  class Session:
   def __init__(self):self.calls=[]
   _initial={1:[b'self'],2:[field(7,'self')]}
   def rpc(self,service,method,payload):
    self.calls.append(method);profile=field(1,'guild-1')+field(2,'Knights');return {1:[field(1,profile)+field(2,field(1,'self')+field(2,'self')+field(4,2))]}
  session=Session()
  with self.assertRaisesRegex(RuntimeError,'not the guild leader'):guild.update_settings(session,{'name':'Nope'})
  self.assertEqual(session.calls,['GetGuild'])

 def test_duplicate_display_name_does_not_grant_leader_access(self):
  class Session:
   _initial={1:[b'member-id'],2:[field(7,'Same name')]}
   def __init__(self):self.calls=[]
   def rpc(self,service,method,payload):
    self.calls.append(method)
    members=field(2,field(1,'leader-id')+field(2,'Same name')+field(4,4))+field(2,field(1,'member-id')+field(2,'Same name')+field(4,2))
    return {1:[field(1,field(1,'guild-1')+field(2,'Knights'))+members]}
  session=Session()
  with self.assertRaisesRegex(RuntimeError,'not the guild leader'):guild.update_settings(session,{'description':'Nope'})
  self.assertEqual(session.calls,['GetGuild'])

 def test_unconfirmed_update_reports_error_without_retry(self):
  class Session:
   _initial={1:[b'self']}
   def __init__(self):self.calls=[]
   def rpc(self,service,method,payload):
    self.calls.append(method)
    if method=='UpdateGuild':return {}
    return {1:[field(1,field(1,'guild-1')+field(2,'Original'))+field(2,field(1,'self')+field(4,4))]}
  session=Session()
  with self.assertRaisesRegex(RuntimeError,'could not be confirmed'):guild.update_settings(session,{'name':'New'})
  self.assertEqual(session.calls,['GetGuild','UpdateGuild','GetGuild'])

if __name__=='__main__':unittest.main()
