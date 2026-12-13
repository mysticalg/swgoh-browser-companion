"""Repeat all 15 exact source/native matrix boundaries and skin checks."""
import unittest,sys,gc,os,json,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
REPLAY=os.environ.get('SWGOH_REPLAY_ROSTER_NATIVE_SOURCE')=='1'
if REPLAY:
 import roster_room_pose_remaining15_recover as r
 import roster_room_pose_remaining15_verify as geometry
 from roster_room_pose_remaining15_native import NativePipeline,bits
@unittest.skipUnless(REPLAY, 'Original cache/native-VM replay is explicit opt-in; imported evidence was already verified by producer')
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
class PortableRemaining15(unittest.TestCase):
 def test_runtime_input_catalogue_and_math_hashes(self):
  folder=ROOT/'assets/roster-room-pose-remaining15'
  expected={'source/primary-input-scope.json':'adf83f1a6b4a5656756a49ddeb81abed0e775d2bf821317a28dd3fb2a2567a37','catalogue.json':'946754a178ed34582faa8a950379877c7ff8f086fbfcbc07955f574f7d33b60a','source/native-math.json':'518a4bcc4cc19c9e8e308dfdb7618a1dbc4d354203152be3834b5eb8db52a85a'}
  for name,sha in expected.items():self.assertEqual(hashlib.sha256((folder/name).read_bytes()).hexdigest(),sha)
  self.assertEqual(len((folder/'source/primary-input-scope.json').read_bytes()),230745)
 def test_all15_pose_hashes_native_columns_and_static_photo_qualification(self):
  folder=ROOT/'assets/roster-room-pose-remaining15';catalogue=json.loads((folder/'catalogue.json').read_bytes());count=0
  self.assertEqual(len(catalogue['records']),15)
  for definition,receipt in catalogue['records'].items():
   raw=(folder/receipt['file']).read_bytes();self.assertEqual(hashlib.sha256(raw).hexdigest(),receipt['sha256']);pose=json.loads(raw)
   self.assertEqual(pose['definition'],definition);self.assertEqual(pose['modelSha256'],receipt['modelSha256']);self.assertEqual(pose['sourceTime'],0)
   count+=len(pose['localMatrices']);self.assertTrue(all(len(row['nativeLocalMatrix'])==16 for row in pose['localMatrices']))
   self.assertEqual(len(pose['staticRendererLimitations']),1 if definition=='CAPTAINREX' else 0)
  self.assertEqual(count,445)
if __name__=='__main__':unittest.main()
