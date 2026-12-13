"""Exact original two-source identities and numerical receipts, no game process."""
import sys,json,gzip,unittest
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
import roster_room_owned_idle_bindings_export as e
class SourceProof(unittest.TestCase):
 @classmethod
 def setUpClass(cls):e.configure()
 def test_anakin_absent_exact_source_nodes_not_weighted_targets(self):
  s,b,p=e.own_source('anakinknight');cert=e.certificate(s,dict(b,modelKey='anakinknight'),p);saved=e.read(e.OUT/'proofs/anakinknight.json');self.assertEqual(cert,saved);self.assertEqual(len(cert['unboundAvatarSlots']),9);index,aids=e.source.resolution_index(s,set(),set());e.CONTEXT['anakinknight']={'absent':{r['pathCrc'] for r in cert['unboundAvatarSlots']}}
  for binding in cert['absentChannelBindings']:
   with self.assertRaisesRegex(ValueError,'Native Avatar skeleton'):e.ORIGINAL_RESOLVE(binding,[],s,index,aids,set(),set())
   self.assertEqual(e.safe_resolve(binding,[],s,index,aids,set(),set())['status'],'unbound-original-avatar-no-source-target')
  self.assertTrue(all(set(r['positiveBoneIds'])<=set(map(str,s['ids'])) for r in cert['sourceSkins']))
 def test_leia_original_detached_root_and_pinned_export_binding(self):
  s,b,p=e.own_source('leia_princess');self.assertEqual(s['trs'][5219189901674145982].m_Father.m_PathID,0);raw,d,a=e.glb(ROOT/'assets/cantina/avatars/leia_princess.glb');mapping=e.old.mapping(s,b,d);self.assertEqual(next(r['transformPathId'] for r in mapping if r['nodeIndex']==32),'5219189901674145982');rigid=e.source.source_skins(s,b)[3];self.assertEqual(len([r for r in rigid if r['renderer']=='pst_defendersportingblaster_pre']),2);self.assertEqual(e.certificate(s,dict(b,modelKey='leia_princess'),p),e.read(e.OUT/'proofs/leia_princess.json'))
 def test_numeric_cycle_and_independent_held_out_original_skin_evidence(self):
  for key in ['anakinknight','leia_princess']:
   row=e.read(e.OUT/'models'/f'{key}.json');self.assertFalse(row['humanoid']);self.assertGreater(row['proof']['maxVertexDisplacement'],.01);self.assertLess(row['proof']['maxWeightedReplayError'],5e-5);packed=(e.OUT/row['matrices']['file']).read_bytes();self.assertEqual(e.sha(packed),row['matrices']['sha256']);raw=gzip.decompress(packed);self.assertEqual(e.sha(raw),row['matrices']['rawSha256']);self.assertTrue(e.np.isfinite(e.np.frombuffer(raw,dtype='<f4')).all());proof=e.read(e.OUT/'proofs'/f'{key}-evaluation.json');self.assertEqual(len(proof['heldOut']),3);self.assertTrue(all(p['maxError']<5e-5 for p in proof['heldOut']));self.assertTrue(all(s['scalars']>0 for s in row['nativeScalarProof']))
 def test_fresh_offgrid_native_scalar_and_weighted_original_geometry_replay(self):
  from roster_room_animated_idles_source import stream_channels,scalar_sample,f
  cpu=e.FullSourceCPU();pipeline=e.NativePipeline();names=e.read(ROOT/'work/roster-room-source-evidence/binding-names.json')
  for key in ['anakinknight','leia_princess']:
   s,b,prior=e.own_source(key);cert=e.certificate(s,dict(b,modelKey=key),prior);e.CONTEXT[key]={'absent':{r['pathCrc'] for r in cert['unboundAvatarSlots']}};e.old._basis=b;ptr,states=e.source.select_clip(s,prior);clip=ptr.read_typetree();_,doc,access=e.glb(ROOT/'assets/cantina/avatars'/f'{key}.glb');skins,_,_,rigid=e.source.source_skins(s,b);evaluate,_=e.skin.fixture(s,b,doc,access,e.old.mapping(s,b,doc),skins,rigid);cpu.reset_context();cpu.scalar_context(clip)
   for frame in e.read(e.WORK/'review-inputs'/f'{key}.json')['frames']:
    t=f(frame['sourceTime']);native=cpu.dense_sample(t);ported=scalar_sample(clip,stream_channels(clip),t);self.assertEqual(__import__('struct').pack('<'+'f'*len(native),*native),__import__('struct').pack('<'+'f'*len(ported),*ported));locals=e.skin.source_locals(s,clip,states,t,None,pipeline,names);vertices,error=evaluate(locals);self.assertLess(error,5e-5);self.assertTrue(e.np.isfinite(vertices).all())
if __name__=='__main__':unittest.main()
