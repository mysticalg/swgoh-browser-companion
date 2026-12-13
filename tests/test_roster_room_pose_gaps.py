"""Every supplied gap independently replayed from installed original sources."""
import unittest,sys,gc,struct
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
import roster_room_pose_gaps_recover as r
import roster_room_pose_gaps_verify as geometry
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
if __name__=='__main__':unittest.main()
