"""Receipt arithmetic only: no saved accounts, transport, sessions or mutation API."""
import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,first,field,energy_snapshot
from energy_bonus_projection import credit,disposition


def row(kind,maximum,full_at,rate=360,overflow=0):return field(1,kind)+field(2,full_at)+field(3,maximum)+field(4,rate)+field(6,overflow)


class EnergyBonusProjectionTests(unittest.TestCase):
 def test_retained_brill_and_c3_row_shapes_with_explicit_fixture_credits_preserve_tick_phase(self):
  for kind,maximum,actual_full_at,rate,now,amount,before,after in [
   (1,106,1797287548,360,1797280240,80,5,85),(5,106,1797330484,720,1797280240,35,1,36),
   (1,103,1797291324,360,1797280271,70,2,72),(5,103,1797325536,720,1797280271,35,5,40)]:
   with self.subTest(kind=kind,maximum=maximum):
    baseline=row(kind,maximum,actual_full_at+amount*rate,rate);player={4:[baseline]}
    self.assertEqual(energy_snapshot(baseline,now)['current'],before)
    credit(player,kind,amount,now);projected=energy_snapshot(player[4][0],now)
    self.assertEqual((projected['current'],projected['overflow'],projected['fullAt']),(after,0,actual_full_at))
    next_tick=actual_full_at-(maximum-after-1)*rate
    self.assertEqual(energy_snapshot(player[4][0],next_tick-1)['current'],after)
    self.assertEqual(energy_snapshot(player[4][0],next_tick)['current'],after+1)

 def test_credit_crosses_capacity_once_and_stops_regeneration_at_the_cap(self):
  for amount,expected,overflow in [(5,100,0),(12,107,7)]:
   player={4:[row(1,100,2800)]};credit(player,1,amount,1000)
   self.assertEqual(energy_snapshot(player[4][0],1000)['current'],expected)
   self.assertEqual(first(decode(player[4][0]),6),overflow)
   self.assertEqual(energy_snapshot(player[4][0],100000)['current'],expected)

 def test_existing_overflow_and_other_records_are_preserved_without_rewriting_another_pool(self):
  untouched=row(5,100,37000,720);player={4:[row(1,100,900,360,8),untouched],19:[b'identity-preserved']}
  credit(player,1,20,1000.75)
  self.assertEqual(energy_snapshot(player[4][0],1000.75)['current'],128);self.assertEqual(first(decode(player[4][0]),6),28)
  self.assertEqual(player[4][1],untouched);self.assertEqual(player[19],[b'identity-preserved'])

 def test_prior_overflow_projection_is_normalized_below_capacity_without_changing_the_balance(self):
  player={4:[row(1,100,9100,360,5)]}
  before=energy_snapshot(player[4][0],1000)['current'];credit(player,1,10,1000)
  self.assertEqual(energy_snapshot(player[4][0],1000)['current'],before+10);self.assertEqual(first(decode(player[4][0]),6),0)

 def test_zero_credit_is_a_noop_and_malformed_records_are_not_partially_changed(self):
  player={};credit(player,1,0,1000);self.assertEqual(player,{})
  bad=[{4:[]},{4:[row(1,100,1000),row(1,100,1000)]},{4:[row(1,100,2000,0)]},{4:[row(1,0,1000)]},{4:[row(1,100,1000000)]}]
  for player in bad:
   saved=copy.deepcopy(player)
   with self.assertRaises(ValueError):credit(player,1,10,1000)
   self.assertEqual(player,saved)
  player={4:[row(1,100,1000)]}
  for amount in (-1,True,1.5,100001):
   with self.assertRaises(ValueError):credit(player,1,amount,1000)

 def test_levelup_receipts_distinguish_pre_and_already_included_bonus_with_known_debit(self):
  for kind,amount,cost in [(1,80,12),(5,35,0)]:
   before={4:[row(kind,105,1000+(105-20)*360)]}
   for supplied,expected in [(20-cost,'apply'),(20-cost+amount,'included')]:
    returned={4:[row(kind,106,1006+(106-supplied)*360)]}
    self.assertEqual(disposition(before,returned,kind,amount,cost,1000,1006),expected)

 def test_levelup_receipts_stop_for_ambiguous_or_unexplained_current_instead_of_loosening_tolerance(self):
  before={4:[row(1,105,1000+(105-20)*360)]}
  for amount,current,message in [(1,21,'ambiguous'),(80,50,'does not match')]:
   returned={4:[row(1,106,1006+(106-current)*360)]}
   with self.assertRaisesRegex(ValueError,message):disposition(before,returned,1,amount,0,1000,1006)

 def test_over_cap_pre_bonus_reply_keeps_explicit_maximum_increase_and_ambiguous_stop(self):
  before={4:[row(1,100,900,overflow=20)]};returned={4:[row(1,101,900,overflow=20)]}
  self.assertEqual(disposition(before,returned,1,35,0,1000,1006),'apply')
  with self.assertRaisesRegex(ValueError,'ambiguous'):disposition(before,returned,1,1,0,1000,1006)

 def test_over_cap_included_bonus_reply_keeps_maximum_increase_without_inventing_regeneration(self):
  before={4:[row(1,100,900,overflow=20)]};returned={4:[row(1,101,900,overflow=55)]}
  self.assertEqual(disposition(before,returned,1,35,0,1000,1006),'included')
  unexplained={4:[row(1,101,900,overflow=21)]}
  with self.assertRaisesRegex(ValueError,'does not match'):disposition(before,unexplained,1,35,0,1000,1006)


if __name__=='__main__':unittest.main()
