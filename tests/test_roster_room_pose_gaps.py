"""Every supplied gap independently replayed from installed original sources."""
import unittest,sys,gc,struct,os,json,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
REPLAY=os.environ.get('SWGOH_REPLAY_ROSTER_NATIVE_SOURCE')=='1'
if REPLAY:
 import roster_room_pose_gaps_recover as r
 import roster_room_pose_gaps_verify as geometry
@unittest.skipUnless(REPLAY, 'Original cache/native-VM replay is explicit opt-in; imported evidence was already verified by producer')
class PoseGapReplay(unittest.TestCase):
 def test_all_43_exact_original_sampling_bindings_and_states(self):
  from export_cantina_mandalorian_slow_walk import SlowWalkCPU
  cpu=SlowWalkCPU();names=r.read(ROOT/'work/roster-room-source-evidence/binding-names.json')
  for gap in r.inputs()['records']:
   with self.subTest(definition=gap['definition']):
    actual=r.recover_one(gap,cpu,names);stored=r.read(r.OUT/'poses'/f"{gap['modelKey']}.json")
    for field in ['sourceTime','clipPathId','clipTreeSha256','avatarTreeSha256','controllerTreeSha256','sourceSample','nativeEvaluation','sampling','gapResolutions','hierarchy','originalSkinInputs','rigidAttachments','stateConstants']:
     self.assertEqual(actual[field],stored[field],field)
    self.assertEqual(actual['sourceSample']['unresolvedDirect'],[])
   gc.collect()
 def test_all_43_original_mesh_vs_actual_exported_hierarchy_and_restored_skin(self):
  for gap in r.inputs()['records']:
   with self.subTest(definition=gap['definition']):
    row=r.read(r.OUT/'poses'/f"{gap['modelKey']}.json");bindings,proof=geometry.verify_one(gap,row)
    self.assertEqual(bindings,row['exportNodeBindings']);self.assertEqual(proof,row['geometryProof'])
    # Float32 position/skin reconstruction closure, NOT a floor-contact gate.
    self.assertLess(proof['maxSourceReplayError'],2e-6)
    self.assertGreater(proof['vertices'],100)
   gc.collect()
 def test_wrong_original_sources_and_unresolved_weighted_slots_reject(self):
  from copy import deepcopy
  gap=deepcopy(r.inputs()['records'][0]);gap['modelSha256']='0'*64
  with self.assertRaisesRegex(ValueError,'Model differs'):r.source(gap)
  gap=r.inputs()['records'][0];s=r.source(gap);wrong={**gap,'clipTreeSha256':'0'*64}
  with self.assertRaises(ValueError):r.select_clip(s,wrong)
  binding=dict(path=123,attribute=2)
  with self.assertRaises(ValueError):r.resolve_binding(binding,[0,0,0,1],s,{},set([123]),set(),set())
class PortablePoseOverlayMetadata(unittest.TestCase):
 def test_runtime_input_and_overlay_catalogue_exact_fingerprints(self):
  scope=(ROOT/'assets/roster-room-pose-gaps/source/primary-input-scope.json').read_bytes()
  self.assertEqual(len(scope),207633)
  self.assertEqual(hashlib.sha256(scope).hexdigest(),'91b6df75937cbdd6d13ea4e54c719fd7de65ddba9f6c85e8555aa7a66b17b9da')
  raw=(ROOT/'assets/roster-room-pose-gaps/catalogue.json').read_bytes()
  self.assertEqual(hashlib.sha256(raw).hexdigest(),'5cbef08c8aff04a27dc0fa26e238010d0f203a38dd09669a47c860e999f99a2d')
 def test_all43_pose_hashes_scope_and_actual_source_times(self):
  folder=ROOT/'assets/roster-room-pose-gaps';catalogue=json.loads((folder/'catalogue.json').read_bytes())
  self.assertEqual(len(catalogue['records']),43)
  for definition,receipt in catalogue['records'].items():
   raw=(folder/receipt['file']).read_bytes();self.assertEqual(hashlib.sha256(raw).hexdigest(),receipt['sha256'])
   pose=json.loads(raw);self.assertEqual(pose['definition'],definition)
   self.assertEqual(pose['modelSha256'],receipt['modelSha256']);self.assertEqual(pose['sourceTime'],receipt['sourceTime'])
   self.assertEqual(pose['presentationTime'],0);self.assertEqual(pose['sourceSample']['unresolvedDirect'],[])
if __name__=='__main__':unittest.main()
