"""Map public portrait definitions to exact cached game textures, without network."""
import argparse,hashlib,json
from pathlib import Path
import UnityPy
p=argparse.ArgumentParser();p.add_argument('definitions',type=Path);p.add_argument('cache',type=Path);a=p.parse_args()
raw=a.definitions.read_bytes();data=json.loads(raw)
root=Path(__file__).resolve().parents[1];out=root/'assets/player-portraits';out.mkdir(exist_ok=True)
definitions={};textures={}
for row in data['data']:
 texture=row['icon'];available=False
 if not texture or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-' for c in texture):continue
 if texture not in textures:
  target=out/(texture+'.webp')
  if not target.exists():
   bundles=sorted((a.cache/texture.removeprefix('tex.')).glob('*/__data'),key=lambda x:x.stat().st_mtime,reverse=True)
   for bundle in bundles:
    try:
     env=UnityPy.load(str(bundle))
     # Never choose a mask or another texture just because its dimensions fit.
     tex=next((r.read() for r in env.objects if r.type.name=='Texture2D' and r.read().m_Name==texture),None)
     if tex is not None:tex.image.save(target,'WEBP',quality=90);break
    except (ValueError,EOFError,OSError):continue
  textures[texture]=target.exists()
 available=textures[texture]
 definitions[row['id']]=dict(texture=texture,available=available)
(out/'catalogue.json').write_text(json.dumps(dict(version=data.get('version'),source='https://github.com/swgoh-utils/gamedata/blob/main/playerPortrait.json',sourceSha256=hashlib.sha256(raw).hexdigest(),definitions=definitions),sort_keys=True,separators=(',',':')),encoding='utf8')
print(json.dumps(dict(definitions=len(definitions),available=sum(r['available'] for r in definitions.values()),missing=sum(not r['available'] for r in definitions.values()))))
