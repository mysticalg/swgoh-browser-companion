"""Read-only native source scalar comparison, not fixture-generated numbers."""
import sys,os,json,struct,unittest,hashlib,math
sys.dont_write_bytecode=True
for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[name]='1'
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from ship_hangar_source import load_bundle,DEFAULT_CACHE,WORK,dump
from extract_cantina_assets import transform_maps,mesh_arrays
import numpy as np

class NativeShipProof(unittest.TestCase):
 def test_scalar_original_prefab_transform_replay(self):
  report=[]
  for key in ['tiefighter','xwing','mfalcon','imperialshuttle','executor','negotiator']:
   r=json.loads((ROOT/f'assets/ship-hangar/models/{key}.json').read_text());raw=(ROOT/'assets/ship-hangar'/r['file']).read_bytes();n=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+n]);binary=28+n
   env,path,file=load_bundle(DEFAULT_CACHE,r['bundle']);self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),r['bundleSha256']);objects=[o for o in env.objects if o.assets_file.name==file];gos,trs,bygo,world,active=transform_maps(objects,activate_roots=True)
   root=next(t for t in trs.values() if not t.m_Father.m_PathID and gos[t.m_GameObject.m_PathID].m_Name==r['prefab']);inverse=np.linalg.inv(world(root.object_reader.path_id));max_error=0;count=0
   for node in doc['nodes']:
    source=next(s for s in r['sourceMeshes'] if s['name']==node['name']);go=gos[int(source['gameObjectId'])];renderer=next(p.read() for p in go.m_Components if type(p.read()).__name__=='MeshRenderer');mf=next(p.read() for p in go.m_Components if type(p.read()).__name__=='MeshFilter');mesh=mf.m_Mesh.read();self.assertEqual(hashlib.sha256(mesh.object_reader.get_raw_data()).hexdigest(),source['meshSha256']);self.assertEqual(source['boneIds'],[])
    positions,normals,uvs,indices,handler=mesh_arrays(mesh);relative=inverse@world(bygo[int(source['gameObjectId'])].object_reader.path_id)
    a=doc['accessors'][doc['meshes'][node['mesh']]['primitives'][0]['attributes']['POSITION']];v=doc['bufferViews'][a['bufferView']];actual=np.frombuffer(raw,dtype='<f4',count=a['count']*3,offset=binary+v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3)
    # Independent scalar dot/translation, f32 storage then exactly one Fz.
    for j,p in enumerate(positions):
     expected=[float(np.float32(sum(float(relative[row,col])*float(p[col]) for col in range(3))+float(relative[row,3])))*(1 if row<2 else -1) for row in range(3)]
     error=max(abs(float(actual[j,k])-expected[k]) for k in range(3));max_error=max(max_error,error);self.assertLessEqual(error,2e-6);count+=1
    normal_accessor=doc['accessors'][doc['meshes'][node['mesh']]['primitives'][0]['attributes']['NORMAL']];normal_view=doc['bufferViews'][normal_accessor['bufferView']];actual_normals=np.frombuffer(raw,dtype='<f4',count=normal_accessor['count']*3,offset=binary+normal_view.get('byteOffset',0)).reshape(-1,3);normal_matrix=np.linalg.inv(relative[:3,:3]).T
    expected_normals=(normal_matrix@normals.T).T.astype(np.float32);expected_normals[:,2]*=-1;self.assertTrue(np.allclose(expected_normals,actual_normals,atol=1e-6,rtol=0))
    # UV numbers are original Unity values, not a second reflection/normalization.
    uv=doc['accessors'][doc['meshes'][node['mesh']]['primitives'][0]['attributes']['TEXCOORD_0']];uvv=doc['bufferViews'][uv['bufferView']];actual_uv=np.frombuffer(raw,dtype='<f4',count=uv['count']*2,offset=binary+uvv.get('byteOffset',0)).reshape(-1,2);self.assertTrue(np.array_equal(uvs,actual_uv))
   report.append(dict(prefab=r['prefab'],modelSha256=r['sha256'],sourceBundleSha256=r['bundleSha256'],vertices=count,maxAbsPositionError=max_error,rig='Original rigid MeshRenderers; no Human/skin substitution',formula='f32(inv(prefabRootWorld)*sourceRendererWorld*sourceMeshPosition); Fz once'))
  dump(WORK/'native-scalar-proof.json',dict(cases=report,helperSha256=hashlib.sha256((ROOT/'tools/extract_cantina_assets.py').read_bytes()).hexdigest(),note='Scalar source transform/reference-pose replay; not native Animator/docking dynamics'))
 def test_all_cached_sources_and_no_human_height_recipe(self):
  c=json.loads((ROOT/'assets/ship-hangar/catalogue.json').read_text());self.assertEqual(len(c['models']),83)
  for r in c['models'].values():
   self.assertEqual(r['originalSourceUnitScale'],1);self.assertEqual(r['pose'],'original-prefab-reference-static');self.assertTrue(all(math.isfinite(x) for x in r['bounds']['min']+r['bounds']['max']))
   receipt=json.loads((ROOT/f"assets/ship-hangar/models/{r['key']}.json").read_text());self.assertTrue(all(not s['boneIds'] for s in receipt['sourceMeshes']))
if __name__=='__main__':unittest.main()
