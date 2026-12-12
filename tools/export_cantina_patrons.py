"""Restore active native Cantina patrons, their authored placement and idle."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
import hashlib,json,subprocess
from pathlib import Path
import numpy as np
from extract_cantina_assets import load_bundle,DEFAULT_CACHE,transform_maps,Glb,renderer_parts,write_character_rig,REFLECTION,native_scene_lightmaps
from export_native_idles import select_clip
from export_roster_models import atomic_json

def main():
    root=Path(__file__).resolve().parents[1];os.chdir(root)
    output=root/'assets/cantina/patrons';output.mkdir(exist_ok=True)
    env,_,main_file=load_bundle(DEFAULT_CACHE,'env_home_screen_cantina_01_pre')
    objects=[obj for obj in env.objects if obj.assets_file.name==main_file]
    gameobjects,transforms,transform_for_go,world,active=transform_maps(objects)
    rows=[];failures={}
    for obj in objects:
        if obj.type.name!='Animator':continue
        animator=obj.read();go=animator.m_GameObject.read()
        if not active(go.object_reader.path_id) or not animator.m_Enabled or not animator.m_Avatar.m_PathID or not animator.m_Controller.m_PathID:continue
        actor=transform_for_go[go.object_reader.path_id];actor_id=actor.object_reader.path_id
        slug=go.m_Name.lower().replace('unit.char_','').replace('char_','').replace('_pre','')+'_'+str(abs(actor_id))
        try:
            def descendant(identifier):
                while identifier in transforms:
                    if identifier==actor_id:return True
                    identifier=transforms[identifier].m_Father.m_PathID
                return False
            subset={identifier:tr for identifier,tr in transforms.items() if descendant(identifier)}
            subset_go={tr.m_GameObject.m_PathID:gameobjects[tr.m_GameObject.m_PathID] for tr in subset.values()}
            glb=Glb();lightmaps=native_scene_lightmaps(objects,glb);parts=renderer_parts(env,main_file,subset_go,transform_for_go,world,active,glb,character_root=world(actor_id),lightmaps=lightmaps)
            if not parts:continue
            model=output/(slug+'.glb')
            write_character_rig(glb,parts,subset,subset_go,world,world(actor_id),model,dict(sourceBundle='env_home_screen_cantina_01_pre',nativeActor=go.m_Name),normalize=False)
            clip=select_clip(animator)
            payload=dict(clip=clip.read_typetree(),avatar=animator.m_Avatar.read().object_reader.read_typetree(),animatorRoot=go.m_Name,model=str(model))
            input_path=root/'work/native-patron-input.json';input_path.write_text(json.dumps(payload),encoding='utf-8')
            animation=output/(slug+'.json')
            result=subprocess.run(['node','tools/convert_native_animation.mjs',str(input_path),str(animation)],capture_output=True,text=True,timeout=45)
            if result.returncode:raise ValueError(result.stderr[-300:])
            matrix=REFLECTION@world(actor_id)@REFLECTION
            data=json.loads(animation.read_text())
            # Native non-locomotion fidgets keep patrons seated/at the bar.
            # Walking and dialogue root motion belong to the game controller.
            controller=animator.m_Controller.read();alternates=[];seen={data['name']}
            for pointer in controller.m_AnimationClips:
                name=pointer.read().m_Name
                if name in seen or not any(word in name.lower() for word in ('lookovershoulder','takedrink','cleanbar','_talk','_play1','_play2')):continue
                seen.add(name);payload['clip']=pointer.read_typetree();input_path.write_text(json.dumps(payload),encoding='utf-8')
                temporary=output/'fidget.pending'
                result=subprocess.run(['node','tools/convert_native_animation.mjs',str(input_path),str(temporary)],capture_output=True,text=True,timeout=45)
                if not result.returncode:alternates.append(json.loads(temporary.read_text()));temporary.unlink()
                if len(alternates)>=2:break
            if alternates:data['alternates']=alternates;animation.write_text(json.dumps(data),encoding='utf-8')
            rows.append(dict(key=slug,name=go.m_Name,model=model.name,animation=animation.name,clip=data['name'],matrix=matrix.reshape(16,order='F').tolist(),modelSha256=hashlib.sha256(model.read_bytes()).hexdigest(),animationSha256=hashlib.sha256(animation.read_bytes()).hexdigest()))
            print(f"Native patron: {go.m_Name} · {data['name']}",flush=True)
        except Exception as error:failures[slug]=str(error);print('Failed '+slug+': '+str(error),flush=True)
    atomic_json(output/'manifest.json',dict(version=1,sourceBundle='env_home_screen_cantina_01_pre',actors=rows,failures=failures))
    print(json.dumps(dict(actors=len(rows),failures=failures)),flush=True)

if __name__=='__main__':main()
