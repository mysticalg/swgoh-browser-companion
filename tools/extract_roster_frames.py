"""Extract native NGUI roster frames from the user's installed Unity cache.

Source bundles are read-only. No image generation or network access is used.
"""
import hashlib,json
from pathlib import Path
import UnityPy
from PIL import Image,ImageOps

cache=Path.home()/'AppData/LocalLow/Unity/Electronic Arts_SWGoH/shared_uicontainer'
source=max(cache.rglob('__data'),key=lambda path:path.stat().st_mtime)
env=UnityPy.load(str(source));objects={obj.path_id:obj for obj in env.objects}
atlas=next(obj.read_typetree() for obj in env.objects if obj.type.name=='MonoBehaviour' and obj.read_typetree().get('m_Name')=='unit_atlas')
material=objects[atlas['material']['m_PathID']].read_typetree()
texture_ref=next(value['m_Texture'] for name,value in material['m_SavedProperties']['m_TexEnvs'] if name=='_MainTex')
texture=objects[texture_ref['m_PathID']].read().image
output=Path(__file__).resolve().parents[1]/'assets/roster-frames';output.mkdir(exist_ok=True)
names={'level_label_bg','icon_relic_badge_LS','icon_relic_badge_DS','icon_relic_badge','rarity_star','rarity_star_empty'}
names.update('TierHighlight'+str(tier) for tier in range(1,13))
names.update('TierHighlight13_'+suffix for suffix in ('background','light','dark','neutral'))
manifest={}
for sprite in atlas['mSprites']:
 name=sprite['name']
 if name not in names:continue
 x,y,w,h=(sprite[key] for key in ('x','y','width','height'))
 image=texture.crop((x,y,x+w,y+h))
 if sprite.get('mirrorHorizontal'):
  combined=Image.new('RGBA',(w*2,h));combined.paste(image,(0,0));combined.paste(ImageOps.mirror(image),(w,0));image=combined
 if sprite.get('mirrorVertical'):
  combined=Image.new('RGBA',(image.width,image.height*2));combined.paste(image,(0,0));combined.paste(ImageOps.flip(image),(0,image.height));image=combined
 path=output/(name+'.webp');image.save(path,lossless=True)
 manifest[name]=dict(width=image.width,height=image.height,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
(output/'manifest.json').write_text(json.dumps(dict(sourceBundle='shared_uicontainer',sourceSha256=hashlib.sha256(source.read_bytes()).hexdigest(),atlas='unit_atlas',assets=manifest),indent=2),encoding='utf8')
print(json.dumps(dict(extracted=len(manifest),output=str(output))))
