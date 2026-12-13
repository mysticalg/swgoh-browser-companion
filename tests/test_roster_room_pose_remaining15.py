"""Repeat all 15 exact source/native matrix boundaries and skin checks."""
import unittest,sys,gc
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
import roster_room_pose_remaining15_recover as r
import roster_room_pose_remaining15_verify as geometry
from roster_room_pose_remaining15_native import NativePipeline,bits
class NativeRemaining15(unittest.TestCase):
 def test_all_15_original_pose_and_actual_native_local_matrices(self):
  from export_cantina_mandalorian_slow_walk import SlowWalkCPU
  cpu=SlowWalkCPU();native=NativePipeline();names=r.read(ROOT/'work/roster-room-source-evidence/binding-names.json')
  for gap in r.scope():
   with self.subTest(definition=gap['definition']):
    actual=r.recover_one(gap,cpu,native,names);stored=r.read(r.OUT/'poses'/f"{gap['modelKey']}.json")
    for field in ['localMatrices','validationChannels','sourceSample','nativeBodyPolicy','states','stateConstants','hierarchy','exportNodeBindings','pathAliases','staticRendererLimitations']:
     self.assertEqual(actual[field],stored[field],field)
    self.assertTrue(all(.99<m['rawQuaternionNorm']<1.01 for m in actual['localMatrices']))
   gc.collect()
 def test_all_15_original_mesh_and_preserved_skin_replay(self):
  for gap in r.scope():
   with self.subTest(definition=gap['definition']):
    row=r.read(r.OUT/'poses'/f"{gap['modelKey']}.json");proof=geometry.verify_one(gap,row);self.assertEqual(proof,row['geometryProof']);self.assertLess(proof['maxOriginalSourceReplayError'],2e-6)
    if gap['definition']=='CAPTAINREX':self.assertEqual(proof['staticReferenceOnlyParts'],['commanderrex_helm_mesh'])
    else:self.assertEqual(proof['staticReferenceOnlyParts'],[])
   gc.collect()
 def test_actual_native_adversarial_and_euler_conversion_goldens(self):
  native=NativePipeline();proof=r.read(r.OUT/'source/native-math.json')
  for golden in proof['adversarial']:
   actual=native.trs(golden['rawPosition'],golden['rawQuaternion'],golden['rawScale']);self.assertEqual(bits(actual['nativeLocalMatrix']),bits(golden['nativeLocalMatrix']));self.assertEqual(bits(actual['nativeStoredQuaternion']),bits(golden['nativeStoredQuaternion']))
  for key in ['bailorgana','sergeantmelshi']:
   row=r.read(r.OUT/'poses'/f'{key}.json')
   for m in row['localMatrices']:
    if m['sourceEuler']:self.assertEqual(native.euler(m['sourceEuler']['degrees']),m['sourceEuler'])
if __name__=='__main__':unittest.main()
