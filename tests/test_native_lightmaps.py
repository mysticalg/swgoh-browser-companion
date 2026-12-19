import json,struct,sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from extract_cantina_assets import native_lightmap_uvs


class NativeLightmaps(unittest.TestCase):
 def test_animated_patron_props_keep_atlas_coordinates_and_rig(self):
  root=Path(__file__).resolve().parents[1]/'assets/cantina/patrons';count=0
  for path in root.glob('*.glb'):
   data=path.read_bytes();size=struct.unpack_from('<I',data,12)[0];gltf=json.loads(data[20:20+size])
   for node in gltf['nodes']:
    if 'nativeLightmap' not in node.get('extras',{}):continue
    count+=1;self.assertIn('skin',node)
    for primitive in gltf['meshes'][node['mesh']]['primitives']:
     self.assertIn('TEXCOORD_1',primitive['attributes']);self.assertIn('JOINTS_0',primitive['attributes'])
  self.assertEqual(count,2)

 def test_native_atlas_transform_flips_the_final_uv_once(self):
  source=np.array([[0.,0.],[1.,1.],[.5,.25]],dtype=np.float32);before=source.copy()
  np.testing.assert_allclose(native_lightmap_uvs(source,[.1,.2,.3,.4]),[[.3,.6],[.4,.4],[.35,.55]],atol=1e-6)
  np.testing.assert_array_equal(source,before)

 def test_room_keeps_custom_bindings_secondary_uvs_and_clamped_atlas(self):
  path=Path(__file__).resolve().parents[1]/'assets/cantina/cantina.glb';data=path.read_bytes();size=struct.unpack_from('<I',data,12)[0];gltf=json.loads(data[20:20+size])
  rows=[node for node in gltf['nodes'] if 'nativeLightmap' in node.get('extras',{})]
  self.assertEqual(len(rows),98)
  for node in rows:
   record=node['extras']['nativeLightmap'];self.assertEqual(record['source'],'LightmapParameters');self.assertTrue(record['uvTransformBaked'])
   texture=gltf['textures'][record['index']];sampler=gltf['samplers'][texture['sampler']]
   self.assertEqual((sampler['wrapS'],sampler['wrapT']),(33071,33071))
   for primitive in gltf['meshes'][node['mesh']]['primitives']:
    attributes=primitive['attributes'];self.assertIn('TEXCOORD_1',attributes)
    self.assertEqual(gltf['accessors'][attributes['POSITION']]['count'],gltf['accessors'][attributes['TEXCOORD_1']]['count'])
    self.assertIn('pass',gltf['materials'][primitive['material']]['extras']['nativeMaterial'])

if __name__=='__main__':unittest.main()
