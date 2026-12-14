import sys,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,field,profile_from_initial
from guild_identity import membership

CODE='123456789'
def member(identity,role=None,name='Same name'):
 return field(1,identity)+field(2,name)+(field(4,role) if role is not None else b'')
def snapshot(rows,identity='self',guild_id='guild'):
 return {1:[identity.encode()],2:[field(7,'Player')+field(19,int(CODE))],40:[field(1,field(1,guild_id)+field(2,'Test guild'))+b''.join(field(2,row) for row in rows)]}

class GuildIdentityTests(unittest.TestCase):
 def test_exact_self_id_gets_native_role_and_duplicate_names_do_not_grant_leadership(self):
  self.assertEqual(membership(snapshot([member('other',4),member('self',2)])),dict(guildId='guild',guildMemberLevel=2))
  self.assertEqual(membership(snapshot([member('self',4),member('other',2)]))['guildMemberLevel'],4)
  self.assertEqual(membership(snapshot([member('self')]))['guildMemberLevel'],2)
 def test_missing_ambiguous_invalid_and_malformed_role_data_remain_unknown(self):
  for initial in [{},snapshot([member('other',4)]),snapshot([member('self',4)],identity=''),snapshot([member('self',4)],guild_id=''),snapshot([member('self',4),member('self',4)]),snapshot([member('self',99)]),snapshot([member('self','leader')]),snapshot([member('self',4),b'\xff'])]:
   with self.subTest(initial=initial):self.assertIsNone(membership(initial)['guildMemberLevel'])
 def test_profile_builder_publishes_membership_without_an_rpc(self):
  session=SimpleNamespace(server_time=100,rpc=lambda *_:self.fail('Badge projection must not request account or guild data'))
  with patch('inbox.messages',return_value=[]),patch('free_rewards.public_plan',return_value=[]),patch('activities.daily_tasks',return_value=[]),patch('daily_reset.attach'):
   profile=profile_from_initial(session,snapshot([member('self',4)]))
  self.assertEqual(profile['guild'],'Test guild');self.assertEqual(profile['guildId'],'guild');self.assertEqual(profile['guildMemberLevel'],4)
 def test_public_balance_and_inspection_keep_membership_without_private_ids(self):
  from account_balances import summary
  import account_inspection
  initial=snapshot([member('self',4)]);profile=dict(allyCode=CODE,name='Player',guild='Test guild',guildId='guild',guildMemberLevel=4,private_record='secret')
  public=summary(profile);self.assertEqual(public['guildMemberLevel'],4);self.assertEqual(public['guildId'],'guild');self.assertNotIn('private_record',public)
  state={};account_inspection.store(state,SimpleNamespace(_initial=initial),profile)
  cached=account_inspection.read(state,threading.Lock(),CODE,enrich=lambda *_:None)
  self.assertEqual(cached['guildMemberLevel'],4);self.assertEqual(cached['guildId'],'guild');self.assertNotIn('private_record',cached)
 def test_idle_binding_hydrates_old_cached_rows_from_held_native_snapshots_without_reads(self):
  import account_updates
  initial=snapshot([member('self',4)]);profile=dict(allyCode=CODE,name='Player',guild='Test guild')
  record=dict(profile=profile.copy(),rendered=profile.copy(),initial=initial)
  state=dict(profile=profile.copy(),_accountInspection={CODE:record},accountBalances={'accounts':[profile.copy()]})
  prior_state,prior_lock=account_updates._state,account_updates._lock
  try:
   with patch('farming.refill_quote',return_value=None):account_updates.bind(state,threading.Lock())
   for candidate in [record['profile'],record['rendered'],state['profile'],state['accountBalances']['accounts'][0]]:
    self.assertEqual(candidate['guildId'],'guild');self.assertEqual(candidate['guildMemberLevel'],4)
  finally:account_updates.bind(prior_state,prior_lock)

if __name__=='__main__':unittest.main()
