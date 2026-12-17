import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,varint
from rewards import RewardTotals

def response(credit,debit=b''):return {1:[field(1,credit)+field(2,debit)]}
class RewardTest(unittest.TestCase):
 def test_episode_xp_and_overcharge_parse_packed_and_unpacked_credits(self):
  credit=field(33,1000)+field(33,varint(1500)+varint(500))+field(39,0)+field(39,varint(5))
  r=RewardTotals();r.receive(response(credit,field(33,9000)+field(39,10)))
  rows={row['id']:row for row in r.snapshot()['rewards']}
  self.assertEqual(rows['episode_xp']['quantity'],3000);self.assertEqual(rows['episode_xp']['icon'],'icon_episode_xp')
  self.assertEqual(rows['overcharge_point']['quantity'],5);self.assertEqual(rows['overcharge_point']['icon'],'icon_overcharge_point')
  self.assertEqual(r.snapshot()['unparsedRewardFields'],[])
 def test_zero_and_negative_progress_cannot_become_huge_positive_rewards(self):
  r=RewardTotals();r.receive(response(field(33,0)+field(33,varint(2**64-1))+field(39,b'\x00\x00')+field(39,2**32-1)))
  self.assertEqual(r.snapshot()['rewards'],[]);self.assertEqual(r.snapshot()['unparsedRewardFields'],[])
 def test_malformed_progress_is_disclosed_without_partial_credit_or_losing_other_rewards(self):
  for invalid in (b'\x96',b'\x80'*10+b'\x01',varint(2**40)):
   r=RewardTotals();r.receive(response(field(33,1000)+field(33,invalid)+field(1,field(1,1)+field(2,20))+field(39,0)))
   self.assertEqual([(row['name'],row['quantity']) for row in r.snapshot()['rewards']],[('Credits',20)])
   self.assertEqual(r.snapshot()['unparsedRewardFields'],[33])
 def test_progress_reward_icons_survive_result_restoration(self):
  first=RewardTotals();first.receive(response(field(33,1500)))
  restored=RewardTotals();restored.restore(first.snapshot());restored.receive(response(field(33,varint(500))))
  self.assertEqual(restored.snapshot()['rewards'][0]['quantity'],2000)
  self.assertEqual(restored.snapshot()['rewards'][0]['icon'],'icon_episode_xp')
  self.assertEqual(first.snapshot()['rewards'][0]['quantity'],1500)
 def test_native_energy_bonus_credits_keep_types_icons_and_ignore_debits(self):
  credit=field(15,field(1,1)+field(2,45))+field(15,field(1,6)+field(2,120))
  totals=RewardTotals();totals.receive(response(credit,field(15,field(1,1)+field(2,99))))
  rows={r['id']:r for r in totals.snapshot()['rewards']};self.assertEqual(rows['1']['quantity'],45);self.assertEqual(rows['6']['quantity'],120)
  self.assertEqual(rows['6']['icon'],'icon_energy_mod');self.assertEqual(totals.snapshot()['unparsedRewardFields'],[])
 def test_logged_claim_proofs_survive_aggregation_and_snapshot_isolation(self):
  totals=RewardTotals();totals.receive(response(field(33,1500)))
  marked=totals.mark_logged(totals.snapshot()['rewards'],'claim-one')
  snapshot=totals.snapshot();self.assertEqual(marked[0]['loggedClaims'][0]['quantity'],1500)
  restored=RewardTotals();restored.restore(snapshot);restored.receive(response(field(33,100)))
  self.assertEqual(restored.snapshot()['rewards'][0]['quantity'],1600)
  self.assertEqual(restored.snapshot()['rewards'][0]['loggedClaims'][0]['quantity'],1500)
  totals.mark_logged(totals.snapshot()['rewards'],'claim-two')
  self.assertEqual(len(snapshot['rewards'][0]['loggedClaims']),1)
 def test_lightspeed_receipt_counts_instances_not_expiration_and_ignores_debits(self):
  token=lambda id:field(1,id)+field(2,1812641660)+field(3,'LST_ANNIVERSARY_QUEST_UNIT_KUIIL')
  r=RewardTotals();r.receive(response(field(36,token('one'))+field(36,token('two')),field(36,token('spent'))))
  rows=r.snapshot()['rewards'];self.assertEqual(len(rows),1);self.assertEqual(rows[0]['quantity'],2)
  self.assertIn('Kuiil',rows[0]['name']);self.assertEqual(rows[0]['category'],'Lightspeed tokens');self.assertEqual(r.snapshot()['unparsedRewardFields'],[])
  r.receive_inventory_delta({5:[field(14,token('one'))]},{5:[field(14,token('one'))+field(14,token('two'))+field(14,token('three'))]})
  self.assertEqual(r.snapshot()['rewards'][0]['quantity'],3)

 def test_inventory_fallback_counts_only_positive_changes_and_new_units(self):
  def initial(credits,material,gear,units):
   return {5:[field(9,field(1,1)+field(2,credits))+field(5,field(1,'unitshard_GREEDO')+field(2,material))+field(10,field(1,'gear')+field(2,gear))+b''.join(field(1,field(2,u)) for u in units)]}
  r=RewardTotals();r.receive(response(field(36,1)))
  r.receive_inventory_delta(initial(100,2,8,['GREEDO:THREE_STAR']),initial(150,7,3,['GREEDO:FOUR_STAR','K2SO:THREE_STAR']))
  rows=r.snapshot()['rewards']
  self.assertEqual({x['id']:x['quantity'] for x in rows},{'1':50,'unitshard_GREEDO':5,'K2SO':1})
  self.assertEqual(r.snapshot()['unparsedRewardFields'],[36])

 def test_conquest_keycards_are_parsed_from_native_credit_receipt(self):
  r=RewardTotals();r.receive(response(field(22,2)+field(22,b'\x04\x03'),field(22,1)))
  self.assertEqual(r.snapshot()['rewards'][0]['quantity'],9);self.assertEqual(r.snapshot()['rewards'][0]['name'],'Conquest keycards');self.assertEqual(r.snapshot()['unparsedRewardFields'],[])
 def test_credits_are_aggregated_and_debits_excluded(self):
  r=RewardTotals();credit=field(1,field(1,1)+field(2,500))+field(13,field(1,'gear')+field(2,2))
  r.receive(response(credit,field(1,field(1,4)+field(2,250))));r.receive(response(credit))
  rows=r.snapshot()['rewards'];self.assertEqual({x['name']:x['quantity'] for x in rows},{'Credits':1000,'gear':4})
 def test_duplicate_conversion_is_explanatory_and_not_double_counted(self):
  r=RewardTotals();shards=field(1,'unitshard_GREEDO')+field(2,15)
  source=field(1,'GREEDO:SEVEN_STAR')+field(2,2)+field(4,1)+field(5,1)
  converted=field(1,'unitshard_GREEDO')+field(2,7)+field(4,15)+field(5,15)
  r.receive(response(field(4,shards)+field(11,field(2,source)+field(3,converted))))
  self.assertEqual(r.snapshot()['rewards'][0]['quantity'],15);self.assertEqual(len(r.snapshot()['conversions']),1)
 def test_new_unlock_is_distinguished_from_existing_unit_update(self):
  r=RewardTotals(['GREEDO']);r.receive(response(field(2,field(2,'GREEDO:SEVEN_STAR')+field(8,7))+field(2,field(2,'K2SO:THREE_STAR')+field(8,3))))
  self.assertEqual({x['category'] for x in r.snapshot()['rewards']},{'Characters unlocked','Character updates'})
 def test_progress_snapshot_is_immutable_and_unknown_rewards_disclosed(self):
  r=RewardTotals();r.receive(response(field(1,field(2,20))+field(36,field(1,'unknown'))));before=r.snapshot();r.receive(response(field(1,field(2,30))))
  self.assertEqual(before['rewards'][0]['quantity'],20);self.assertEqual(before['unparsedRewardFields'],[36])
 def test_purchase_rewards_survive_failed_balance_refresh(self):
  from activities import spend_ally_points
  class Session:
   def __init__(self):self.purchased=False;self._initial={18:[field(1,field(1,'premium-pack-silver')+field(2,field(1,4)+field(2,250)))]}
   def account(self):
    if self.purchased:raise OSError('refresh failed')
    return dict(currencies=[dict(type=4,quantity=250)],roster=[])
   def rpc(self,*args):self.purchased=True;return response(field(1,field(1,1)+field(2,500)))
  _,result=spend_ally_points(Session());self.assertEqual(result['unverifiedCards'],1);self.assertEqual(result['rewards'][0]['quantity'],500);self.assertEqual(result['cards'],0)
 def test_verified_debit_receipts_reduce_refreshes_and_preserve_previous_gains(self):
  from activities import spend_ally_points
  class Session:
   def __init__(self):self.calls=0;self.refreshes=0;self._initial={18:[field(1,field(1,'premium-pack-silver')+field(2,field(1,4)+field(2,250)))]}
   def account(self):self.refreshes+=1;return dict(currencies=[dict(type=4,quantity=6250-self.calls*250)],roster=[])
   def rpc(self,*args):self.calls+=1;return {2:[0],1:[field(1,field(13,field(1,'gear')+field(2,1)))+field(2,field(1,field(1,4)+field(2,250)))]}
  old=RewardTotals();old.receive(response(field(13,field(1,'gear')+field(2,10))));previous=dict(cards=10,spent=2500,budget=8750,**old.snapshot())
  session=Session();_,result=spend_ally_points(session,previous=previous)
  self.assertEqual((session.calls,session.refreshes),(25,3));self.assertEqual((result['cards'],result['spent']),(35,8750));self.assertEqual(result['rewards'][0]['quantity'],35);self.assertIsNone(result['error'])
if __name__=='__main__':unittest.main()
