"""Original serialized inputs, not a GLB-to-itself geometry check."""
import sys,json,unittest
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from ship_hangar_tie_silencer_source import *
from export_roster_room_source_evidence import glb,node_worlds

class SourceTests(unittest.TestCase):
 def test_exact_native_definition(self):
  actual=definitions();saved=json.loads((OUT/'source/unitdef.json').read_bytes())
  self.assertEqual(actual,saved)
  self.assertEqual(actual['definition'],dict(id='TIESILENCER',type=2,unitPrefab=PREFAB,nameKey='UNIT_TIESILENCER_NAME'))
  self.assertEqual(len(actual['records']),7)
 def test_original_geometry_and_hierarchy(self):
  cap=json.loads((OUT/'capability.json').read_bytes());proof=json.loads((OUT/'source/prefab.json').read_bytes());env,path,file=load_bundle(DEFAULT_CACHE,'tie_silencer_pre')
  self.assertEqual(sha(path.read_bytes()),BUNDLE_SHA)
  self.assertEqual(dict(env.container.items())[proof['container']].path_id,int(proof['containerRootGameObjectId']))
  objects={o.path_id:o for o in env.objects if o.assets_file.name==file}
  gos,trs,bygo,world,active=transform_maps(list(objects.values()),activate_roots=True)
  raw,doc,access=glb(OUT/cap['model']['file']);parents,dworld=node_worlds(doc)
  self.assertEqual(len(doc['nodes']),18);self.assertEqual(sha(raw),cap['model']['sha256'])
  root=int(proof['rootTransformId']);inv=np.linalg.inv(world(root));F=REFLECTION;errors=[]
  for h,node in zip(proof['hierarchy'],doc['nodes']):
   t=trs[int(h['transformId'])];expected=np.eye(4) if t.object_reader.path_id==root else F@local_matrix(t)@F
   np.testing.assert_array_equal(np.array(node['matrix']).reshape(4,4,order='F'),expected)
  for r in proof['renderers']:
   go=objects[int(r['rendererId'])].read().m_GameObject.read();mf=next(c.read() for c in go.m_Components if c.read().__class__.__name__=='MeshFilter');m=mf.m_Mesh.read();self.assertEqual(sha(m.object_reader.get_raw_data()),r['meshSha256']);pos,norm,uv,tri,_=mesh_arrays(m);node=doc['nodes'][r['displayNodeIndex']];p=doc['meshes'][node['mesh']]['primitives'][0]
   out=access(p['attributes']['POSITION']);n=access(p['attributes']['NORMAL']);u=access(p['attributes']['TEXCOORD_0']);expected=pos.copy();expected[:,2]*=-1;nn=norm.copy();nn[:,2]*=-1
   np.testing.assert_array_equal(out,expected);np.testing.assert_array_equal(n,nn);np.testing.assert_array_equal(u,uv)
   np.testing.assert_array_equal(access(p['indices']).reshape(-1),tri[0].reshape(-1,3)[:,[0,2,1]].reshape(-1))
   relative=inv@world(int(r['transformId']));native=(F@relative@np.column_stack([pos,np.ones(len(pos))]).T).T[:,:3];display=(dworld(r['displayNodeIndex'])@np.column_stack([out,np.ones(len(out))]).T).T[:,:3]
   error=float(np.max(np.abs(native-display)));self.assertLess(error,2e-6)
   normalNative=(np.linalg.inv((F@relative)[:3,:3]).T@norm.T).T;normalOut=(np.linalg.inv(dworld(r['displayNodeIndex'])[:3,:3]).T@n.T).T
   normalNative/=np.linalg.norm(normalNative,axis=1)[:,None];normalOut/=np.linalg.norm(normalOut,axis=1)[:,None];ne=float(np.max(np.abs(normalNative-normalOut)));self.assertLess(ne,2e-6)
   np.testing.assert_allclose(display*2.5,native*2.5,atol=5e-6)
   errors.append(dict(name=r['name'],vertices=len(pos),maxWorldPositionError=error,maxWorldNormalError=ne,localPositionsNormalsUvExact=True,windingReflectedExactlyOnce=True,uniformStageScale=2.5))
  self.assertEqual(sum(r['vertices'] for r in errors),2648)
  dump(WORK/'numeric-proof.json',dict(sourceBundleSha256=BUNDLE_SHA,modelSha256=sha(raw),nodes=18,renderers=errors))
 def test_shader_textures_alias_and_pins(self):
  c=json.loads((OUT/'capability.json').read_bytes());p=json.loads((OUT/'source/prefab.json').read_bytes())
  self.assertEqual(p['aliasAudit']['oldPrefabs'],83);self.assertEqual(p['aliasAudit']['sameOriginalHullMeshPrefabs'],[])
  self.assertTrue(p['shaderReuse']['wholeSerializedShaderEqual']);self.assertEqual(p['shaderReuse']['serializedSha256'],'05931039c79d81e64be518de90327fa2d86d49951986fc1a8bd4b6b235ff4448')
  for a in c['ownedAssets']:self.assertEqual(sha((OUT/a['file']).read_bytes()),a['sha256'])
  for a in c['sharedBaseTextures']:self.assertEqual(pin('assets/ship-hangar/'+a['file'],True)['gitBlobSha256'],a['sha256'])
  self.assertEqual(len(c['sharedBaseTextures']),4);self.assertEqual(len(c['ownedAssets']),3)
  self.assertEqual(len(p['omittedOptionalEffects']),2)
  self.assertEqual(len(p['aliasAudit']['pinnedReceipts']),83)
  deps=json.loads((OUT/'source/dependencies.json').read_bytes())
  for source in deps['files']:self.assertEqual(sha(Path(source['path']).read_bytes()),source['sha256'])
  cabs={name for source in deps['files'] for name in source['assetFiles']}
  for r in deps['renderers']:
   self.assertIn(r['meshAssetFile'],cabs)
   for m in r['materials']:self.assertIn(m['assetFile'],cabs);self.assertIn(m['shaderAssetFile'],cabs)

if __name__=='__main__':unittest.main()
