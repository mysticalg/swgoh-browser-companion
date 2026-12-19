"""Project native Smart receipts without a confirming account download."""
import copy
import unittest

from snapshot_native_fixture import NativeFixture
import smart_snapshot as local
from protocol import decode, field, first, profile_from_initial, text


class NativeUpdateTests(unittest.TestCase):
 def snapshot(self,initial=None):
  session=NativeFixture();session._initial=copy.deepcopy(initial or session.initial());session._last_rpc_updates=[]
  snapshot=local.LocalSnapshot(session,end_only=True)
  snapshot.observe(profile_from_initial(session,session._initial))
  return session,snapshot

 def apply(self,snapshot,service,method,payload,response):
  snapshot.apply(service,method,payload,response)
  self.assertTrue(snapshot.valid,snapshot.stop_reason)
  self.assertEqual(snapshot.stats['fallbacks'],0)
  self.assertEqual(snapshot.session.calls,[], 'Receipt projection must not fetch the account')

 def test_raid_claim_applies_reward_and_marks_only_the_claimed_raid_rank(self):
  session=NativeFixture();initial=session.initial()
  raid=field(1,'raid-a')+field(11,'instance-a')+field(30,100)
  other=field(1,'raid-b')+field(11,'instance-b')+field(30,400)
  initial[40]=[field(4,raid)+field(4,other)]
  session,snapshot=self.snapshot(initial)
  delta=field(1,field(1,field(1,1)+field(2,25)))
  self.apply(snapshot,'GuildRpc','ClaimImmediateReward',field(1,'raid-a')+field(2,200),{1:[delta]})
  raids={text(decode(raw),1):decode(raw) for raw in decode(first(session._initial,40,b'')).get(4,[])}
  self.assertEqual(local.repeated_int32(raids['raid-a'][30]),[100,200])
  self.assertEqual(local.repeated_int32(raids['raid-b'][30]),[400])
  self.assertEqual(next(c['quantity'] for c in snapshot.profile['currencies'] if c['type']==1),25)

 def test_datacron_receipt_replaces_only_matching_global_datacron(self):
  initial=NativeFixture().initial()
  old=field(1,'datacron-a')+field(2,1)+field(3,'template')+field(5,field(1,'old-affix'))
  other=field(1,'datacron-b')+field(2,2)+field(3,'other-template')
  updated=old+field(5,field(1,'new-affix'))
  initial[77]=[old,other]
  session,snapshot=self.snapshot(initial)
  self.apply(snapshot,'DatacronRpc','UpgradeDatacron',field(1,'datacron-a')+field(2,2),{1:[field(1,field(30,updated))]})
  self.assertEqual(session._initial[77],[updated,other])

 def test_lightspeed_receipt_consumes_one_token_replaces_unit_and_debits_shards(self):
  initial=NativeFixture().initial();inventory=decode(initial[5][0])
  token=field(1,'token-a')+field(3,'named-token');other=field(1,'token-b')+field(3,'other-token')
  old_unit=field(1,'unit-a')+field(2,'VADER:ONE_STAR')+field(8,1)+field(9,1)+field(19,1)
  new_unit=field(1,'unit-a')+field(2,'VADER:SEVEN_STAR')+field(8,7)+field(9,85)+field(19,13)
  inventory[14]=[token,other];inventory[1]=[old_unit];inventory[5]=[field(1,'shards')+field(2,50)]
  initial[5]=[local.encode(inventory)];session,snapshot=self.snapshot(initial)
  delta=field(2,field(36,token)+field(4,field(1,'shards')+field(2,20)))+field(1,field(2,new_unit))
  self.apply(snapshot,'LightspeedTokenRpc','ApplyLightspeedToken',field(1,'token-a')+field(2,'VADER'),{1:[delta]})
  current=decode(session._initial[5][0])
  self.assertEqual(current[14],[other]);self.assertEqual(current[1],[new_unit])
  self.assertEqual(first(decode(current[5][0]),2),30)
  self.assertEqual(snapshot.profile['roster'][0]['level'],85)

 def test_era_level_partial_status_preserves_unrelated_units_and_era_fields(self):
  initial=NativeFixture().initial()
  initial[84]=[field(1,'era')+field(3,field(1,'UNIT_A')+field(2,1))+field(3,field(1,'UNIT_B')+field(2,7))+field(4,9)]
  session,snapshot=self.snapshot(initial)
  partial=field(1,'era')+field(3,field(1,'UNIT_A')+field(2,2))
  self.apply(snapshot,'SagaRpc','LevelUpEraUnit',field(1,'UNIT_A')+field(2,2),{1:[field(1,b'')],2:[partial]})
  status=decode(session._initial[84][0]);levels={text(decode(raw),1):first(decode(raw),2) for raw in status[3]}
  self.assertEqual(levels,{'UNIT_A':2,'UNIT_B':7});self.assertEqual(first(status,4),9)

 def test_era_daily_reward_clears_ready_flag_and_updates_rank_preserving_other_overview(self):
  initial=NativeFixture().initial();initial[84]=[field(1,'era')+field(7,10)]
  initial[87]=[field(1,b'coliseum')+field(4,field(1,100)+field(2,200)+field(7,300)+field(8,250)+field(12,1))]
  session,snapshot=self.snapshot(initial)
  self.apply(snapshot,'SagaRpc','EraArenaDailyReward',b'',{1:[field(1,b'')],2:[field(1,'era')+field(7,20)],3:[150]})
  overview=decode(session._initial[87][0]);arena=decode(overview[4][0])
  self.assertEqual(first(arena,12),0);self.assertEqual(first(arena,7),150)
  self.assertEqual(first(arena,1),100);self.assertEqual(first(arena,2),200);self.assertEqual(first(arena,8),250)
  self.assertEqual(overview[1],[b'coliseum']);self.assertEqual(first(decode(session._initial[84][0]),7),20)

 def test_donation_listing_applies_optional_nested_delivery_delta_once(self):
  session,snapshot=self.snapshot()
  delivery=field(1,field(13,field(1,'gear-a')+field(2,3)))
  status=field(2,123)+field(3,0)+field(4,1)+field(5,delivery)
  self.apply(snapshot,'GuildRpc','GetExchangeDonationRequests',b'',{1:[status]})
  gear=decode(decode(session._initial[5][0])[10][0])
  self.assertEqual(text(gear,1),'gear-a');self.assertEqual(first(gear,2),3)
  self.assertEqual(snapshot.stats['localUpdates'],1)

 def test_donation_listing_without_delivery_delta_keeps_resources_unchanged(self):
  session,snapshot=self.snapshot();inventory=session._initial[5][0]
  status=field(1,field(1,'request-a')+field(2,'other-player'))+field(2,123)+field(3,1)+field(4,1)
  self.apply(snapshot,'GuildRpc','GetExchangeDonationRequests',b'',{1:[status]})
  self.assertEqual(session._initial[5][0],inventory)

 def test_donation_submission_uses_nested_delta_and_requires_its_receipt(self):
  initial=NativeFixture().initial();inventory=decode(initial[5][0]);inventory[10]=[field(1,'gear-a')+field(2,10)]
  initial[5]=[local.encode(inventory)];session,snapshot=self.snapshot(initial)
  debit=field(2,field(13,field(1,'gear-a')+field(2,2)))
  self.apply(snapshot,'GuildRpc','DonateToExchangeDonationRequest',field(1,'request-a')+field(2,2),{1:[field(5,debit)]})
  self.assertEqual(first(decode(decode(session._initial[5][0])[10][0]),2),8)
  session,snapshot=self.snapshot(initial);before=copy.deepcopy(session._initial)
  snapshot.apply('GuildRpc','DonateToExchangeDonationRequest',field(1,'request-a')+field(2,2),{1:[field(3,1)]})
  self.assertFalse(snapshot.valid);self.assertIn('Missing donation inventory receipt',snapshot.stop_reason)
  self.assertEqual(session._initial,before)


if __name__=='__main__':unittest.main()
