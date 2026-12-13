"""Recover the ninth referenced NGUI sprite without changing the pinned base package."""
import hashlib
import io
import json
from pathlib import Path
import UnityPy

ROOT=Path(__file__).resolve().parents[1]
PACKAGE=ROOT/'assets/quest-toast-native'
ATLAS=-3876598707914989183
SPRITE='progress_bar_progress'

def extract():
    manifest=json.loads((PACKAGE/'manifest.json').read_text())
    variants=[];png=None
    for source in [s for s in manifest['sources'] if s['id'].startswith('shared_uicontainer/')]:
        path=Path(source['path'])
        if hashlib.sha256(path.read_bytes()).hexdigest()!=source['sha256']:
            raise ValueError('Pinned UI source changed')
        objects={o.path_id:o for o in UnityPy.load(str(path)).objects}
        atlas=objects[ATLAS].read_typetree()
        sprite=next(s for s in atlas['mSprites'] if s['name']==SPRITE)
        material_id=atlas['material']['m_PathID']
        slots=objects[material_id].read_typetree()['m_SavedProperties']['m_TexEnvs']
        texture_id=next(v['m_Texture']['m_PathID'] for k,v in slots if k=='_MainTex')
        image=objects[texture_id].read().image.convert('RGBA')
        x,y,w,h=[sprite[k] for k in ('x','y','width','height')]
        if not (0<=x<x+w<=image.width and 0<=y<y+h<=image.height):
            raise ValueError('Invalid native sprite bounds')
        crop=image.crop((x,y,x+w,y+h))
        buffer=io.BytesIO();crop.save(buffer,'PNG')
        png=png or buffer.getvalue()
        variants.append({'source':source,'atlasPathId':str(ATLAS),'materialPathId':str(material_id),
            'texturePathId':str(texture_id),'textureSize':list(image.size),'rect':[x,y,w,h],
            'spriteMetadata':sprite,'cropRgbaSha256':hashlib.sha256(crop.tobytes()).hexdigest()})
    if len(variants)!=2 or variants[0]['spriteMetadata']!=variants[1]['spriteMetadata'] or variants[0]['cropRgbaSha256']!=variants[1]['cropRgbaSha256']:
        raise ValueError('Referenced sprite differs across pinned atlas revisions')
    prefab=json.loads((PACKAGE/'prefab.json').read_text())
    widgets=[{'pathId':o['pathId'],'data':o['data']} for o in prefab['objects'] if o.get('data',{}).get('mSpriteName')==SPRITE]
    if len(widgets)!=3:raise ValueError('Expected three native New Progress widget references')
    sm=variants[0]['spriteMetadata']
    return png,{'schema':1,'id':SPRITE,'path':SPRITE+'.png','sha256':hashlib.sha256(png).hexdigest(),
        'size':[sm['width'],sm['height']],
        'bordersLTRB':[sm[k] for k in ('borderLeft','borderRight','borderTop','borderBottom')],
        'paddingLTRB':[sm[k] for k in ('paddingLeft','paddingRight','paddingTop','paddingBottom')],
        'variants':variants,'widgets':widgets,
        'runtimeEvidence':'Original 362x22 depth5 widgets are serialized disabled. Custom New Progress enable/fill mixer is not established; this asset alone does not justify inventing its runtime transition.'}

if __name__=='__main__':
    png,metadata=extract();target=PACKAGE/'progress';target.mkdir(exist_ok=True)
    (target/(SPRITE+'.png')).write_bytes(png)
    (target/'manifest.json').write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'sprite':SPRITE,'size':metadata['size'],'variants':len(metadata['variants']),'nativeWidgets':len(metadata['widgets'])}))
