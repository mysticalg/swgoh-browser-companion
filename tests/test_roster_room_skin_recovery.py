import unittest,pathlib,json,gzip,struct,hashlib,sys
ROOT=pathlib.Path(__file__).resolve().parents[1];OUT=ROOT/'assets/roster-room-skin-recovery'
read=lambda p:json.loads(p.read_bytes());sha=lambda b:hashlib.sha256(b).hexdigest()
class SkinRecoveryTests(unittest.TestCase):
 def test_exact_35_scope_and_47_native_stream_receipts(self):
  sys.path.insert(0,str(ROOT/'tools'));from roster_room_skin_recovery_source import scope
  c=read(OUT/'catalogue.json');self.assertEqual(set(c['models']),set(scope()));self.assertEqual(c['coverage'],dict(requested=35,originalSkinsRecovered=35,meshes=47,cyclesReady=33,cyclesPending=2));count=0;multi=False
  for key,r in c['models'].items():
   blob=(OUT/r['skinReceiptFile']).read_bytes();self.assertEqual(sha(blob),r['skinReceiptSha256']);s=json.loads(blob);self.assertEqual(s['modelSha256'],r['modelSha256']);known={x['transformPathId'] for x in s['exportNodeBindings']}|{x['transformPathId'] for x in s['additionalSourceTransforms']}
   for m in s['sourceSkinInputs']:
    count+=1;p=(OUT/m['file']).read_bytes();self.assertEqual(sha(p),m['sha256']);raw=gzip.decompress(p);self.assertEqual(sha(raw),m['rawSha256']);n=m['vertices'];self.assertEqual(len(raw),n*28);j=[x[0] for x in struct.iter_unpack('<I',raw[n*24:])];self.assertEqual(sha(raw[n*24:]),m['indexReceipt']['sha256']);self.assertEqual(sha(b''.join(struct.pack('<fI',1.,i) for i in j)),m['nativeProof']['nativePairSha256']);self.assertEqual(sha(bytes([1])*n),m['nativeProof']['nativeCountsSha256']);self.assertTrue(m['nativeProof']['bitExact']);self.assertEqual(m['channels'][12]['dimension'],0);self.assertEqual(m['channels'][13]['format'],10);self.assertEqual(m['channels'][13]['dimension'],1);self.assertTrue(all(m['bones'][i]['transformPathId'] in known for i in set(j)));multi|=len(set(j))>1
   if r['status']=='source-cycle-ready':
    self.assertIn('proof',s);self.assertEqual(len(s['proof']['sourceGridSamples']),5);self.assertEqual(len(s['proof']['heldOut']),3)
    for sample in s['proof']['heldOut']:self.assertLess(sample['maxError'],5e-5)
    b=(OUT/r['file']).read_bytes();self.assertEqual(sha(b),r['sha256']);cycle=json.loads(b);self.assertGreater(cycle['proof']['maxVertexDisplacement'],1e-6);self.assertEqual(cycle['clipTreeSha256'],s['clipTreeSha256'])
   else:self.assertEqual(s['cycleStatus'],'pending');self.assertIn(key,['hondo_gl','mazkanata'])
  self.assertEqual(count,47);self.assertTrue(multi)
 def test_original_native_branch_all_47_meshes(self):
  sys.path.insert(0,str(ROOT/'tools'));from roster_room_skin_recovery_native import OriginalSingleWeightCPU,decode_single_index
  from roster_room_skin_recovery_source import own_source,scope,source
  cpu=OriginalSingleWeightCPU();n=0
  for key in scope():
   s,b,p=own_source(key)
   for o in s['objects']:
    if o.type.name!='SkinnedMeshRenderer':continue
    rr=o.read()
    if rr.m_GameObject.read().m_Name not in {r['name'] for r in b['renderers']}:continue
    if source.mesh_arrays(rr.m_Mesh.read())[-1].m_BoneWeights is not None:continue
    tree=rr.m_Mesh.read_typetree();result=cpu.decode(tree);self.assertTrue(result['bitExact']);self.assertIn('0x4cdba5',result['blocks']);self.assertIn('0x135d030',result['blocks']);self.assertTrue('0x135d0b5' in result['blocks'] or '0x135d13e' in result['blocks']);n+=1
  self.assertEqual(n,47)
 def test_decoder_rejects_other_layouts_and_bad_indices(self):
  sys.path.insert(0,str(ROOT/'tools'));from roster_room_skin_recovery_native import decode_single_index
  from roster_room_skin_recovery_source import own_source,source
  import copy
  s,b,p=own_source('000');ptr=next(o.read().m_Mesh for o in s['objects'] if o.type.name=='SkinnedMeshRenderer' and o.read().m_GameObject.read().m_Name=='trip_righthand_closed_mesh');t=ptr.read_typetree()
  bad=copy.deepcopy(t);bad['m_VertexData']['m_Channels'][12]['dimension']=1
  with self.assertRaises(ValueError):decode_single_index(bad)
  bad=copy.deepcopy(t);bad['m_VertexData']['m_Channels'][13]['format']=6
  with self.assertRaises(ValueError):decode_single_index(bad)
  bad=copy.deepcopy(t);j,w,streams,rec=decode_single_index(t);raw=bytearray(bad['m_VertexData']['m_DataSize']);struct.pack_into('<I',raw,rec['offset'],99999);bad['m_VertexData']['m_DataSize']=bytes(raw)
  with self.assertRaises(ValueError):decode_single_index(bad)
  bad=copy.deepcopy(t);bad['m_StreamData']['size']=4
  with self.assertRaises(ValueError):decode_single_index(bad)
 def test_original_serialized_bone_bounds_all_47(self):
  r=read(ROOT/'work/roster-room-skin-recovery/bone-aabb-proof.json');self.assertEqual(len(r['meshes']),47);self.assertLess(r['maxError'],2e-7)
  for mesh in r['meshes']:
   for bone in mesh['bones']:self.assertGreater(bone['vertices'],0);self.assertLess(bone['error'],2e-7)
if __name__=='__main__':unittest.main()
