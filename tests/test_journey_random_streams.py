"""Fresh BattleStart construction, not a claim of complete battle draw order."""
import sys,unittest
from copy import deepcopy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_rng import BattleRandomStreams,JavaRandom,DATA_VERSION

class BattleRandomStreamTests(unittest.TestCase):
 def test_same_battle_seed_creates_independent_objects_without_advancing_any_stream(self):
  streams=BattleRandomStreams.fresh(DATA_VERSION,123)
  rows=list(vars(streams).values())
  self.assertEqual(len({id(row) for row in rows}),5)
  self.assertTrue(all(row.seed==JavaRandom(123).seed and row.calls==0 for row in rows))
  streams.battle.next_int(100)
  self.assertEqual([row.calls for row in rows],[1,0,0,0,0])
  self.assertEqual(streams.player_target.next_int(100),streams.opponent_target.next_int(100))
 def test_seed_is_signed_int32_before_java_constructor_not_unsigned_varint(self):
  for value in (-1,0xffffffff,0xffffffffffffffff):
   streams=BattleRandomStreams.fresh(DATA_VERSION,value)
   self.assertEqual(streams.battle.seed,JavaRandom(-1).seed)
  self.assertEqual(BattleRandomStreams.fresh(DATA_VERSION,0x80000000).battle.seed,JavaRandom(-(1<<31)).seed)
 def test_transaction_copy_preserves_alias_and_independent_stream_states(self):
  streams=BattleRandomStreams.fresh(DATA_VERSION,91)
  wrapper={'streams':streams,'battle':streams.battle};copy=deepcopy(wrapper)
  self.assertIs(copy['streams'].battle,copy['battle'])
  copy['battle'].next_int(1)
  self.assertEqual(streams.battle.calls,0)
  self.assertEqual(copy['streams'].player_ability.calls,0)
 def test_unverified_version_or_nonprotocol_seed_does_not_initialize(self):
  for version,seed in [('future',123),(DATA_VERSION,True),(DATA_VERSION,None),(DATA_VERSION,1<<64)]:
   with self.subTest(version=version,seed=seed),self.assertRaises(ValueError):BattleRandomStreams.fresh(version,seed)

if __name__=='__main__':unittest.main()
