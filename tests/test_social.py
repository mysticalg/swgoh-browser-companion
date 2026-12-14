import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import social

OWN='123456789';PEER='987654321'
PROFILE=dict(allyCode=OWN,level=85,serverTime=100,guild='')
def player(code,guild=''):return {1:[b'Player'],2:[85],6:[int(code)],7:[b'self' if code==OWN else b'peer'],11:[guild.encode()],12:[b'Guild' if guild else b'']}
def listing(status=None,maximum=50):return {1:[(field(1,field(1,'peer')+(field(3,status) if status else b'')) if status is not None else b'')+field(2,maximum)]}
def guild(enrollment=1,full=False,member=False):return field(1,field(1,'guild')+field(2,'Guild')+field(7,enrollment)+field(9,50 if full else 1)+field(10,50)+field(13,85))+(field(2,field(1,'self')) if member else b'')

class Session:
 def __init__(self,responses):self._initial={1:[b'self'],2:[field(19,int(OWN))]};self.responses=iter(responses);self.calls=[];self.snapshots=0
 def rpc(self,service,method,payload):self.calls.append((service,method,decode(payload)));return next(self.responses)
 def account(self):self.snapshots+=1;return dict(PROFILE,guild='Guild')

class SocialTests(unittest.TestCase):
 def setUp(self):self.patcher=patch.object(social,'profile_from_initial',return_value=PROFILE.copy());self.patcher.start();self.addCleanup(self.patcher.stop)
 def test_request_uses_ally_service_and_native_pending_receipt(self):
  s=Session([player(PEER),listing(),{},listing(1)]);_,r=social.ally(s,{'targetAllyCode':PEER},None)
  self.assertEqual(r['status'],'pending');self.assertEqual(s.calls[2],('AllyListRpc','RequestAllyByAllyCode',{1:[PEER.encode()]}));self.assertEqual(s.snapshots,0)
 def test_proto_default_zero_is_already_allied_and_pending_not_resent(self):
  for status,expected in [(0,'allied'),(1,'pending')]:
   s=Session([player(PEER),listing(status)]);_,r=social.ally(s,{'targetAllyCode':PEER},None);self.assertEqual(r['status'],expected);self.assertEqual(len(s.calls),2)
 def test_accepts_only_matching_live_ally_inbox_message(self):
  s=Session([player(PEER),listing(),{},listing(0)]);s._initial[16]=[field(1,field(1,'message')+field(8,2)+field(12,field(6,'peer')))]
  _,r=social.ally(s,{'targetAllyCode':PEER},None);self.assertEqual(r['status'],'allied');self.assertEqual(s.calls[2],('PlayerRpc','UpdateInbox',{1:[b'message'],2:[0],4:[2]}))
 def test_unknown_receipt_stops_once_without_replay(self):
  s=Session([player(PEER),listing(),{},listing()])
  with self.assertRaisesRegex(RuntimeError,'No request was retried'):social.ally(s,{'targetAllyCode':PEER},None)
  self.assertEqual(sum(m=='RequestAllyByAllyCode' for _,m,_ in s.calls),1)
 def test_self_lookup_mismatch_and_bad_code_are_rejected_before_mutation(self):
  for target,response in [(OWN,player(OWN)),(PEER,player(OWN)),('bad',{})]:
   s=Session([response])
   with self.assertRaises((ValueError,RuntimeError)):social.ally(s,{'targetAllyCode':target},None)
   self.assertTrue(all(m=='GetPlayerProfile' for _,m,_ in s.calls))
 def test_join_open_confirms_native_member_and_final_account_guild(self):
  s=Session([player(PEER,'guild'),player(OWN),{1:[guild()]},{2:[guild(member=True)]},{1:[guild(member=True)]}]);_,r=social.join_guild(s,{'targetAllyCode':PEER},None)
  self.assertEqual(r['status'],'joined');self.assertEqual(s.calls[3],('GuildRpc','JoinGuild',{1:[b'guild'],2:[2]}));self.assertEqual(s.snapshots,1)
 def test_approval_join_requires_outstanding_request(self):
  invitation=field(1,'guild')+field(3,'self')+field(4,1)
  s=Session([player(PEER,'guild'),player(OWN),{1:[guild(2)]},{1:[invitation]},{1:[invitation]}]);_,r=social.join_guild(s,{'targetAllyCode':PEER},None);self.assertEqual(r['status'],'requested');self.assertEqual(s.snapshots,0)
 def test_existing_other_membership_closed_and_full_block_join(self):
  for responses in [[player(PEER,'guild'),player(OWN,'other')],[player(PEER,'guild'),player(OWN),{1:[guild(3)]}],[player(PEER,'guild'),player(OWN),{1:[guild(full=True)]}]]:
   s=Session(responses)
   with self.assertRaises(ValueError):social.join_guild(s,{'targetAllyCode':PEER},None)
   self.assertFalse(any(m=='JoinGuild' for _,m,_ in s.calls))

if __name__=='__main__':unittest.main()
