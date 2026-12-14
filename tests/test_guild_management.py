import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import guild_management as gm

def member(identity,role=None):
 return field(1,identity)+field(2,'Same name')+(field(4,role) if role is not None else b'')
def native_guild(role=4,enrollment=2,extra=b'',config=b''):
 profile=field(1,'guild')+field(2,'Test guild')+field(7,enrollment)+field(9,3)+field(10,50)
 if config:profile+=field(27,config)
 return field(1,profile)+field(2,member('self',role))+field(2,member('officer',3))+field(2,member('member'))+extra
CONFIG=field(1,'native-raid')+field(2,field(1,'campaign')+field(5,'heroic'))+field(6,86400)+field(7,1)

class Session:
 def __init__(self,before=None,after=None):
  self.before=before or native_guild();self.after=after if after is not None else self.before;self.calls=[];self.changed=False;self.snapshots=0;self.server_time=100
  self._initial={1:[b'self'],2:[field(19,123456789)],40:[self.before]}
 def rpc(self,service,method,payload):
  self.calls.append((service,method,decode(payload)))
  if method=='GetGuild':return {1:[self.after if self.changed else self.before]}
  self.changed=True;return {}
 def account(self):self.snapshots+=1;return {'allyCode':'123456789','guild':'Test guild'}

class ManagementTests(unittest.TestCase):
 def change(self,session,action,**kwargs):return gm.change(session,dict(action=action,guildId='guild',actorCode='123456789',**kwargs),lambda _:None)
 def test_native_omitted_member_role_is_member_and_names_do_not_grant_authority(self):
  s=Session(native_guild(role=2));value=gm.management(s,decode(s.before))
  self.assertFalse(value['canEdit']);self.assertEqual(next(m for m in value['members'] if m['playerId']=='member')['memberLevel'],2)
  with self.assertRaisesRegex(RuntimeError,'not the guild leader'):self.change(s,'promote',playerId='member')
  self.assertEqual([m for _,m,_ in s.calls],['GetGuild'])
 def test_promote_sends_exact_native_identity_and_officer_role(self):
  after=native_guild().replace(field(2,member('member')),field(2,member('member',3)))
  s=Session(after=after);_,result=self.change(s,'promote',playerId='member')
  self.assertEqual([m for _,m,_ in s.calls],['GetGuild','PromoteMember','GetGuild']);self.assertEqual(s.calls[1][2],{1:[b'member'],2:[3]})
  self.assertEqual(result['results'][0]['status'],'confirmed');self.assertEqual(s.snapshots,1)
 def test_demotion_removal_and_transfer_have_distinct_native_shapes(self):
  for action,method,after in [('demote','DemoteMember',native_guild().replace(field(2,member('officer',3)),field(2,member('officer',2)))),('remove','RemoveMember',native_guild().replace(field(2,member('officer',3)),b'')),('transfer','PromoteMember',native_guild(role=3).replace(field(2,member('officer',3)),field(2,member('officer',4))))]:
   with self.subTest(action=action):
    s=Session(after=after);self.change(s,action,playerId='officer');request=s.calls[1][2];self.assertEqual(s.calls[1][1],method);self.assertEqual(first(request,1),b'officer');self.assertEqual(set(request),{1,2} if action=='transfer' else {1})
 def test_stale_actor_guild_invalid_targets_and_bad_payloads_never_mutate(self):
  for payload in [dict(action='promote',guildId='other',actorCode='123456789',playerId='member'),dict(action='promote',guildId='guild',actorCode='987654321',playerId='member'),dict(action='remove',guildId='guild',actorCode='123456789',playerId='self'),dict(action='promote',guildId='guild',actorCode='123456789',playerId=[]),dict(action='raid.launch',guildId='guild',actorCode='123456789',configKey='invented')]:
   s=Session()
   with self.assertRaises((ValueError,RuntimeError)):gm.change(s,payload,lambda _:None)
   self.assertTrue(all(method=='GetGuild' for _,method,_ in s.calls))
 def test_success_envelope_without_confirmed_effect_is_not_retried(self):
  s=Session()
  with self.assertRaisesRegex(RuntimeError,'No retry'):self.change(s,'promote',playerId='member')
  self.assertEqual([m for _,m,_ in s.calls],['GetGuild','PromoteMember','GetGuild']);self.assertEqual(s.snapshots,0)
 def test_applications_are_exact_player_ids_and_expired_requests_cannot_be_accepted(self):
  invite=field(3,field(1,'guild')+field(3,'applicant')+field(4,1)+field(8,'Same name'))
  s=Session(native_guild(extra=invite),native_guild(extra=field(2,member('applicant'))));self.change(s,'accept',playerId='applicant')
  self.assertEqual(s.calls[1][1:],('AcceptJoinRequest',{1:[b'applicant']}))
  s=Session(native_guild(extra=field(3,field(1,'guild')+field(3,'expired')+field(2,50))))
  with self.assertRaisesRegex(ValueError,'no longer available'):self.change(s,'accept',playerId='expired')
  self.assertEqual(len(s.calls),1)
 def test_recruitment_profile_patch(self):
  s=Session(after=native_guild(enrollment=1));self.change(s,'enrollment',enrollmentStatus=1)
  self.assertEqual(s.calls[1][1],'UpdateGuild');self.assertEqual(decode(first(s.calls[1][2],1)),{1:[b'guild'],7:[1]})
 def test_raid_schedule_preserves_native_tier_join_period_and_simulation(self):
  s=Session(native_guild(config=CONFIG));key=next(iter(gm._raid_configs(decode(s.before))));updated=CONFIG+field(3,1)+field(8,0)+field(9,43200);s.after=native_guild(config=updated)
  self.change(s,'raid.schedule',configKey=key,enabled=True,immediate=False,scheduledUtcOffsetSeconds=43200)
  sent=decode(first(s.calls[1][2],1));self.assertEqual(s.calls[1][1],'UpdateGuildRaidLaunchConfig');self.assertEqual(first(sent,2),first(decode(CONFIG),2));self.assertEqual(first(sent,6),86400);self.assertEqual(first(sent,7),1);self.assertEqual(first(sent,9),43200)
 def test_raid_launch_requires_new_instance_and_cancel_binds_current_instance(self):
  raid=field(4,field(1,'native-raid')+field(11,'instance')+field(17,1));s=Session(native_guild(config=CONFIG),native_guild(extra=raid,config=CONFIG));key=next(iter(gm._raid_configs(decode(s.before))))
  self.change(s,'raid.launch',configKey=key);self.assertEqual(s.calls[1][1],'ActivateRaid');self.assertEqual(set(s.calls[1][2]),{3})
  s=Session(native_guild(extra=raid,config=CONFIG),native_guild(config=CONFIG));self.change(s,'raid.cancel',raidId='native-raid',instanceId='instance');self.assertEqual(s.calls[1][2],{1:[b'native-raid']})
  s=Session(native_guild(extra=raid,config=CONFIG))
  with self.assertRaisesRegex(ValueError,'no longer available'):self.change(s,'raid.cancel',raidId='native-raid',instanceId='stale')
 def test_manual_actions_cannot_be_batched(self):
  import multi_account
  with self.assertRaisesRegex(ValueError,'Select one account'):multi_account.run('/api/action/guild.manage',{},[{},{}],lambda *_:None)

if __name__=='__main__':unittest.main()
