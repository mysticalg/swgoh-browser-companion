"""Episode Points receipts flow through the shared Smart path on every run."""
import copy, unittest
from unittest.mock import patch
from test_smart_two_snapshots import MixedFixture, KEY, nodes
from protocol import field, varint, decode, first
from rewards import RewardTotals
import smart, smart_snapshot as local, account_updates, farming, free_rewards


def response(credit=b'', debit=b''):
 return {1:[field(1,credit)+field(2,debit)]}


class EpisodeServer(MixedFixture):
 def __init__(self,code):
  self.code=code;self.points=0;self.grant=250;super().__init__()
 def player(self):
  player=decode(super().player());player[19]=[int(self.code)];return local.encode(player)
 def initial(self):
  initial=super().initial();initial[83]=[field(1,'episode-fixture')+field(2,self.points)];return initial
 def rpc(self,service,method,payload=b''):
  result=super().rpc(service,method,payload)
  if method=='RedeemGrindTicketsMulti':
   self.points+=self.grant
   delta=decode(result[2][0]);credit=decode(first(delta,1,b''))
   # One unpacked value and a packed pair, as admitted by the native schema.
   credit[33]=[50,varint(self.grant-50)+varint(0)]
   delta[1]=[local.encode(credit)];result[2]=[local.encode(delta)]
  return result


class EpisodePointRewardTests(unittest.TestCase):
 def test_packed_unpacked_credits_are_reported_separately_from_episode_currency(self):
  totals=RewardTotals()
  totals.receive(response(field(33,125)+field(33,varint(250)+varint(0))+field(1,field(1,48)+field(2,10)),field(33,900)))
  snapshot=totals.snapshot();rows={row['id']:row for row in snapshot['rewards']}
  self.assertEqual(rows['episode_points'],dict(category='Episode progress',id='episode_points',name='Episode Points',quantity=375,bonus=0))
  self.assertEqual(rows['48']['quantity'],10)
  self.assertEqual(snapshot['unparsedRewardFields'],[])
  self.assertEqual(snapshot['rewardReceipts'],1)

 def test_zero_debits_and_repeat_runs_do_not_invent_or_double_count_points(self):
  totals=RewardTotals();totals.receive(response(field(33,0),field(33,100)))
  self.assertEqual(totals.snapshot()['rewards'],[])
  totals.receive(response(field(33,250)));first_snapshot=totals.snapshot()
  totals.receive(response(field(33,500)))
  self.assertEqual(first_snapshot['rewards'][0]['quantity'],250)
  self.assertEqual(totals.snapshot()['rewards'][0]['quantity'],750)
  restored=RewardTotals();restored.restore(totals.snapshot())
  self.assertEqual(restored.snapshot(),totals.snapshot())
  fresh=RewardTotals();fresh.receive(response(field(33,100)))
  self.assertEqual(fresh.snapshot()['rewards'][0]['quantity'],100)

 def test_malformed_negative_and_overflowing_credits_are_rejected(self):
  bad=[field(33,b'\x80'),field(33,2**64-1),field(33,2**31),field(33,2**31-1)+field(33,1),field(33,2**40)]
  for credit in bad:
   with self.subTest(credit=credit):
    totals=RewardTotals()
    with self.assertRaises(ValueError):totals.receive(response(credit))
    self.assertEqual(totals.snapshot()['rewards'],[])

 def test_other_unknown_fields_remain_disclosed(self):
  totals=RewardTotals();totals.receive(response(field(33,100)+field(36,1)))
  self.assertEqual(totals.snapshot()['unparsedRewardFields'],[36])
  self.assertEqual(totals.snapshot()['rewards'][0]['quantity'],100)

 def test_reporting_does_not_apply_episode_progress_twice(self):
  initial={5:[b''],83:[field(1,'episode-fixture')+field(2,800)]}
  delta=field(1,field(33,250));local.inventory_delta(initial,delta)
  accepted=copy.deepcopy(initial)
  totals=RewardTotals();totals.receive({1:[delta]})
  self.assertEqual(initial,accepted)
  self.assertEqual(first(decode(initial[83][0]),2),1050)
  self.assertEqual(totals.snapshot()['rewards'][0]['quantity'],250)

 def test_all_alts_recognize_episode_points_in_repeated_actual_smart_invocations(self):
  options=dict(steps=['farming'],farmNode=KEY,galacticWarRoutine=False,coliseumRoutine=False,
   merrickRoutine=False,eventsRoutine=False,autoFarming=True,autoResources=False,autoUpgrades=False,
   autoEnergyRefills=False,crystalLimit=0)
  mission=dict(cap='',cooldown='',cost=[dict(type=8,id='PVE',minQuantity=6,maxQuantity=6)])
  definition=dict(id='episode-fixture',regularImmediateRankRewardPreview=[])
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='episode-credit-fixture'),patch.object(farming,'nodes',nodes),patch.dict(farming.MISSIONS,{KEY:mission}),patch.dict(free_rewards.CATALOGUE,{'episodes':[definition]}):
   for index in range(11):
    session=EpisodeServer(str(300000001+index));expected=0
    for grant in (250,500):
     with self.subTest(alt=index,grant=grant):
      session.grant=grant;session.stored[1]=6;session.tickets=1
      profile,result=smart.run(session,options,lambda _:None);expected+=grant
      self.assertIsNone(result['error'],result)
      self.assertFalse(result['stageFailures'],result)
      self.assertFalse(result.get('reconciliationNeeded'))
      self.assertEqual(result['unparsedRewardFields'],[])
      reward=next(row for row in result['rewards'] if row['id']=='episode_points')
      self.assertEqual(reward['quantity'],grant)
      self.assertEqual(profile['allyCode'],session.code)
      self.assertEqual(first(decode(session._initial[83][0]),2),expected)


if __name__=='__main__':unittest.main()
