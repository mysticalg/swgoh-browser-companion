"""Decode referenced native character idle clips, serially, without game RPCs."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
import argparse,gc,hashlib,json,subprocess,time
from pathlib import Path
from extract_cantina_assets import load_bundle,DEFAULT_CACHE
from export_roster_models import atomic_json

def select_clip(animator):
    controller=animator.m_Controller.read();overrides={}
    if type(controller).__name__=='AnimatorOverrideController':
        for pair in controller.m_Clips:
            original=pair.first if hasattr(pair,'first') else pair[0]
            replacement=pair.second if hasattr(pair,'second') else pair[1]
            if replacement.m_PathID:overrides[original.m_PathID]=replacement
        controller=controller.m_Controller.read()
    candidates=[]
    for pointer in controller.m_AnimationClips:
        pointer=overrides.get(pointer.m_PathID,pointer)
        if not pointer.m_PathID:continue
        clip=pointer.read();name=clip.m_Name.lower()
        if ('idle' not in name and 'homescr' not in name) or any(word in name for word in ('hurt','hit','death','injured','fidget')):continue
        score=0 if 'detail' in name else 1 if 'homescr' in name and 'idle' in name else 2 if 'idle' in name else 3
        candidates.append((score,name,pointer))
    if not candidates:raise ValueError('No idle referenced by the native controller')
    return min(candidates,key=lambda row:(row[0],row[1]))[2]

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--limit',type=int,default=0);parser.add_argument('--only');parser.add_argument('--repair',action='store_true');args=parser.parse_args()
    root=Path(__file__).resolve().parents[1];os.chdir(root)
    if os.name=='nt':
        import ctypes
        from ctypes import wintypes
        kernel=ctypes.windll.kernel32;kernel.GetCurrentProcess.restype=wintypes.HANDLE;kernel.SetPriorityClass.argtypes=[wintypes.HANDLE,wintypes.DWORD];kernel.SetPriorityClass(kernel.GetCurrentProcess(),0x4000)
    directory=root/'assets/cantina/animations';directory.mkdir(exist_ok=True)
    catalogue_path=directory.parent/'animation-catalogue.json'
    catalogue=json.loads(catalogue_path.read_text()) if catalogue_path.exists() else dict(version=1,models={})
    models=json.loads((root/'dist/character-models/manifest.json').read_text())['models']
    wanted=[args.only] if args.only else list(models)
    if args.repair:
        wanted=[key for key,row in catalogue['models'].items() if 'injured' in row['clip'] or row['tracks']<8]
    report=dict(running=True,completed=len(catalogue['models']),requested=len(wanted),failures={});new=0
    for slug in wanted:
        if slug in catalogue['models'] and not args.repair:continue
        try:
            env,_,main_file=load_bundle(DEFAULT_CACHE,'char_'+slug+'_pre')
            choices=[]
            for obj in env.objects:
                if obj.assets_file.name!=main_file or obj.type.name!='Animator':continue
                animator=obj.read()
                if not animator.m_Controller.m_PathID or not animator.m_Avatar.m_PathID:continue
                try:clip=select_clip(animator)
                except (ValueError,AttributeError):continue
                choices.append((animator,clip))
            if not choices:raise ValueError('No native Animator with Avatar and idle')
            # Summoned props may have their own Animator before the actor in
            # serialized order. Prefer the exact UnitDef prefab's root.
            choices.sort(key=lambda pair:pair[0].m_GameObject.read().m_Name.lower()!='unit.char_'+slug+'_pre')
            animator,clip=choices[0]
            payload=dict(clip=clip.read_typetree(),avatar=animator.m_Avatar.read().object_reader.read_typetree(),animatorRoot=animator.m_GameObject.read().m_Name,model=str(root/'assets/cantina/avatars'/(slug+'.glb')))
            input_path=root/'work/native-animation-input.json';input_path.write_text(json.dumps(payload),encoding='utf-8')
            output=directory/(slug+'.json');pending=output.with_suffix('.pending')
            result=subprocess.run(['node','tools/convert_native_animation.mjs',str(input_path),str(pending)],capture_output=True,text=True,timeout=45)
            if result.returncode:raise ValueError(result.stderr.strip()[-450:])
            pending.replace(output);data=json.loads(output.read_text());digest=hashlib.sha256(output.read_bytes()).hexdigest()
            catalogue['models'][slug]=dict(sha256=digest,clip=data['name'],duration=data['duration'],tracks=len(data['tracks']))
            atomic_json(catalogue_path,catalogue)
            public=root/'dist/character-models';filename=f'{slug}-idle-{digest[:16]}.json';(public/filename).write_bytes(output.read_bytes())
            manifest=json.loads((public/'manifest.json').read_text());manifest['models'][slug]['animation']=dict(file=filename,sha256=digest);atomic_json(public/'manifest.json',manifest)
            new+=1;print(f"Native idle {len(catalogue['models'])}: {slug} · {data['name']}",flush=True)
        except Exception as exc:
            report['failures'][slug]=str(exc);print(f'No idle {slug}: {exc}',flush=True)
        report['completed']=len(catalogue['models']);atomic_json(root/'work/native-idle-extraction.json',report);gc.collect();time.sleep(.1)
        if args.limit and new>=args.limit:break
    report['running']=False;atomic_json(root/'work/native-idle-extraction.json',report)

if __name__=='__main__':main()
