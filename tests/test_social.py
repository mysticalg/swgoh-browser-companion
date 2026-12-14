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
def guild(enrollment=1,full=False,member=False,identity='guild',role=2):return field(1,field(1,identity)+field(2,'Guild')+field(7,enrollment)+field(9,50 if full else 1)+field(10,50)+field(13,85))+(field(2,field(1,'self')+field(4,role)) if member else b'')

class Session:
 def __init__(self,responses):self._initial={1:[b'self'],2:[field(19,int(OWN))]};self.responses=iter(responses);self.calls=[];self.snapshots=0
 def rpc(self,service,method,payload):
  self.calls.append((service,method,decode(payload)));response=next(self.responses)
  if isinstance(response,Exception):raise response
  return response
 def account(self):self.snapshots+=1;return dict(PROFILE,guild='Guild',guildId='guild',guildMemberLevel=2)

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
 def test_closed_and_full_destination_block_leave_and_join(self):
  for responses in [[player(PEER,'guild'),player(OWN,'other'),{1:[guild(3)]}],[player(PEER,'guild'),player(OWN,'other'),{1:[guild(full=True)]}]]:
   s=Session(responses)
   with self.assertRaises(ValueError):social.join_guild(s,{'targetAllyCode':PEER},None)
   self.assertFalse(any(m in ('LeaveGuild','JoinGuild') for _,m,_ in s.calls))
 def test_member_and_officer_leave_once_before_joining(self):
  for role in (2,3):
   updates=[];s=Session([player(PEER,'guild'),player(OWN,'old'),{1:[guild()]},{1:[guild(identity='old',member=True,role=role)]},{},player(OWN),{2:[guild(member=True)]},{1:[guild(member=True)]}])
   _,r=social.join_guild(s,{'targetAllyCode':PEER},updates.append)
   self.assertEqual(r['status'],'joined');self.assertEqual([row['activity'] for row in r['results']],['Leave previous guild','Join guild'])
   self.assertEqual([m for _,m,_ in s.calls],['GetPlayerProfile','GetPlayerProfile','GetGuild','GetGuild','LeaveGuild','GetPlayerProfile','JoinGuild','GetGuild'])
   self.assertEqual(s.calls[4],('GuildRpc','LeaveGuild',{}));self.assertEqual(len(updates),1);self.assertEqual(s.snapshots,1)
 def test_leader_requires_explicit_transfer_and_never_leaves(self):
  s=Session([player(PEER,'guild'),player(OWN,'old'),{1:[guild()]},{1:[guild(identity='old',member=True,role=4)]}])
  with self.assertRaisesRegex(ValueError,'Transfer leadership'):social.join_guild(s,{'targetAllyCode':PEER},None)
  self.assertFalse(any(m in ('LeaveGuild','JoinGuild') for _,m,_ in s.calls))
 def test_unconfirmed_leave_blocks_join_without_retry(self):
  s=Session([player(PEER,'guild'),player(OWN,'old'),{1:[guild()]},{1:[guild(identity='old',member=True)]},{},player(OWN,'old')])
  with self.assertRaisesRegex(RuntimeError,'Leaving the old guild could not be confirmed'):social.join_guild(s,{'targetAllyCode':PEER},None)
  self.assertEqual(sum(m=='LeaveGuild' for _,m,_ in s.calls),1);self.assertFalse(any(m=='JoinGuild' for _,m,_ in s.calls))
 def test_ambiguous_leave_never_replays_or_joins(self):
  s=Session([player(PEER,'guild'),player(OWN,'old'),{1:[guild()]},{1:[guild(identity='old',member=True)]},RuntimeError('Connection closed')])
  with self.assertRaisesRegex(RuntimeError,'Leaving the old guild could not be confirmed.*Connection closed'):social.join_guild(s,{'targetAllyCode':PEER},None)
  self.assertEqual(sum(m=='LeaveGuild' for _,m,_ in s.calls),1);self.assertFalse(any(m=='JoinGuild' for _,m,_ in s.calls))
 def test_departure_confirmation_read_failure_reports_uncertainty_without_join(self):
  s=Session([player(PEER,'guild'),player(OWN,'old'),{1:[guild()]},{1:[guild(identity='old',member=True)]},{},RuntimeError('Profile unavailable')])
  with self.assertRaisesRegex(RuntimeError,'Leaving the old guild could not be confirmed.*Profile unavailable'):social.join_guild(s,{'targetAllyCode':PEER},None)
  self.assertFalse(any(m=='JoinGuild' for _,m,_ in s.calls))
 def test_membership_confirmation_failure_retains_departure_context(self):
  s=Session([player(PEER,'guild'),player(OWN,'old'),{1:[guild()]},{1:[guild(identity='old',member=True)]},{},player(OWN),{2:[guild(member=True)]},RuntimeError('Guild unavailable')])
  with self.assertRaisesRegex(RuntimeError,'Left the previous guild.*Guild unavailable'):social.join_guild(s,{'targetAllyCode':PEER},None)
  self.assertEqual(sum(m=='JoinGuild' for _,m,_ in s.calls),1)
 def test_same_name_wrong_guild_snapshot_cannot_confirm_join(self):
  s=Session([player(PEER,'guild'),player(OWN),{1:[guild()]},{2:[guild(member=True)]},{1:[guild(member=True)]}]);s.account=lambda:dict(PROFILE,guild='Guild',guildId='different',guildMemberLevel=2)
  with self.assertRaisesRegex(RuntimeError,'joined guild identity'):social.join_guild(s,{'targetAllyCode':PEER},None)
  self.assertEqual(sum(m=='JoinGuild' for _,m,_ in s.calls),1)
 def test_entry_level_block_preserves_previous_membership(self):
  with patch.object(social,'profile_from_initial',return_value=dict(PROFILE,level=79)):
   s=Session([player(PEER,'guild'),player(OWN,'old'),{1:[guild()]}])
   with self.assertRaisesRegex(ValueError,'entry level'):social.join_guild(s,{'targetAllyCode':PEER},None)
   self.assertFalse(any(m in ('LeaveGuild','JoinGuild') for _,m,_ in s.calls))
 def test_join_rejection_after_leaving_explains_departure_without_retry(self):
  s=Session([player(PEER,'guild'),player(OWN,'old'),{1:[guild()]},{1:[guild(identity='old',member=True)]},{},player(OWN),RuntimeError('Server cooldown')])
  with self.assertRaisesRegex(RuntimeError,'Left the previous guild.*Server cooldown'):social.join_guild(s,{'targetAllyCode':PEER},None)
  self.assertEqual(sum(m=='LeaveGuild' for _,m,_ in s.calls),1);self.assertEqual(sum(m=='JoinGuild' for _,m,_ in s.calls),1)
 def test_request_after_leave_refreshes_empty_membership(self):
  invitation=field(1,'guild')+field(3,'self')+field(4,1)
  s=Session([player(PEER,'guild'),player(OWN,'old'),{1:[guild(2)]},{1:[guild(identity='old',member=True)]},{},player(OWN),{1:[invitation]},{1:[invitation]}])
  s.account=lambda:dict(PROFILE,guild='')
  p,r=social.join_guild(s,{'targetAllyCode':PEER},None)
  self.assertEqual(r['status'],'requested');self.assertEqual(p['guild'],'');self.assertEqual(len(r['results']),2)
 def test_same_guild_does_not_leave_or_join(self):
  s=Session([player(PEER,'guild'),player(OWN,'guild')]);_,r=social.join_guild(s,{'targetAllyCode':PEER},None)
  self.assertEqual(r['status'],'already-member');self.assertEqual(len(s.calls),2)

if __name__=='__main__':unittest.main()
