"""Recovered stamina must not remain frozen at a stored zero across jobs."""
import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import conquest,conquest_stamina as stamina
from test_conquest_combat import party,state

NOW=1797950000

class ConquestStaminaTests(unittest.TestCase):
 def test_native_metadata_and_whole_recovery_steps(self):
  self.assertEqual(stamina.settings({}),(1,1800))
  row=decode(field(1,'actor')+field(2,0)+field(4,NOW))
  self.assertEqual(stamina.remaining(row,NOW+17999,(1,1800)),9)
  self.assertEqual(stamina.remaining(row,NOW+18000,(1,1800)),10)

 def test_missing_future_and_millisecond_timestamps_remain_bounded(self):
  self.assertEqual(stamina.remaining({2:[7]},NOW,(1,1800)),7)
  self.assertEqual(stamina.remaining({2:[7],4:[NOW+1]},NOW,(1,1800)),7)
  self.assertEqual(stamina.remaining({2:[7],4:[NOW*1000]},NOW+1800,(1,1800)),8)
  self.assertEqual(stamina.remaining({2:[99],4:[NOW]},NOW+18000,(1,1800)),100)

 def test_only_native_case_correct_account_overrides_apply(self):
  initial={4:[field(1,'conquest-stamina-recovery-duration-in-seconds')+field(2,'3600')]}
  self.assertEqual(stamina.settings(initial),(1,3600))
  initial={4:[field(1,'conquest-STAMINA-recovery-duration-in-seconds')+field(2,'3600')]}
  self.assertEqual(stamina.settings(initial),(1,1800))

 def test_recovery_never_mutates_saved_receipts_and_boosts_are_conservative(self):
  initial={71:[state()+field(21,900)+field(14,field(1,'actor')+field(2,0)+field(4,NOW))]};before=copy.deepcopy(initial)
  self.assertEqual(stamina.current(initial,NOW+1800),{'actor':1});self.assertEqual(initial,before)

 def test_squad_admits_exhausted_characters_only_after_ten_points_recover(self):
  initial,_=party(('ROYALGUARD','YOUNGLANDO','YODADSV','GREEFKARGA','VADER'))
  initial[71][0]+=b''.join(field(14,field(1,name+'-owned')+field(2,0)+field(4,NOW)) for name in ('ROYALGUARD','YOUNGLANDO','YODADSV','GREEFKARGA','VADER'))
  class Session:pass
  session=Session();session._initial=initial;session.server_time=NOW+17999
  q=dict(definition='CONQUEST_VOL26',difficulty=8)
  meta=next(n for s in conquest.DATA['definitions']['CONQUEST_VOL26']['difficulties']['8']['sectors'] if s['id']=='S0' for n in s['nodes'] if n['id']=='N2A')
  row=conquest.node_row('CONQUEST_VOL26',8,'S0',meta)
  self.assertIsNone(conquest.squad(session,q,row))
  session.server_time=NOW+18000;self.assertEqual(len(decode(conquest.squad(session,q,row))[1]),5)

if __name__=='__main__':unittest.main()
