"""Read-only exact-Han native export/source checks. --export writes NEW paths only."""
import gc,hashlib,json,os,subprocess,sys,unittest
from pathlib import Path
for variable in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','UV_THREADPOOL_SIZE','RAYON_NUM_THREADS','GOMAXPROCS'):
 os.environ[variable]='1'
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from extract_cantina_assets import DEFAULT_CACHE,load_bundle,bundle_data

ASSET=ROOT/'assets/cantina/gesture-playback'
WORK=ROOT/'work/cantina-native-gesture'
NAMES=dict(idle='hmn_pst_hansolo_homescreen_idle',fidget='hmn_pst_hansolo_fidget')
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def tree_hash(tree):return hashlib.sha256(json.dumps(tree,sort_keys=True).encode()).hexdigest()
def write(path,value):
 path.parent.mkdir(parents=True,exist_ok=True)
 path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf8',newline='\n')
def decoder():
 WORK.mkdir(parents=True,exist_ok=True)
 worker=(ROOT/'tools/representative-convert.mjs').read_text(encoding='utf8').replace('work/representative-motion/converter.mjs','work/cantina-native-gesture/converter.mjs').replace('values.map(value=>Math.round(value*1e7)/1e7)','values').replace('if(input.sourceAvatar){const span=', '{const span=')
 path=WORK/'decode.mjs';path.write_text(worker,encoding='utf8',newline='\n');return path

def source():
 owned=json.loads((ROOT/'assets/cantina/owned-poses-v2/manifest.json').read_text())['rigs']['han']
 env,bundle,main_file=load_bundle(DEFAULT_CACHE,'char_han_pre')
 actor=next(o.read() for o in env.objects if o.type.name=='Animator' and o.assets_file.name==main_file and o.read().m_GameObject.read().m_Name=='unit.char_han_pre')
 avatar=actor.m_Avatar.read_typetree();controller=actor.m_Controller.read()
 clips={p.read().m_Name:(p,p.read_typetree()) for p in controller.m_AnimationClips if p.m_PathID and p.read().m_Name in NAMES.values()}
 if len(clips)!=2 or digest(bundle)!=owned['bundleSha256'] or tree_hash(avatar)!=owned['avatarSha256']:raise ValueError('Exact Han source drift')
 if digest(ROOT/owned['modelFile'])!=owned['modelSha256']:raise ValueError('Exact Han model drift')
 return env,owned,bundle,actor,avatar,controller,clips

def export():
 os.chdir(ROOT);WORK.mkdir(parents=True,exist_ok=True)
 env,owned,bundle,actor,avatar,controller,clips=source()
 audit=json.loads((ROOT/'assets/cantina/character-gestures/audit.json').read_text())['rigs']['han']
 native_controller=controller.object_reader.read_typetree();names=dict(native_controller['m_TOS'])
 states={}
 for machine in native_controller['m_Controller']['m_StateMachineArray']:
  for state in machine['data']['m_StateConstantArray']:
   state=state['data'];name=names.get(state['m_NameID'])
   if name in ('Homescreen Idle','Fidget'):states[name]=state
 enter=next(t['data'] for t in states['Homescreen Idle']['m_TransitionConstantArray'] if names.get(t['data']['m_ID'])=='Homescreen Idle -> Fidget')
 leave=next(t['data'] for t in states['Fidget']['m_TransitionConstantArray'] if names.get(t['data']['m_ID'])=='Fidget -> Homescreen Idle')
 if not enter['m_HasFixedDuration'] or not leave['m_HasFixedDuration']:raise ValueError('Unsupported transition units')
 report=dict(version=1,definition='HANSOLO',modelKey='han',baseCommit='f686cf9fee2823be12a6f13c66c623cc5b4187b9',
  model=dict(file=owned['modelFile'],sha256=owned['modelSha256'],avatar=owned['avatar'],avatarSha256=owned['avatarSha256']),
  source=dict(bundle='char_han_pre',sha256=digest(bundle),actor=owned['actor'],controller=str(actor.m_Controller.m_PathID),controllerTreeSha256=tree_hash(native_controller),sharedAnimationSha256=digest(bundle_data(DEFAULT_CACHE,'shared_animationcontainer'))),
  transitions=dict(enter=dict(seconds=enter['m_TransitionDuration'],offset=enter['m_TransitionOffset'],hasExitTime=enter['m_HasExitTime']),exit=dict(seconds=leave['m_TransitionDuration'],normalizedExitTime=leave['m_ExitTime'],idleNormalizedOffset=leave['m_TransitionOffset'],hasExitTime=leave['m_HasExitTime'])),
  clips={},placement=dict(nominalHeight=1.75),footprint=None,
  policy='Caller-owned HANSOLO only. Local scene scheduling; not native Cantina AI. Preserve internal stepping/pivots and original held weapon. No Special Ability 2.')
 write(ASSET/'source/han-avatar.json',avatar);write(ASSET/'source/han-controller.json',native_controller)
 worker=decoder()
 for kind,name in NAMES.items():
  pointer,clip=clips[name];write(ASSET/('source/han-'+kind+'-clip.json'),clip)
  input_path=WORK/(kind+'-input.json');write(input_path,dict(clip=clip,avatar=avatar,animatorRoot=owned['actor'],model=str(ROOT/owned['modelFile'])))
  output=ASSET/('han-'+kind+'.json');subprocess.run(['node',str(worker),str(input_path),str(output)],check=True,timeout=60)
  data=json.loads(output.read_text());prior=next(c for c in audit['clips'] if c['name']==name)
  if tree_hash(clip)!=prior['treeSha256']:raise ValueError('Prior original curve evidence mismatch')
  report['clips'][kind]=dict(file=output.name,name=name,duration=data['duration'],nativeLoop=clip['m_MuscleClip']['m_LoopTime'],sha256=digest(output),tracks=len(data['tracks']),pathId=str(pointer.m_PathID),assetsFile=pointer.read().object_reader.assets_file.name,sourceTreeSha256=tree_hash(clip))
 write(ASSET/'manifest.json',report)
 del env;gc.collect()
 subprocess.run(['node','tests/cantina-native-gesture.test.js','--measure'],check=True,timeout=60)

class HanSourceTests(unittest.TestCase):
 def test_original_complete_curves_avatar_and_controller_match_installed_source(self):
  env,owned,bundle,actor,avatar,controller,clips=source()
  manifest=json.loads((ASSET/'manifest.json').read_text());self.assertEqual(manifest['model']['sha256'],owned['modelSha256'])
  self.assertEqual(tree_hash(avatar),tree_hash(json.loads((ASSET/'source/han-avatar.json').read_text())))
  self.assertEqual(tree_hash(controller.object_reader.read_typetree()),tree_hash(json.loads((ASSET/'source/han-controller.json').read_text())))
  native=controller.object_reader.read_typetree();tos=dict(native['m_TOS']);transitions={}
  for machine in native['m_Controller']['m_StateMachineArray']:
   for wrapper in machine['data']['m_StateConstantArray']:
    state=wrapper['data']
    for t in state['m_TransitionConstantArray']:
     t=t['data'];transitions[tos.get(t['m_ID'])]=t
  enter=transitions['Homescreen Idle -> Fidget'];leave=transitions['Fidget -> Homescreen Idle']
  self.assertEqual(manifest['transitions']['enter']['seconds'],enter['m_TransitionDuration']);self.assertEqual(manifest['transitions']['exit']['seconds'],leave['m_TransitionDuration']);self.assertEqual(manifest['transitions']['exit']['normalizedExitTime'],leave['m_ExitTime']);self.assertEqual(manifest['transitions']['exit']['idleNormalizedOffset'],leave['m_TransitionOffset'])
  for kind,name in NAMES.items():
   pointer,original=clips[name];self.assertEqual(tree_hash(original),tree_hash(json.loads((ASSET/('source/han-'+kind+'-clip.json')).read_text())))
   data=json.loads((ASSET/manifest['clips'][kind]['file']).read_text());self.assertEqual(data['name'],name);self.assertEqual(data['duration'],original['m_MuscleClip']['m_StopTime']-original['m_MuscleClip']['m_StartTime']);self.assertEqual(digest(ASSET/manifest['clips'][kind]['file']),manifest['clips'][kind]['sha256']);self.assertEqual(manifest['clips'][kind]['nativeLoop'],original['m_MuscleClip']['m_LoopTime'])
  del env;gc.collect()
 def test_original_source_redecode_matches_every_exported_curve(self):
  os.chdir(ROOT);worker=decoder();manifest=json.loads((ASSET/'manifest.json').read_text())
  for kind,name in NAMES.items():
   original=json.loads((ASSET/('source/han-'+kind+'-clip.json')).read_text());avatar=json.loads((ASSET/'source/han-avatar.json').read_text());input_path=WORK/('verify-'+kind+'-input.json');output=WORK/('verify-'+kind+'.json')
   write(input_path,dict(clip=original,avatar=avatar,animatorRoot='unit.char_han_pre',model=str(ROOT/manifest['model']['file'])))
   subprocess.run(['node',str(worker),str(input_path),str(output)],check=True,timeout=60,capture_output=True)
   self.assertEqual(json.loads(output.read_text()),json.loads((ASSET/manifest['clips'][kind]['file']).read_text()))

if __name__=='__main__':
 if '--export' in sys.argv:export()
 else:unittest.main()
