"""Compile only exact runtime fields; original full records remain hash-linked.

The default output is WORK/stage. --publish is deliberately separate so a frozen
four-model build cannot consume a half-written next source dataset.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import sys,json,hashlib,argparse,shutil,re
from pathlib import Path
import UnityPy
from extract_cantina_assets import DEFAULT_CACHE,bundle_data
import roster_room_native_weapons_source as source
ROOT=source.ROOT;CANONICAL=source.OUT;PUBLISHED=ROOT/'assets/roster-room-native-weapons-families';WORK=ROOT/'work/roster-room-native-weapons/families';STAGE=WORK/'stage'
source.OUT=STAGE;source.WORK=WORK
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(p,v):source.dump(p,v)
def compact_constant(v):
 if isinstance(v,dict) and v.get('minMaxState')==0:return {k:v[k] for k in ['minMaxState','scalar','minScalar','minColor','maxColor'] if k in v}
 return v
def component(c):
 out={k:c[k] for k in ('type','pathId','sha256')};t=c['tree'];kind=c['type']
 if kind=='ParticleSystem':
  tree={k:v for k,v in t.items() if not k.endswith('Module')}
  for k,v in t.items():
   if k.endswith('Module'):
    if k in ['InitialModule','EmissionModule','InheritVelocityModule']:tree[k]={a:compact_constant(b) for a,b in v.items()}
    else:tree[k]=v if k=='ColorModule' else {'enabled':v['enabled']}
  tree['startDelay']=compact_constant(tree['startDelay'])
  out['tree']=tree
 elif kind=='ParticleSystemRenderer':out['tree']={k:t[k] for k in ['m_Enabled','m_Materials','m_RenderMode','m_RenderAlignment','m_CameraVelocityScale','m_FreeformStretching','m_UseCustomVertexStreams','m_Pivot','m_Flip','m_VelocityScale','m_LengthScale','m_MinParticleSize','m_MaxParticleSize','m_SortingOrder','m_RotateWithStretchDirection','m_AllowRoll']}
 elif kind=='Animation':out['tree']=t
 elif kind=='MonoBehaviour':out['tree']=t if '_saberOnAnimation' in t else {k:v for k,v in t.items() if k in ['m_Enabled','m_Script']}
 else:out['tree']={k:v for k,v in t.items() if k in ['m_Enabled','m_Sprite','m_Materials','m_Mesh']}
 return out
def reference(r,shaders):
 out={k:v for k,v in r.items() if k!='tree' and k!='shader'};t=r['tree'];kind=r['type']
 if kind=='AnimationClip':out['tree']={k:t[k] for k in ['m_Name','m_Legacy','m_WrapMode','m_RotationCurves','m_CompressedRotationCurves','m_EulerCurves','m_PositionCurves','m_ScaleCurves','m_FloatCurves','m_PPtrCurves','m_Events','m_SampleRate']}
 elif kind=='Material':
  out['tree']={k:t[k] for k in ['m_Name','m_SavedProperties','m_ShaderKeywords','m_LightmapFlags','m_CustomRenderQueue'] if k in t};s=r['shader'];shaders.setdefault(s['sha256'],s);out['shader']={k:s[k] for k in ['sha256','name','assetFile','pathId']}
 elif kind=='Texture2D':out['tree']={k:t[k] for k in ['m_Name','m_Width','m_Height','m_TextureSettings','m_MipCount','m_ColorSpace','m_TextureFormat']}
 else:out['tree']=t
 return out
def source_layers(row):
 if all('nativeGameObjectLayer' in n and 'nativeGameObjectSha256' in n for fx in row['effects'] for n in fx['nodes']+fx['attachmentAncestors']):return row
 path=bundle_data(DEFAULT_CACHE,row['sourceBundle'])
 if sha(path.read_bytes())!=row['sourceBundleSha256']:raise ValueError('Original source bundle revision changed')
 env=UnityPy.load(str(path));objects={o.path_id:o for o in env.objects if o.assets_file.name==row['sourceAssetsFile'] and o.type.name=='GameObject'}
 for fx in row['effects']:
  for node in fx['nodes']+fx['attachmentAncestors']:
   obj=objects[int(node['gameObjectPathId'])];go=obj.read();node['nativeGameObjectLayer']=int(go.m_Layer);node['nativeGameObjectSha256']=sha(obj.get_raw_data())
 return row
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--publish',action='store_true');args=parser.parse_args();index=json.loads((WORK/'index.json').read_text());rows=[];families={};shaders={}
 game=Path(r'C:/Program Files/EA Games/SWGoH/SWGoH_Data/globalgamemanagers');env=UnityPy.load(str(game));tag=next(o for o in env.objects if o.type.name=='TagManager');layers=tag.read_typetree()['layers'];layer_receipt={'file':'globalgamemanagers','fileSha256':sha(game.read_bytes()),'pathId':str(tag.path_id),'nativeSha256':sha(tag.get_raw_data()),'layers':layers};idles=json.loads((ROOT/'assets/roster-room-animated-idles/catalogue.json').read_text())
 pilot=['vader','obiwanep4','yodagrandmaster','luke_jediknight'];ordered=sorted(index['models'],key=lambda r:(pilot.index(r['modelKey']) if r['modelKey'] in pilot else len(pilot),r['modelKey']))
 for item in ordered:
  if item['status']!='original-effect-source-recovered':raise ValueError('Missing original input '+item['modelKey'])
  p=STAGE/item['file'];assert sha(p.read_bytes())==item['sha256'];row=json.loads(p.read_text());row=source_layers(row);dump(p,row);item['sha256']=sha(p.read_bytes());out={k:v for k,v in row.items() if k!='effects'};out['originalRecord']={'file':item['file'],'sha256':item['sha256']};out['effects']=[]
  idle=idles['models'].get(row['modelKey']);metadata_path=ROOT/'assets/roster-room-animated-idles'/idle['file'] if idle and idle.get('file') else None;metadata=json.loads(metadata_path.read_text()) if metadata_path and metadata_path.exists() else None;exported={b['transformPathId'] for b in metadata.get('exportNodeBindings',[])} if metadata else set()
  for fx in row['effects']:
   f={k:v for k,v in fx.items() if k not in ['nodes','references']};f['nodes']=[{**n,'components':[component(c) for c in n['components']]} for n in fx['nodes']];f['references']={k:reference(r,shaders) for k,r in fx['references'].items()}
   shadow=[a for a in fx['attachmentAncestors'] if layers[a['nativeGameObjectLayer']]=='UnitShadow' and a['transformPathId'] not in exported]
   if shadow:f['attachmentVisibility']={'status':'unadmitted-original-unit-shadow-branch','reason':'native-unit-shadow-branch-not-in-admitted-model','sourceLayerReceiptSha256':layer_receipt['nativeSha256'],'sourceAncestors':[{'transformPathId':a['transformPathId'],'gameObjectPathId':a['gameObjectPathId'],'nativeGameObjectSha256':a['nativeGameObjectSha256'],'nativeLayer':a['nativeGameObjectLayer']} for a in shadow],'metadataSha256':idle['sha256'] if metadata else None,'policy':'APP admitted-model display subset; native UnitShadow setup/lifecycle is NOT reproduced, no existing geometry hidden'}
   out['effects'].append(f)
   families.setdefault(fx['name'],[]).append({'modelKey':row['modelKey'],'rootTransformPathId':fx['rootTransformPathId'],'modelSha256':row['modelSha256']})
  rows.append(out);print('compiled',row['modelKey'],flush=True)
 dump(STAGE/'source.json',{'schema':'native-roster-weapons/v1','projection':'exact-runtime-field-selection/v1','originalRecordPolicy':'Omitted unused runtime fields remain in hash-linked original source-records; no source parameter invented','nativeLayers':layer_receipt,'shaderProfiles':shaders,'models':rows})
 dump(STAGE/'families.json',{'schema':'native-roster-weapon-families/v1','models':index['models'],'referencedNames':families,'modelCount':len(rows),'referencedNameCount':len(families),'candidateEffectRoots':sum(len(m['effects']) for m in rows)})
 dump(WORK/'index.json',index);print('SOURCE',sha((STAGE/'source.json').read_bytes()),'BYTES',(STAGE/'source.json').stat().st_size,flush=True)
 if args.publish:
  # ORIGINAL live v1 paths are never changed. Copy the additive package only.
  (PUBLISHED).mkdir(parents=True,exist_ok=True)

  # Authored runtime modules are tracked in the NEW namespace; recovery writes data only.
  for name in ['library.mjs','constant-particles.mjs']:
   if not (STAGE/name).exists():shutil.copyfile(PUBLISHED/name,STAGE/name)
  library=(STAGE/'library.mjs').read_text();library=re.sub(r"SOURCE_SHA256='[a-f0-9]{64}'","SOURCE_SHA256='"+sha((STAGE/'source.json').read_bytes())+"'",library);(STAGE/'library.mjs').write_bytes(library.encode())
  shutil.copyfile(CANONICAL/'.gitattributes',PUBLISHED/'.gitattributes');shutil.copyfile(CANONICAL/'audit.json',PUBLISHED/'audit.json')
  required=set()
  for s in shaders.values():
   for p in s['programs']:required.update([p['file'],p['assembly']])
  for m in rows:
   for fx in m['effects']:
    for r in fx['references'].values():
     if r.get('image'):required.add(r['image']['file'])
  for relative in required:
   p=STAGE/relative
   if not p.exists():p=CANONICAL/relative
   dst=PUBLISHED/relative;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dst)
  # source.json is copied last; caller updates its NEW package hash together.
  for p in STAGE.rglob('*'):
   if not p.is_file() or p.name in ['source.json','native-weapons-runtime.js']:continue
   dst=PUBLISHED/p.relative_to(STAGE);dst.parent.mkdir(parents=True,exist_ok=True)
   if not dst.exists() or dst.read_bytes()!=p.read_bytes():shutil.copyfile(p,dst)
  shutil.copyfile(STAGE/'source.json',PUBLISHED/'source.json')
if __name__=='__main__':main()
