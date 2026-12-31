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

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('dashboard',type=Path)
 parser.add_argument('--cache',type=Path,default=Path('C:/Users/drhoo/AppData/LocalLow/Unity/Electronic Arts_SWGoH'))
 parser.add_argument('--manifest',type=Path,default=Path('C:/Users/drhoo/AppData/Local/Temp/Electronic Arts/SWGoH/manifest.data'))
 parser.add_argument('--add-missing',action='store_true',help='Keep existing verified assets and add only previously unexported image keys')
 args=parser.parse_args();manifest=args.manifest.read_bytes();versions={}
 for raw in decode(manifest).get(2,[]):
  row=decode(raw);versions[text(row,1)]=first(row,2)
 dashboard=json.loads(args.dashboard.read_text(encoding='utf8'))
 textures={e.get('image') for a in dashboard['accounts'] for e in a.get('events',[]) if e.get('image')}
 out=ROOT/'assets/cantina-event-art';out.mkdir(exist_ok=True);records={}
 if args.add_missing and (out/'catalogue.json').is_file():records=json.loads((out/'catalogue.json').read_text(encoding='utf8')).get('textures',{})
 original=set(records)
 for key in sorted(textures):
  if args.add_missing and key in records:continue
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
 (out/'catalogue.json').write_text(json.dumps(dict(schema=1,source='Exact textures from the installed game cache and current native event image keys',manifestSha256=sha(manifest),textures=records),sort_keys=True,separators=(',',':')),encoding='utf8')
 print(json.dumps(dict(requested=len(textures),exported=len(records),added=len(set(records)-original),missing=sorted(textures-set(records)))))

if __name__=='__main__':main()
