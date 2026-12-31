"""Extract exact current native event-card textures from the local Unity cache.

uv run --offline --python 3.12 --with UnityPy==1.25.4 python -B tools/build_cantina_event_art.py dashboard.json
Inputs are read only. Only assets/cantina-event-art is written, with source hashes.
"""
import argparse,hashlib,json,re,struct,sys
from pathlib import Path
import UnityPy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'helper'))
from protocol import decode,first,text

def sha(raw):return hashlib.sha256(raw).hexdigest()

def cached_bundle(cache,versions,name):
 version=versions.get(name)
 if type(version) is not int:raise ValueError('Native asset version is unavailable: '+name)
 revision=struct.pack('<II',version>>32,version&0xffffffff).hex()+'0'*16
 return cache/name/revision/'__data'

def event_card_frame(cache,versions):
 """Use the authored UI quad/UV, never the compressed raster's aspect ratio."""
 bundle=cached_bundle(cache,versions,'ui_eventlistiem');env=UnityPy.load(str(bundle))
 objects={o.path_id:o for o in env.objects}
 scripts={i:o.read_typetree()['m_ClassName'] for i,o in objects.items() if o.type.name=='MonoScript'}
 def component(o,name):
  if o.type.name!='MonoBehaviour':return None
  tree=o.read_typetree()
  return tree if scripts.get(tree.get('m_Script',{}).get('m_PathID'))==name else None
 cards=[(o,t) for o in objects.values() if (t:=component(o,'EventListItem')) is not None]
 if len(cards)!=1:raise ValueError('Native event-card presenter is ambiguous')
 presenter,card=cards[0];pointer=card['_eventBackgroundTexture']
 if pointer['m_FileID']!=0:raise ValueError('Native event artwork moved outside its prefab')
 reader=objects[pointer['m_PathID']];widget=component(reader,'UITexture')
 full=dict(x=0.,y=0.,width=1.,height=1.)
 if (not widget or widget['mWidth']!=360 or widget['mHeight']!=504 or widget['mRect']!=full
     or widget['keepAspectRatio']!=0 or widget['mFixedAspect']!=0 or widget['mFlip']!=0):
  raise ValueError('Native event-card geometry changed; review the authored frame')
 targets={a['target']['m_PathID'] for k in ('leftAnchor','rightAnchor','bottomAnchor','topAnchor') for a in [widget[k]] if a['target']['m_FileID']==0 and a['absolute']==0}
 if len(targets)!=1 or any(widget[k]['relative']!=v for k,v in [('leftAnchor',0.),('rightAnchor',1.),('bottomAnchor',0.),('topAnchor',1.)]):
  raise ValueError('Native event-card anchors changed')
 target=objects[targets.pop()].read_typetree();go=objects[target['m_GameObject']['m_PathID']].read_typetree()
 frames=[objects[c['component']['m_PathID']].read_typetree() for c in go['m_Component'] if objects[c['component']['m_PathID']].type.name=='MonoBehaviour']
 if len(frames)!=1 or (frames[0].get('mWidth'),frames[0].get('mHeight'))!=(360,504) or target['m_LocalScale']!=dict(x=1.,y=1.,z=1.):
  raise ValueError('Native event-card anchor frame changed')
 return dict(width=360,height=504,uvRect=full,mapping='full-uv-to-authored-widget',
  sourceBundle=bundle.relative_to(cache).as_posix(),sourceSha256=sha(bundle.read_bytes()),
  presenterPathId=str(presenter.path_id),presenterField='_eventBackgroundTexture',
  widgetPathId=str(reader.path_id),widgetSha256=sha(reader.get_raw_data()),
  keepAspectRatio=0,fixedAspect=False)

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('dashboard',type=Path,nargs='?')
 parser.add_argument('--cache',type=Path,default=Path('C:/Users/drhoo/AppData/LocalLow/Unity/Electronic Arts_SWGoH'))
 parser.add_argument('--manifest',type=Path,default=Path('C:/Users/drhoo/AppData/Local/Temp/Electronic Arts/SWGoH/manifest.data'))
 parser.add_argument('--add-missing',action='store_true',help='Keep existing verified assets and add only previously unexported image keys')
 parser.add_argument('--layout-only',action='store_true',help='Refresh native UI frame metadata without changing any existing image bytes')
 args=parser.parse_args();manifest=args.manifest.read_bytes();versions={}
 for raw in decode(manifest).get(2,[]):
  row=decode(raw);versions[text(row,1)]=first(row,2)
 frame=event_card_frame(args.cache,versions)
 if args.dashboard is None and not args.layout_only:parser.error('A dashboard is required unless --layout-only is selected')
 out=ROOT/'assets/cantina-event-art';out.mkdir(exist_ok=True);records={}
 if (args.add_missing or args.layout_only) and (out/'catalogue.json').is_file():records=json.loads((out/'catalogue.json').read_text(encoding='utf8')).get('textures',{})
 if args.layout_only:textures=set(records)
 else:
  dashboard=json.loads(args.dashboard.read_text(encoding='utf8'))
  textures={e.get('image') for a in dashboard['accounts'] for e in a.get('events',[]) if e.get('image')}
 original=set(records)
 for key in sorted(textures):
  if (args.add_missing or args.layout_only) and key in records:continue
  if not re.fullmatch(r'tex\.[A-Za-z0-9_]+',key):continue
  name=key.removeprefix('tex.');version=versions.get(name)
  if version is None:
   names=[candidate for candidate in versions if candidate.casefold()==name.casefold()]
   if len(names)==1:name=names[0];version=versions[name]
  if type(version) is not int:continue
  revision=struct.pack('<II',version>>32,version&0xffffffff).hex()+'0'*16
  bundle=args.cache/name/revision/'__data'
  if not bundle.is_file():continue
  env=UnityPy.load(str(bundle))
  candidates=[o.read() for o in env.objects if o.type.name=='Texture2D' and (o.peek_name() or '').casefold()==key.casefold()]
  if len(candidates)!=1:continue
  texture=candidates[0];image=texture.image;target=out/(name+'.webp');image.save(target,'WEBP',quality=94)
  records[key]=dict(file=target.name,width=image.width,height=image.height,sourceTexture=texture.m_Name,sourceBundle=f'{name}/{revision}/__data',sourceSha256=sha(bundle.read_bytes()),sha256=sha(target.read_bytes()))
 for row in records.values():row['displayFrame']='eventCard'
 (out/'catalogue.json').write_text(json.dumps(dict(schema=1,source='Exact native textures with separately sourced logical UI frame geometry',manifestSha256=sha(manifest),frames=dict(eventCard=frame),textures=records),sort_keys=True,separators=(',',':')),encoding='utf8')
 print(json.dumps(dict(requested=len(textures),exported=len(records),added=len(set(records)-original),missing=sorted(textures-set(records)))))

if __name__=='__main__':main()
