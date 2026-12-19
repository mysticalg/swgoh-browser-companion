"""Narrow original HMP source/model/texture binding proof; installed sources read-only."""
import sys,unittest,json,struct,io
sys.dont_write_bytecode=True
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from ship_hangar_hmp_shader_source import load_bundle,DEFAULT_CACHE,sha,OUT
from extract_cantina_assets import transform_maps,mesh_arrays,as_vec
import numpy as np
class HmpOriginalSource(unittest.TestCase):
 def test_original_rigid_parts_materials_and_textures(self):
  source=json.loads((OUT/'source.json').read_text());env,path,file=load_bundle(DEFAULT_CACHE,'ship_hmp_droid_gunship_pre');self.assertEqual(sha(path.read_bytes()),source['bundleSha256']);objects=[o for o in env.objects if o.assets_file.name==file];gos,trs,bygo,world,active=transform_maps(objects,activate_roots=True);root=next(t for t in trs.values() if not t.m_Father.m_PathID and gos[t.m_GameObject.m_PathID].m_Name==source['model']['prefab']);inverse=np.linalg.inv(world(root.object_reader.path_id));raw=(ROOT/'assets/ship-hangar/models/hmp_droid_gunship.glb').read_bytes();self.assertEqual(sha(raw),source['model']['sha256']);n=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+n]);binary=28+n;tested=0
  def values(index,width):
   a=doc['accessors'][index];v=doc['bufferViews'][a['bufferView']];return np.frombuffer(raw,dtype='<f4',count=a['count']*width,offset=binary+v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,width)
  for node in doc['nodes']:
   go=next(g for g in gos.values() if g.m_Name==node['name']);components=[p.read() for p in go.m_Components];renderer=next(c for c in components if c.__class__.__name__=='MeshRenderer');mf=next(c for c in components if c.__class__.__name__=='MeshFilter');p,norm,uv,_,_=mesh_arrays(mf.m_Mesh.read());relative=inverse@world(bygo[go.object_reader.path_id].object_reader.path_id);primitive=doc['meshes'][node['mesh']]['primitives'][0];actual=values(primitive['attributes']['POSITION'],3)
   for i,point in enumerate(p):
    original=[float(np.float32(sum(float(relative[row,col])*float(point[col]) for col in range(3))+float(relative[row,3])))*(1 if row<2 else -1) for row in range(3)];self.assertTrue(np.allclose(original,actual[i],atol=2e-6,rtol=0));tested+=1
   self.assertTrue(np.array_equal(uv,values(primitive['attributes']['TEXCOORD_0'],2)));normal=(np.linalg.inv(relative[:3,:3]).T@norm.T).T.astype(np.float32);normal[:,2]*=-1;self.assertTrue(np.allclose(normal,values(primitive['attributes']['NORMAL'],3),atol=1e-6,rtol=0))
   mat=renderer.m_Materials[0].read();native=doc['materials'][primitive['material']]['extras']['nativeMaterial'];self.assertEqual(sha(mat.object_reader.get_raw_data()),native['serializedSha256']);self.assertEqual(sha(mat.m_Shader.read().object_reader.get_raw_data()),source['shader']['sha256'])
   for name,tex in mat.m_SavedProperties.m_TexEnvs:
    if not tex.m_Texture.m_PathID:continue
    texture=tex.m_Texture.read();meta=doc['textures'][native['textures'][name]['index']]['extras'];self.assertEqual(sha(texture.object_reader.get_raw_data()),meta['nativeSerializedSha256']);image=texture.image.convert('RGBA');out=io.BytesIO();image.save(out,format='PNG',optimize=True);self.assertEqual(sha(out.getvalue()),meta['pngSha256']);self.assertEqual(sha((ROOT/'assets/ship-hangar'/meta['file']).read_bytes()),meta['pngSha256'])
  self.assertEqual(tested,4814);self.assertEqual(len(doc['nodes']),2);self.assertEqual(doc['asset']['extras']['normalization'],None)
 def test_compiled_used_inputs_no_missing_color_or_uv1_dependency(self):
  s=json.loads((OUT/'source.json').read_text());self.assertEqual(s['stageCounts'],{'15':256,'17':256});self.assertEqual([p['index'] for p in s['selectedPrograms']],[162,194,586,618]);self.assertEqual(s['selectedPrograms'][0]['dxbcSha256'],s['selectedPrograms'][1]['dxbcSha256'])
  for program in s['selectedPrograms']:
   self.assertEqual(sha((OUT/program['binaryFile']).read_bytes()),program['dxbcSha256'])
  text=(OUT/s['selectedPrograms'][0]['file']).read_text();decl=[line.strip() for line in text.splitlines() if line.startswith('dcl_input ')];self.assertEqual(decl,['dcl_input v0.xyzw','dcl_input v2.xyz','dcl_input v3.xy'])
  for material in s['glbMetadata']['materials']:
   m=material['extras']['nativeMaterial'];self.assertEqual(m['colors']['_Tint2'][:3],[.5,.5,.5]);self.assertNotIn('_GREENCHANNEL2_NOTINT',m['keywords']);self.assertNotIn('_GREENCHANNEL2_TINT',m['keywords']);self.assertEqual(m['state']['rtBlend0']['srcBlend']['val'],5);self.assertEqual(m['state']['rtBlend0']['destBlend']['val'],10)
if __name__=='__main__':unittest.main()
