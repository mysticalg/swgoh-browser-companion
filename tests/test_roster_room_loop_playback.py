import sys,json,unittest,hashlib,gzip
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from roster_room_loop_playback_native import LoopTimeCPU
from roster_room_loop_playback_probe import NativePE,sha
OUT=ROOT/'assets/roster-room-loop-playback'
class OriginalLoopTests(unittest.TestCase):
 def test_original_native_leaf(self):
  proof=json.loads((OUT/'source/native-time-proof.json').read_bytes());cpu=LoopTimeCPU()
  for row in proof['cases']:self.assertEqual(cpu.sample_time(**row['inputs']),row['native'])
  self.assertEqual(proof['maxUlpError'],0);p=NativePE('UnityPlayer.dll');self.assertEqual(sha(p.raw),proof['engineSha256'])
  for code in proof['code']:self.assertEqual(sha(p.read(int(code['startRva'],16),int(code['endRva'],16)-int(code['startRva'],16))),code['sha256'])
 def test_all_immutable_inputs_and_admission_domains(self):
  c=json.loads((OUT/'catalogue.json').read_bytes());self.assertEqual(len(c['cases']),23)
  self.assertEqual(sum(r['scope']=='old22-endpoint-diagnostic' for r in c['cases'].values()),22)
  off=[]
  for key,r in c['cases'].items():
   for source in r['dependencies'].values():self.assertEqual(sha((ROOT/source['file']).read_bytes()),source['workingSha256'])
   self.assertTrue(r['clipSettings']['m_LoopTime']);self.assertFalse(r['animator']['m_ApplyRootMotion']);self.assertTrue(r['states'][0]['raw']['m_Loop']);self.assertFalse(r['states'][0]['raw']['m_Mirror']);self.assertFalse(r['classification']['thresholdIsNativeValidityRule'])
   metrics=r['metrics'];self.assertLess(metrics['maxWeightedReplayError'],5e-5);self.assertLess(metrics['endpointExtraFrameMax'],1e-6);self.assertGreater(metrics['lastPlayedToStartMax'],.01)
   self.assertEqual(r['deltaArray']['maxStartPairError'],0);self.assertEqual(r['deltaArray']['maxStopPairError'],0)
   if not r['clipSettings']['m_LoopBlend']:off.append(key)
  self.assertEqual(sorted(off),['batcher','geonosian_soldier'])
 def test_prior_metric_origin_and_actual_played_frames(self):
  c=json.loads((OUT/'catalogue.json').read_bytes());r=c['cases']['bossk'];self.assertEqual(r['metrics']['terminalFrame'],93);self.assertEqual(r['metrics']['lastPlayedFrame'],92)
  self.assertEqual(c['cases']['jangofett']['scope'],'requested14-supplement');self.assertIsNone(c['cases']['jangofett']['metrics']['priorEndpointMax'])
  original=(ROOT/'tools/roster_room_animated_idles_finalize.py').read_text();self.assertIn("['samples'][-1]['maxVertexDisplacementFromStart']",original)
if __name__=='__main__':unittest.main()
