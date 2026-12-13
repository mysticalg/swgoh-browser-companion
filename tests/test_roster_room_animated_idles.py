"""Focused complete-catalogue and native arithmetic assertions; no game calls."""
import unittest,json,pathlib,hashlib,gzip,struct,math,sys
ROOT=pathlib.Path(__file__).resolve().parents[1];OUT=ROOT/'assets/roster-room-animated-idles'
read=lambda p:json.loads(p.read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
class NativeIdleTests(unittest.TestCase):
 def test_all_351_identities_and_full_cycle_payloads(self):
  cat=read(OUT/'catalogue.json');self.assertEqual(len(cat['models']),351);ready=0
  for key,entry in cat['models'].items():
   raw=(OUT/entry['file']).read_bytes();self.assertEqual(sha(raw),entry['sha256'],key);r=json.loads(raw);self.assertEqual(r['modelSha256'],entry['modelSha256'])
   if r['status']=='pending':self.assertTrue(r['reason']);self.assertTrue(r.get('boundaryCategory'));continue
   ready+=1;m=r['matrices'];t=r['sourceTime'];self.assertGreater(t['duration'],0);self.assertGreater(t['frames'],2);self.assertEqual(m['columns'],len(r['sourceTransformIds'])*16);self.assertEqual(len(set(r['sourceTransformIds'])),len(r['sourceTransformIds']));self.assertTrue(all(isinstance(x,str) for x in r['sourceTransformIds']))
   packed=(OUT/m['file']).read_bytes();self.assertEqual(sha(packed),m['sha256']);data=gzip.decompress(packed);self.assertEqual(sha(data),m['rawSha256']);self.assertEqual(len(data),t['frames']*len(m['variableColumns'])*4);self.assertTrue(all(math.isfinite(x[0]) for x in struct.iter_unpack('<f',data)));self.assertGreater(len(m['variableColumns']),0)
   self.assertLessEqual(r['proof']['maxWeightedReplayError'],5e-5,key);self.assertGreater(r['proof']['maxVertexDisplacement'],1e-6,key);self.assertEqual(len(r['proof']['samples']),5);self.assertEqual(len(r['nativeScalarProof']),4);self.assertFalse(r['sourceAnimatorStateActiveClaim']);self.assertFalse(r['sourceTime']['loopBlendApplied'])
   if 'sourceRendererStates' in r:self.assertEqual(len(r['sourceRendererStates']['frames']),t['frames']);self.assertTrue(all(isinstance(v,bool) for frame in r['sourceRendererStates']['frames'] for v in frame))
  self.assertEqual(ready,cat['coverage']['ready']);self.assertEqual(ready+cat['coverage']['pending'],351)
 def test_original_matrix_columns_against_native_goldens(self):
  sys.path.insert(0,str(ROOT/'tools'));from roster_room_animated_idles_source import normalization_port,matrix_port
  p=read(OUT/'source/native-matrix-proof.json')
  for case in p['adversarial']:
   q=normalization_port(case['rawQuaternion'],p['epsilon']);matrix=matrix_port(case['rawPosition'],q,case['rawScale'],p['constants']);self.assertEqual(struct.pack('<16f',*matrix),struct.pack('<16f',*case['nativeLocalMatrix']))
 def test_skin_variants_are_not_interchangeable(self):
  cat=read(OUT/'catalogue.json');r=read(OUT/cat['models']['mandalorian']['file']);self.assertEqual(r['modelSha256'],'53912c2f726ba6dcdd24440e9b291c73a99329e3b11378402864b23192e0886f');self.assertEqual(r['variants'][0]['skinMode'],'parent-weighted-original-restored');self.assertEqual(cat['correctedMandalorianVariant']['modelSha256'],'9b73f9379f02e08381a8b26acb89d16ffdcfd2e1fdbbabf604c595c4f5d26d20');self.assertNotIn(cat['correctedMandalorianVariant']['modelSha256'],[v['modelSha256'] for v in r['variants']]);self.assertTrue(all(x.get('rawPositionMaxError',0)<=3e-5 for x in r['skinRestorationProof']))
 def test_native_sparse_dense_actual_nonkey_times(self):
  sys.path.insert(0,str(ROOT/'tools'));from roster_room_animated_idles_source import ACTOR,source,FullSourceCPU,stream_channels,scalar_sample,f
  base=read(ACTOR/'assets/roster-room-source-evidence/catalogue.json');cpu=FullSourceCPU()
  for key in ['han','bb8','mandalorian','b1_battledroid']:
   b=base['models'][key];prior=read(ACTOR/f'assets/roster-room-source-evidence/poses/{key}.json');s=source.source(dict(prior,modelKey=key,sourceBundleSha256=b['sourceBundleSha256']));ptr,_=source.select_clip(s,prior);clip=ptr.read_typetree();channels=stream_channels(clip);start=clip['m_MuscleClip']['m_StartTime'];duration=clip['m_MuscleClip']['m_StopTime']-start;cpu.reset_context();cpu.scalar_context(clip)
   for phase in [.003,.117,.349,.731,.999,.13]:
    t=f(start+phase*duration);native=cpu.dense_sample(t);ported=scalar_sample(clip,channels,t);self.assertEqual(struct.pack('<'+'f'*len(native),*native),struct.pack('<'+'f'*len(ported),*ported),(key,t))
if __name__=='__main__':unittest.main()
