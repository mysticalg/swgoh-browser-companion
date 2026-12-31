"""Native UI geometry, not raster aspect, defines the event artwork frame.

Read-only offline checks against retained game assets; never opens a session.
uv run --offline --python 3.12 --with UnityPy==1.25.4 python -B -m unittest discover -s tests -p test_cantina_event_art_native_frame.py
"""
import hashlib,json,unittest
from pathlib import Path

try:import UnityPy
except ImportError:UnityPy=None

ROOT=Path(__file__).resolve().parents[1]
CACHE=Path('C:/Users/drhoo/AppData/LocalLow/Unity/Electronic Arts_SWGoH')
CATALOGUE=json.loads((ROOT/'assets/cantina-event-art/catalogue.json').read_text())

class NativeEventFrameTests(unittest.TestCase):
 def test_every_image_keeps_its_verified_original_bytes_and_separate_ui_frame(self):
  frame=CATALOGUE['frames']['eventCard']
  self.assertEqual((frame['width'],frame['height']),(360,504))
  self.assertEqual(frame['uvRect'],dict(x=0,y=0,width=1,height=1))
  self.assertEqual(frame['mapping'],'full-uv-to-authored-widget')
  for texture,row in CATALOGUE['textures'].items():
   with self.subTest(texture=texture):
    self.assertEqual(row['displayFrame'],'eventCard')
    self.assertEqual(hashlib.sha256((ROOT/'assets/cantina-event-art'/row['file']).read_bytes()).hexdigest(),row['sha256'])
  expected={'tex.events_palpatine':(512,512),'tex.events_yoda':(512,512),
   'tex.events_jabbathehutt':(512,1024),'tex.events_rey_Legend':(512,512),'tex.events_milleniumfalcon':(512,512)}
  for key,size in expected.items():self.assertEqual(tuple(CATALOGUE['textures'][key][k] for k in ('width','height')),size)

 @unittest.skipUnless(UnityPy is not None and CACHE.is_dir(),'Requires retained native Unity assets and UnityPy')
 def test_original_event_presenter_binds_full_uv_texture_to_360_by_504_authored_frame(self):
  frame=CATALOGUE['frames']['eventCard'];bundle=CACHE/frame['sourceBundle']
  self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(),frame['sourceSha256'])
  objects={o.path_id:o for o in UnityPy.load(str(bundle)).objects}
  presenter=objects[int(frame['presenterPathId'])].read_typetree()
  widget_reader=objects[int(frame['widgetPathId'])];widget=widget_reader.read_typetree()
  self.assertEqual(presenter['_eventBackgroundTexture'],dict(m_FileID=0,m_PathID=widget_reader.path_id))
  self.assertEqual(hashlib.sha256(widget_reader.get_raw_data()).hexdigest(),frame['widgetSha256'])
  self.assertEqual((widget['mWidth'],widget['mHeight']),(360,504))
  self.assertEqual(widget['mRect'],dict(x=0,y=0,width=1,height=1))
  self.assertEqual((widget['keepAspectRatio'],widget['mFixedAspect'],widget['mFlip']),(0,0,0))
  targets={widget[k]['target']['m_PathID'] for k in ('leftAnchor','rightAnchor','bottomAnchor','topAnchor')}
  self.assertEqual(len(targets),1)
  transform=objects[targets.pop()].read_typetree()
  self.assertEqual(transform['m_LocalScale'],dict(x=1,y=1,z=1))
  go=objects[transform['m_GameObject']['m_PathID']].read_typetree()
  components=[objects[c['component']['m_PathID']].read_typetree() for c in go['m_Component'] if objects[c['component']['m_PathID']].type.name=='MonoBehaviour']
  self.assertEqual([(c.get('mWidth'),c.get('mHeight')) for c in components],[(360,504)])

if __name__=='__main__':unittest.main()
