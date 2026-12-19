"""Bounded local conversion of the native in-place Cantina walk onto owned rigs."""
import os
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import argparse,hashlib,json,subprocess,gc
from pathlib import Path
from extract_cantina_assets import load_bundle,DEFAULT_CACHE
from export_roster_models import atomic_json

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--only',default='jediconsular,vader,ahsoka');args=parser.parse_args()
 root=Path(__file__).resolve().parents[1];os.chdir(root)
 if os.name=='nt':
  import ctypes
  ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
 env,source,main_file=load_bundle(DEFAULT_CACHE,'env_home_screen_cantina_01_pre')
 clips=[obj for obj in env.objects if obj.type.name=='AnimationClip' and obj.read().m_Name=='hmn_barpatron_walk']
 if not clips:raise ValueError('Verified native Cantina walk unavailable')
 clip=clips[0];native=clip.read_typetree();
 source_actors=[obj.read() for obj in env.objects if obj.type.name=='Animator' and obj.read().m_GameObject.read().m_Name=='unit.char_barpatron_05_pre']
 if not source_actors:raise ValueError('Native walk source Avatar unavailable')
 source_avatar=source_actors[0].m_Avatar.read_typetree();source_hash=hashlib.sha256(Path(source).read_bytes()).hexdigest() if Path(source).is_file() else None
 output=root/'assets/cantina/locomotion';output.mkdir(exist_ok=True)
 catalogue={'version':1,'sourceBundle':'env_home_screen_cantina_01_pre','sourceSha256':source_hash,'clip':native['m_Name'],'rootMotion':'in-place; browser path speed is reconstructed','models':{}}
 del env;gc.collect()
 for key in args.only.split(','):
  env,_,main_file=load_bundle(DEFAULT_CACHE,'char_'+key+'_pre')
  choices=[obj.read() for obj in env.objects if obj.type.name=='Animator' and obj.assets_file.name==main_file]
  choices=[a for a in choices if a.m_Avatar.m_PathID]
  choices.sort(key=lambda a:a.m_GameObject.read().m_Name.lower()!='unit.char_'+key+'_pre')
  if not choices:raise ValueError('Native character Avatar unavailable: '+key)
  actor=choices[0];payload=dict(clip=native,sourceAvatar=source_avatar,avatar=actor.m_Avatar.read_typetree(),animatorRoot=actor.m_GameObject.read().m_Name,model=str(root/'assets/cantina/avatars'/(key+'.glb')))
  input_path=root/'work/cantina-walk-input.json';input_path.write_text(json.dumps(payload),encoding='utf8')
  target=output/(key+'.json');subprocess.run(['node','tools/convert_native_animation.mjs',str(input_path),str(target)],check=True,timeout=45)
  data=json.loads(target.read_text(encoding='utf8'));catalogue['models'][key]=dict(file=target.name,clip=data['name'],duration=data['duration'],tracks=len(data['tracks']),sha256=hashlib.sha256(target.read_bytes()).hexdigest())
  atomic_json(output/'manifest.json',catalogue);print('Verified walk converted: '+key,flush=True);del env;gc.collect()

if __name__=='__main__':main()
