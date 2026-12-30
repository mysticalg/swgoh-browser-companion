import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import guild_management as gm

def member(identity,role=None):
 return field(1,identity)+field(2,'Same name')+field(3,85)+(field(4,role) if role is not None else b'')
def native_guild(role=4,enrollment=2,extra=b'',config=b'',name='Test guild',description='Welcome',level=80,profile_extra=b''):
 profile=field(1,'guild')+field(2,name)+field(3,description)+field(7,enrollment)+field(9,3)+field(10,50)+field(13,level)+profile_extra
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
 def test_recruitment_preserves_native_profile_instead_of_a_partial_patch(self):
  s=Session(after=native_guild(enrollment=1));self.change(s,'enrollment',enrollmentStatus=1)
  expected=decode(first(decode(s.before),1));expected[7]=[1]
  self.assertEqual(s.calls[1][1],'UpdateGuild');self.assertEqual(decode(first(s.calls[1][2],1)),expected)
 def test_settings_request_matches_native_translator_fields_and_keeps_banners(self):
  # Native GuildTranslator DO->Proto at RVA0x17A3D70 copies these ancillary
  # fields as well as the edited name/description/recruitment/entry requirement.
  forwarded=field(6,'background')+field(8,12)+field(11,25)+field(12,2)+field(14,3)+field(15,456)+field(16,'color')+field(17,'logo')+field(19,123456)+field(21,'NORMAL')+field(25,98765)
  read_only=field(4,'message-criteria')+field(20,'chat')+field(22,CONFIG)+field(24,b'event')+field(26,CONFIG)+field(27,CONFIG)+field(80,'extension')
  before=native_guild(profile_extra=forwarded+read_only);after=native_guild(name='Edited guild',description='Edited description',level=75,enrollment=3,profile_extra=forwarded+read_only)
  s=Session(before,after);_,result=self.change(s,'settings',settings={'name':' Edited guild ','description':'Edited description','levelRequirement':75,'enrollmentStatus':3})
  sent=decode(first(s.calls[1][2],1));self.assertEqual(set(sent),{1,2,3,6,7,8,9,10,11,12,13,14,15,16,17,19,21,25})
  for tag,value in {1:b'guild',2:b'Edited guild',3:b'Edited description',6:b'background',7:3,13:75,16:b'color',17:b'logo',21:b'NORMAL',25:98765}.items():self.assertEqual(first(sent,tag),value)
  before_profile=decode(first(decode(before),1))
  for tag in set(sent)-{2,3,7,13}:self.assertEqual(sent[tag],before_profile[tag])
  self.assertEqual(result['management']['levelRequirement'],75);self.assertEqual(s.snapshots,1)
 def test_invalid_settings_never_send_update_and_unconfirmed_edit_is_not_retried(self):
  for values in [{'levelRequirement':True},{'levelRequirement':0},{'levelRequirement':96},{'enrollmentStatus':4},{'bannerLogo':'browser-selected'},{}]:
   s=Session()
   with self.assertRaises(ValueError):self.change(s,'settings',settings=values)
   self.assertEqual([method for _,method,_ in s.calls],['GetGuild'])
  s=Session()
  with self.assertRaisesRegex(RuntimeError,'No retry'):self.change(s,'settings',settings={'levelRequirement':70})
  self.assertEqual([method for _,method,_ in s.calls],['GetGuild','UpdateGuild','GetGuild']);self.assertEqual(s.snapshots,0)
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
