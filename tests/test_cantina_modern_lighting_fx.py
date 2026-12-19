import unittest,json,hashlib,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class NativeFxEvidence(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.c=json.loads((ROOT/'assets/cantina-modern-lighting-fx/catalogue.json').read_bytes())
 def test_original_sources_and_scoped_attachment_negative(self):
  c=self.c
  for r in c['sourceFiles']+c['sceneInventory']+[c['homeRig']]:self.assertEqual(hashlib.sha256(Path(r['path']).read_bytes()).hexdigest(),r['sha256'])
  self.assertEqual(c['postprocessingFinding']['attachedBloomBlurToneMapGrade'],[]);self.assertEqual(c['postprocessingFinding']['renderTexturesInInspectedScenes'],0)
  camera=next(r for r in c['homeRig']['components'] if r['type']=='Camera');self.assertEqual(camera['data']['m_TargetTexture']['m_PathID'],'0');self.assertFalse(camera['data']['m_HDR'])
  self.assertEqual(c['qualitySettings']['profiles'],[{'name':'Fastest','softParticles':False}]);self.assertEqual(c['qualitySettings']['currentQualityAuthored'],0)
  meta=Path(c['renderStateEnums']['sourcePath']).read_bytes();self.assertEqual(hashlib.sha256(meta).hexdigest(),c['renderStateEnums']['sourceSha256'])
  for e in c['renderStateEnums']['enums']:
   for r in e['values']:self.assertEqual(meta[r['metadataByteOffset']:r['metadataByteOffset']+1].hex(),r['byteHex'])
  mask=next(e for e in c['renderStateEnums']['enums'] if e['type']['name']=='ColorWriteMask');values={r['name']:r['value'] for r in mask['values']};self.assertEqual(values['Red']|values['Green']|values['Blue'],14);self.assertEqual(values['Alpha'],1)
 def test_original_pass_variant_material_state_and_visibility(self):
  import UnityPy
  c=self.c;env=UnityPy.load('C:/Program Files/EA Games/SWGoH/SWGoH_Data/sharedassets2.assets');objects={o.path_id:o for o in env.objects if o.assets_file.name=='sharedassets2.assets'}
  for m in c['materials']:self.assertEqual(hashlib.sha256(objects[int(m['id'].split(':')[1])].get_raw_data()).hexdigest(),m['nativeSerializedSha256'])
  self.assertTrue(all(d['authoredVisible'] and not d['staticBatched'] for d in c['renderers']));self.assertTrue(all(not m['attributes'].get('color') for m in c['meshes']))
  p=c['shader']['pass'];vs=[v for platform in p['progVertex']['m_PlayerSubPrograms'] for v in platform];ps=[v for platform in p['progFragment']['m_PlayerSubPrograms'] for v in platform];self.assertEqual([(v['m_BlobIndex'],v['m_KeywordIndices']) for v in vs],[(2,[]),(3,[4])]);self.assertEqual([(v['m_BlobIndex'],v['m_KeywordIndices']) for v in ps],[(6,[]),(7,[4])]);self.assertEqual(p['m_State']['rtBlend0']['colMask']['val'],14)
  original=next(o for o in UnityPy.load('C:/Program Files/EA Games/SWGoH/SWGoH_Data/resources.assets').objects if o.assets_file.name=='resources.assets' and o.path_id==824)
  self.assertEqual(hashlib.sha256(original.get_raw_data()).hexdigest(),c['shader']['serializedSha256'])
  from UnityPy.helpers import CompressionHelper
  shader=original.read();raw=CompressionHelper.decompress_lz4(bytes(shader.compressedBlob),shader.decompressedLengths[0][0]);self.assertEqual(hashlib.sha256(raw).hexdigest(),c['shader']['decompressedBlobSha256'])
  for r in c['shader']['programs']:
   self.assertEqual(hashlib.sha256(raw[r['offset']:r['offset']+r['bytes']]).hexdigest(),r['dxbcSha256']);self.assertEqual(hashlib.sha256((ROOT/r['assembly']).read_bytes()).hexdigest(),r['assemblySha256'])
 def test_original_gradient_pixels_sampler_and_node_chain(self):
  import UnityPy
  from PIL import Image
  c=self.c;t=c['texture'];o=next(o for o in UnityPy.load('C:/Program Files/EA Games/SWGoH/SWGoH_Data/sharedassets2.assets').objects if o.assets_file.name=='sharedassets2.assets' and o.path_id==278);a=o.read().image.convert('RGBA');b=Image.open(ROOT/t['packagePath']).convert('RGBA');self.assertEqual(a.tobytes(),b.tobytes());self.assertEqual(hashlib.sha256(b.tobytes()).hexdigest(),t['rgbaSha256']);self.assertEqual(t['metadata']['m_TextureSettings']['m_WrapU'],1);self.assertEqual(t['metadata']['m_TextureSettings']['m_WrapV'],0)
  self.assertEqual([h['nodes'][0]['id'] for h in c['hierarchies']],['283','823']);self.assertTrue(all(not any(x.get('script','').lower().find('anim')>=0 for n in h['nodes'] for x in n['components']) for h in c['hierarchies']))
if __name__=='__main__':unittest.main()
