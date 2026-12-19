"""Serial, read-only installed-cache export for the independent owned poses v2.

Only writes the new v2 directory and ignored work/owned-poses-v2. Never starts
the game/helper, publishes models, or changes ownership/unlock selection.
"""
import os
for variable in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'UV_THREADPOOL_SIZE', 'RAYON_NUM_THREADS'):
    os.environ[variable] = '1'
import argparse
import gc
import hashlib
import json
from pathlib import Path
import subprocess
from extract_cantina_assets import DEFAULT_CACHE, load_bundle, bundle_data, transform_maps, REFLECTION, local_matrix, Glb, renderer_parts, write_character_rig
from export_native_idles import select_clip

MODELS = dict(LUKESKYWALKER='luke_ep4', PRINCESSLEIA='leia_princess', HANSOLO='han',
              OLDBENKENOBI='obiwanep4', MACEWINDU='macewindu', REY='reyjakku')
CLIPS = ('hmn_barpatron_walk', 'hmn_cantina_standingfidget_lookleft', 'hmn_cantina_standingfidget_shoulder')

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf8')

def controller_clips(actor):
    controller = actor.m_Controller.read()
    overrides = {}
    if type(controller).__name__ == 'AnimatorOverrideController':
        for pair in controller.m_Clips:
            original = pair.first if hasattr(pair, 'first') else pair[0]
            replacement = pair.second if hasattr(pair, 'second') else pair[1]
            if replacement.m_PathID:
                overrides[original.m_PathID] = replacement
        controller = controller.m_Controller.read()
    return [dict(name=(overrides.get(p.m_PathID, p)).read().m_Name,
                 pathId=str(overrides.get(p.m_PathID, p).m_PathID))
            for p in controller.m_AnimationClips if p.m_PathID]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit-only', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        kernel.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        if not kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x4000):
            raise OSError('Could not lower exporter priority')
    output = root / 'assets/cantina/owned-poses-v2'
    work = root / 'work/owned-poses-v2'
    output.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    env, source, main_file = load_bundle(DEFAULT_CACHE, 'env_home_screen_cantina_01_pre')
    objects = [o for o in env.objects if o.assets_file.name == main_file]
    gos, transforms, by_go, world, active = transform_maps(objects)
    report = dict(version=2, baseCommit='eb5401ddca70296304e6d12ec24d4a8d8a1e0473',
                  sourceBundle='env_home_screen_cantina_01_pre', sourceSha256=digest(source),
                  dependencies={name:digest(bundle_data(DEFAULT_CACHE, name)) for name in
                                ('shared_resourcecontainer','shared_shadercontainer','shared_animationcontainer')},
                  pipelineHashEncoding='UTF-8 with LF newlines',
                  pipelineSha256={p:hashlib.sha256((root/p).read_text(encoding='utf8').encode()).hexdigest() for p in ('tools/convert_native_animation.mjs','tools/extract_cantina_assets.py','tools/export_owned_cantina_poses.py','tools/owned-pose-normalize.mjs','tools/owned-pose-rig.mjs')},
                  actors=[], contacts=[], nativeClips=[], rigs={})
    for obj in objects:
        if obj.type.name == 'Animator':
            actor = obj.read()
            if not actor.m_Controller.m_PathID:
                continue
            report['actors'].append(dict(name=actor.m_GameObject.read().m_Name,
                avatar=str(actor.m_Avatar.m_PathID), controller=str(actor.m_Controller.m_PathID),
                active=active(actor.m_GameObject.m_PathID), clips=controller_clips(actor),
                matrix=(REFLECTION @ world(by_go[actor.m_GameObject.m_PathID].object_reader.path_id) @ REFLECTION).reshape(16,order='F').tolist()))
        if obj.type.name == 'Transform':
            tr = obj.read()
            name = tr.m_GameObject.read().m_Name
            if any(word in name.lower() for word in ('chair','stool','seat','cup','glass')):
                ancestors = []
                parent = tr.m_Father.m_PathID
                while parent in transforms:
                    ancestor = transforms[parent]
                    ancestors.append(ancestor.m_GameObject.read().m_Name)
                    parent = ancestor.m_Father.m_PathID
                report['contacts'].append(dict(name=name, pathId=str(obj.path_id),
                    parentPathId=str(tr.m_Father.m_PathID), ancestors=ancestors,
                    active=active(tr.m_GameObject.m_PathID),
                    nativeLocalMatrix=local_matrix(tr).reshape(16,order='F').tolist(),
                    sceneMatrix=(REFLECTION @ world(obj.path_id) @ REFLECTION).reshape(16,order='F').tolist()))
    source_actor = next(o.read() for o in objects if o.type.name=='Animator' and
                        o.read().m_GameObject.read().m_Name=='unit.char_barpatron_05_pre')
    referenced = {c['name'] for a in report['actors'] if a['active'] for c in a['clips']}
    if not set(CLIPS) <= referenced:
        raise ValueError('Active room controllers do not reference all requested clips')
    source_avatar = source_actor.m_Avatar.read_typetree()
    report['sourceAvatar'] = str(source_actor.m_Avatar.m_PathID)
    report['sourceActor'] = source_actor.m_GameObject.read().m_Name
    clips = {}
    for obj in env.objects:
        if obj.type.name != 'AnimationClip':
            continue
        clip = obj.read()
        if not any(word in clip.m_Name.lower() for word in ('cantina','barpatron')):
            continue
        tree = obj.read_typetree()
        report['nativeClips'].append(dict(name=clip.m_Name, pathId=str(obj.path_id),
            assetsFile=obj.assets_file.name, sampleRate=tree['m_SampleRate'],
            treeSha256=hashlib.sha256(json.dumps(tree,sort_keys=True).encode()).hexdigest(),
            start=tree['m_MuscleClip']['m_StartTime'], stop=tree['m_MuscleClip']['m_StopTime']))
        if clip.m_Name in CLIPS:
            clips[clip.m_Name] = tree
    del env, objects, gos, transforms, by_go, world, active, source_actor
    gc.collect()
    unit_map = json.loads((root/'assets/cantina/roster-models.json').read_text())['units']
    for definition, key in MODELS.items():
        if unit_map.get(definition) != key:
            raise ValueError('UnitDef does not match exact model: '+definition)
        env, source, main_file = load_bundle(DEFAULT_CACHE, 'char_'+key+'_pre')
        choices = [o.read() for o in env.objects if o.type.name=='Animator' and o.assets_file.name==main_file
                   and o.read().m_Avatar.m_PathID and o.read().m_GameObject.read().m_Name.lower()=='unit.char_'+key+'_pre']
        if len(choices) != 1:
            raise ValueError('Expected one exact prefab Animator: '+key)
        actor = choices[0]
        # Bundle siblings can include detached standalone weapon prefabs. Keep
        # only renderers below this exact actor, preserving its real hand props.
        objects = [o for o in env.objects if o.assets_file.name==main_file]
        gos, transforms, by_go, world, active = transform_maps(objects, activate_roots=True)
        actor_tr = by_go[actor.m_GameObject.m_PathID]
        def belongs(go_id):
            tr = by_go.get(go_id)
            while tr:
                if tr.object_reader.path_id == actor_tr.object_reader.path_id:
                    return True
                tr = transforms.get(tr.m_Father.m_PathID)
            return False
        excluded = {go_id for go_id in gos if not belongs(go_id)}
        model = output/(key+'.glb')
        glb = Glb()
        main_root = world(actor_tr.object_reader.path_id)
        parts = renderer_parts(env, main_file, gos, by_go, world, active, glb,
                               character_root=main_root, exclude_go_ids=excluded)
        write_character_rig(glb,parts,transforms,gos,world,main_root,model,
            dict(sourceBundle='char_'+key+'_pre',ownedPoseV2=True,exactAnimator=actor.m_GameObject.read().m_Name))
        row = dict(definition=definition, bundle='char_'+key+'_pre', bundleSha256=digest(source),
                   avatar=str(actor.m_Avatar.m_PathID), actor=actor.m_GameObject.read().m_Name,
                   modelFile='assets/cantina/owned-poses-v2/'+key+'.glb', modelSha256=digest(model),
                   previousModelSha256=digest(root/'assets/cantina/avatars'/(key+'.glb')),
                   excludedSiblingGameObjects=sorted({gos[g].m_Name for g in excluded}),
                   controller=str(actor.m_Controller.m_PathID), controllerClips=controller_clips(actor),
                   contactPolicy=dict(seated=False, drinking=False, fallback='native-idle-standing',
                       reason='No owned-rig authored chair/pelvis/foot contact or wrist-to-cup/mouth binding in installed prefab; native room contacts belong to different Avatar identities; no verified sit-down/stand-up entry/exit pair.'),
                   clips={})
        avatar = actor.m_Avatar.read_typetree()
        row['avatarSha256'] = hashlib.sha256(json.dumps(avatar,sort_keys=True).encode()).hexdigest()
        row['prefabContactTransforms'] = [o.read().m_GameObject.read().m_Name for o in env.objects
            if o.type.name=='Transform' and o.assets_file.name==main_file and
            any(word in o.read().m_GameObject.read().m_Name.lower() for word in ('chair','seat','stool','cup','glass'))]
        row['nativeWeaponTransforms'] = []
        for tr in transforms.values():
            name=tr.m_GameObject.read().m_Name
            if not belongs(tr.m_GameObject.m_PathID) or not name.startswith(('rfl_','pst_','swd_','stf_')):
                continue
            ancestors=[]
            parent=tr.m_Father.m_PathID
            while parent in transforms:
                ancestor=transforms[parent]
                ancestors.append(ancestor.m_GameObject.read().m_Name)
                parent=ancestor.m_Father.m_PathID
            row['nativeWeaponTransforms'].append(dict(name=name,pathId=str(tr.object_reader.path_id),
                ancestors=ancestors,nativeLocalMatrix=local_matrix(tr).reshape(16,order='F').tolist()))
        if not args.audit_only:
            idle = select_clip(actor)
            input_path = work/'input.json'
            write(input_path,dict(clip=idle.read_typetree(),avatar=avatar,animatorRoot=row['actor'],model=str(model)))
            idle_target = output/(key+'-idle.json')
            subprocess.run(['node','tools/convert_native_animation.mjs',str(input_path),str(idle_target)],check=True,timeout=60)
            row['idle'] = dict(file=idle_target.name,sha256=digest(idle_target),name=idle.read().m_Name)
            for name in CLIPS:
                payload = dict(clip=clips[name], sourceAvatar=source_avatar, avatar=avatar,
                               animatorRoot=row['actor'], model=str(model))
                input_path = work/'input.json'
                write(input_path, payload)
                raw = work/'raw.json'
                subprocess.run(['node','tools/convert_native_animation.mjs',str(input_path),str(raw)],check=True,timeout=60)
                target = output/(key+'-'+name+'.json')
                subprocess.run(['node','tools/owned-pose-normalize.mjs',str(model),str(raw),str(target)],check=True,timeout=60)
                data = json.loads(target.read_text())
                data['rig'] = dict(modelKey=key, definition=definition, avatar=row['avatar'],
                                   modelSha256=row['modelSha256'], avatarSha256=row['avatarSha256'])
                data['provenance'] = dict(sourceAvatar=report['sourceAvatar'],
                    sourceBundleSha256=report['sourceSha256'],
                    adaptation='source humanoid rotations relative to source and exact target rest; pelvis Y sole correction only')
                target.write_text(json.dumps(data), encoding='utf8')
                row['clips'][name] = dict(file=target.name, sha256=digest(target),duration=data['duration'],
                    tracks=len(data['tracks']), contact=data['contact'])
        report['rigs'][key] = row
        write(output/'manifest.json', report)
        print('Audited exact owned rig: '+definition+' -> '+key, flush=True)
        del env, actor, choices, avatar, objects, gos, transforms, by_go, world, active, glb, parts
        gc.collect()
    write(output/'manifest.json', report)

if __name__ == '__main__':
    main()
