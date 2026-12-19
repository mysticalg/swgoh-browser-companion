"""Audit installed Cantina controllers, authored contacts and native props.

Export only explicitly selected standing source clips via the source Avatar.
Seated/contact poses remain disabled until target contact evidence is available.
"""
import os
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import argparse, gc, hashlib, json, subprocess
from pathlib import Path
from extract_cantina_assets import load_bundle, bundle_data, DEFAULT_CACHE, transform_maps, REFLECTION


def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--clips',default='');parser.add_argument('--models',default='jediconsular,vader,ahsoka')
 args=parser.parse_args();root=Path(__file__).resolve().parents[1];os.chdir(root)
 output=root/'assets/cantina/poses';output.mkdir(exist_ok=True)
 env,source,main_file=load_bundle(DEFAULT_CACHE,'env_home_screen_cantina_01_pre')
 objects=[o for o in env.objects if o.assets_file.name==main_file]
 gos,transforms,by_go,world,active=transform_maps(objects)
 report=dict(version=1,sourceBundle='env_home_screen_cantina_01_pre',sourceSha256=hashlib.sha256(source.read_bytes()).hexdigest(),actors=[],contacts=[],clips=[],models={},rigs={})
 report['dependencies']={name:hashlib.sha256(bundle_data(DEFAULT_CACHE,name).read_bytes()).hexdigest() for name in ('shared_resourcecontainer','shared_shadercontainer','shared_animationcontainer')}
 report['converter']='unity-asset-reader-animation 2.0.0 via tools/convert_native_animation.mjs'
 for obj in objects:
  if obj.type.name=='Animator':
   animator=obj.read();go=animator.m_GameObject.read()
   if not animator.m_Controller.m_PathID:continue
   controller=animator.m_Controller.read()
   clips=[dict(name=p.read().m_Name,pathId=p.m_PathID) for p in controller.m_AnimationClips]
   report['actors'].append(dict(name=go.m_Name,active=active(go.object_reader.path_id),avatar=animator.m_Avatar.m_PathID,controller=animator.m_Controller.m_PathID,clips=clips))
  if obj.type.name=='Transform':
   tr=obj.read();name=tr.m_GameObject.read().m_Name
   if any(word in name.lower() for word in ('chair','stool','seat','cup','glass','hand','table','bar_')):
    ancestors=[];parent=tr.m_Father.m_PathID
    while parent in transforms:
     ancestor=transforms[parent];ancestors.append(ancestor.m_GameObject.read().m_Name);parent=ancestor.m_Father.m_PathID
    report['contacts'].append(dict(name=name,pathId=obj.path_id,parent=tr.m_Father.m_PathID,ancestors=ancestors,active=active(tr.m_GameObject.m_PathID),matrix=(REFLECTION@world(obj.path_id)@REFLECTION).reshape(16,order='F').tolist()))
 report['clips']=sorted({o.read().m_Name for o in env.objects if o.type.name=='AnimationClip' and any(w in o.read().m_Name.lower() for w in ('cantina','barpatron'))})
 # Existing authored seated rigs already have native wrist/cup transforms and
 # chair placements. Export onto those exact rigs, never onto owned visitors.
 manifest=json.loads((root/'assets/cantina/patrons/manifest.json').read_text())
 drink=next(o.read_typetree() for o in env.objects if o.type.name=='AnimationClip' and o.read().m_Name=='hmn_barpatron_sitting_takedrink')
 report['nativeDrinks']={}
 for name in ('unit.char_cantina_keldor_pre','char_barpatron_07_pre'):
  actor=next(o.read() for o in objects if o.type.name=='Animator' and o.read().m_GameObject.read().m_Name==name)
  row=next(row for row in manifest['actors'] if row['name']==name)
  payload=dict(clip=drink,avatar=actor.m_Avatar.read_typetree(),animatorRoot=name,model=str(root/'assets/cantina/patrons'/row['model']))
  temporary=root/'work/cantina-pose-input.json';temporary.write_text(json.dumps(payload),encoding='utf8')
  target=output/(row['key']+'-drink.json')
  subprocess.run(['node','tools/convert_native_animation.mjs',str(temporary),str(target)],check=True,timeout=45)
  data=json.loads(target.read_text());span=drink['m_MuscleClip']['m_StopTime']-drink['m_MuscleClip']['m_StartTime'];data['duration']=min(data['duration'],span);target.write_text(json.dumps(data),encoding='utf8')
  report['nativeDrinks'][name]=dict(file=target.name,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),avatar=str(actor.m_Avatar.m_PathID),clip=drink['m_Name'],duration=data['duration'])
 (output/'audit.json').write_text(json.dumps(report,indent=2),encoding='utf8')
 print(json.dumps(dict(actors=report['actors'],clips=report['clips'],contacts=len(report['contacts']))),flush=True)
 if not args.clips:return
 source_actor=next(o.read() for o in objects if o.type.name=='Animator' and o.read().m_GameObject.read().m_Name=='unit.char_barpatron_05_pre')
 avatar=source_actor.m_Avatar.read_typetree()
 report['retarget']=dict(sourceActor=source_actor.m_GameObject.read().m_Name,sourceAvatar=str(source_actor.m_Avatar.m_PathID),method='source humanoid muscles; named joint rotations relative to source and target rest; no root motion or contact IK')
 controller_names={clip['name'] for actor in report['actors'] if actor['active'] for clip in actor['clips']}
 requested=args.clips.split(',')
 if any(name not in ('hmn_cantina_standingfidget_shoulder','hmn_cantina_standingfidget_lookleft') for name in requested):raise ValueError('Only audited contact-free standing clips may be retargeted')
 if any(name not in controller_names for name in requested):raise ValueError('Clip absent from verified source controller')
 clips={o.read().m_Name:o.read_typetree() for o in env.objects if o.type.name=='AnimationClip' and o.read().m_Name in requested}
 del env;gc.collect()
 for key in args.models.split(','):
  env,target_bundle,file=load_bundle(DEFAULT_CACHE,'char_'+key+'_pre')
  animators=[o.read() for o in env.objects if o.type.name=='Animator' and o.assets_file.name==file and o.read().m_Avatar.m_PathID]
  animators.sort(key=lambda a:a.m_GameObject.read().m_Name.lower()!='unit.char_'+key+'_pre')
  actor=animators[0];rows=[]
  report['rigs'][key]=dict(bundle='char_'+key+'_pre',sourceSha256=hashlib.sha256(target_bundle.read_bytes()).hexdigest(),avatar=str(actor.m_Avatar.m_PathID),modelSha256=hashlib.sha256((root/'assets/cantina/avatars'/(key+'.glb')).read_bytes()).hexdigest())
  for name in requested:
   payload=dict(clip=clips[name],sourceAvatar=avatar,avatar=actor.m_Avatar.read_typetree(),animatorRoot=actor.m_GameObject.read().m_Name,model=str(root/'assets/cantina/avatars'/(key+'.glb')))
   temporary=root/'work/cantina-pose-input.json';temporary.write_text(json.dumps(payload),encoding='utf8')
   target=output/(key+'-'+name+'.json')
   subprocess.run(['node','tools/convert_native_animation.mjs',str(temporary),str(target)],check=True,timeout=45)
   data=json.loads(target.read_text());rows.append(dict(file=target.name,name=name,duration=data['duration'],tracks=len(data['tracks']),sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
  report['models'][key]=rows;del env;gc.collect()
 (output/'audit.json').write_text(json.dumps(report,indent=2),encoding='utf8')


if __name__=='__main__':main()
