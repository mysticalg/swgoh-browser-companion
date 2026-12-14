"""Offline native victory/rewards extraction. No game, network or account access.

python -B tools/extract_smart_run_native_rewards.py --init-pins
python -B tools/extract_smart_run_native_rewards.py
Writes only assets/smart-run-native-rewards and work/smart-run-native-rewards.
"""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets/smart-run-native-rewards'
WORK = ROOT / 'work/smart-run-native-rewards'
CACHE = Path.home() / 'AppData/LocalLow/Unity/Electronic Arts_SWGoH'
SELECTION = {
    'rewards': 'battlepverewardui_view/9b1927c3e69800000000000000000000/__data',
    'victory': 'battlepvevictoryui_view/5641fcd698be00000000000000000000/__data',
    'victoryNoStars': 'battlenostarvictoryui_view/2248d4cee38400000000000000000000/__data',
    'currencyCell': 'ui_currency_tile/0576dc67fc3000000000000000000000/__data',
    'sharedUI': 'shared_uicontainer/e4f12010506381000000000000000000/__data',
    'resources': 'shared_resourcecontainer/6384382a935f51000000000000000000/__data',
}
SIGNATURES = Path(r'C:/Users/drhoo/Documents/Codex/2026-12-04/pleas/work/analysis/signatures/DiffableCs')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def clean(value, key=''):
    if isinstance(value, (bytes, bytearray)):
        return {'encoding': 'hex', 'bytes': len(value), 'sha256': sha(value), 'data': value.hex()}
    if isinstance(value, dict):
        return {k: clean(v, k) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return '+Infinity' if value > 0 else '-Infinity' if value < 0 else 'NaN'
    if isinstance(value, int) and (key in ('m_PathID', 'pathId') or abs(value) > 2**53):
        return str(value)
    return value


def encoded(value):
    return (json.dumps(clean(value), indent=2, allow_nan=False) + '\n').encode('utf8')


def write(path, raw):
    path = path.resolve()
    if not any(path.is_relative_to(p.resolve()) for p in (OUT, WORK)):
        raise ValueError('Write outside owned rewards namespace')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def wwise_hash(name):
    value = 2166136261
    for byte in name.lower().encode('ascii'):
        value = ((value * 16777619) ^ byte) & 0xffffffff
    return value


def rect_top_left(position, size, pivot, viewport=(1280, 720)):
    """NGUI pivot enum: top-left=0,center=4,bottom-right=8; Y up."""
    if pivot not in range(9):
        raise ValueError('Unknown NGUI pivot')
    px, py = (pivot % 3) / 2, 1 - (pivot // 3) / 2
    x, y = position[:2]
    w, h = size
    return [viewport[0] / 2 + x - w * px, viewport[1] / 2 - y - h * (1-py), w, h]


def init_pins(cache):
    if (OUT / 'source-pins.json').exists():
        raise ValueError('Pins already exist; refusing to replace provenance lock')
    rows = [{'id': key, 'relativePath': name, 'bytes': (cache/name).stat().st_size,
             'sha256': sha((cache/name).read_bytes())} for key, name in SELECTION.items()]
    write(OUT/'source-pins.json', encoded({'schema': 1, 'sources': rows,
          'selection': 'Explicit local revisions, not an assertion of active runtime cache revision'}))


def select_matched_revisions(cache):
    lock=OUT/'source-pins.json';old=json.loads(lock.read_bytes())
    for row in old['sources']:
        if sha((cache/row['relativePath']).read_bytes())!=row['sha256']:
            raise ValueError('Old source changed before explicit revision reselection')
    write(WORK/'rejected-mixed-atlas-source-selection.json',encoded(old))
    rows=[{'id':key,'relativePath':name,'bytes':(cache/name).stat().st_size,
           'sha256':sha((cache/name).read_bytes())} for key,name in SELECTION.items()]
    write(lock,encoded({'schema':1,'sources':rows,
        'selection':'Prefab embedded atlas arrays must match selected shared atlas metadata exactly; matching CAB IDs alone is insufficient'}))


class Sources:
    def __init__(self, cache):
        import UnityPy
        self.sources = []
        self.by_key = {}
        self.by_cab = {}
        self.source_of = {}
        pins = json.loads((OUT/'source-pins.json').read_bytes())
        for pin in pins['sources']:
            path = cache / pin['relativePath']
            raw = path.read_bytes()
            if sha(raw) != pin['sha256'] or len(raw) != pin['bytes']:
                raise ValueError('Pinned bundle changed: '+pin['relativePath'])
            env = UnityPy.load(str(path))
            objects = {o.path_id: o for o in env.objects}
            files = {o.assets_file.name: o.assets_file for o in env.objects}
            self.by_key[pin['id']] = objects
            for name, f in files.items():
                if name in self.by_cab:
                    raise ValueError('Duplicate CAB source')
                self.by_cab[name] = f
            for obj in objects.values():
                self.source_of[id(obj.assets_file)] = pin['id']
            self.sources.append({**pin, 'cabs': list(files), 'containers': list(env.container),
                'externals': {k: [e.path for e in f.externals] for k, f in files.items()}})
        self.tree_cache = {}

    def tree(self, obj):
        key = (id(obj.assets_file), obj.path_id)
        if key not in self.tree_cache:
            self.tree_cache[key] = obj.read_typetree()
        return self.tree_cache[key]

    def ref(self, obj):
        return {'source': self.source_of[id(obj.assets_file)], 'cab': obj.assets_file.name,
                'pathId': str(obj.path_id), 'serializedSha256': sha(obj.get_raw_data())}

    def resolve(self, obj, ref):
        pid = int(ref['m_PathID'])
        if not pid:
            raise KeyError('Null pointer')
        f = obj.assets_file
        if ref['m_FileID']:
            cab = f.externals[ref['m_FileID']-1].path.split('/')[-1]
            f = self.by_cab[cab]
        return f.objects[pid]

    def atlas(self, obj, ref):
        seen = set()
        while True:
            obj = self.resolve(obj, ref)
            key = (id(obj.assets_file), obj.path_id)
            if key in seen:
                raise ValueError('Cyclic atlas replacement')
            seen.add(key)
            t = self.tree(obj)
            if t.get('mReplacement', {}).get('m_PathID'):
                ref = t['mReplacement']
            else:
                shared=self.by_key['sharedUI'].get(obj.path_id)
                if shared is not None and t.get('mSprites') != self.tree(shared).get('mSprites'):
                    raise ValueError('Embedded atlas metadata differs from selected shared texture packing')
                return obj, t


def prefab(src, key):
    objects = src.by_key[key]
    scripts = {pid: src.tree(o)['m_ClassName'] for pid, o in objects.items() if o.type.name == 'MonoScript'}
    rows = []
    for pid, obj in objects.items():
        if obj.type.name in ('Texture2D', 'AssetBundle'):
            continue
        tree = src.tree(obj)
        rows.append({'pathId': str(pid), 'type': obj.type.name,
                     'class': scripts.get(tree.get('m_Script', {}).get('m_PathID')),
                     'serializedSha256': sha(obj.get_raw_data()), 'data': tree})
    return rows


def layout(rows):
    by = {r['pathId']: r for r in rows}
    transforms = {r['pathId']: r for r in rows if r['type'] == 'Transform'}
    go_transform = {str(r['data']['m_GameObject']['m_PathID']): r for r in transforms.values()}
    ui_roots = {str(r['data']['m_GameObject']['m_PathID']) for r in rows if r['class'] == 'UIRoot'}

    def chain(tr):
        p = str(tr['data']['m_Father']['m_PathID'])
        return (chain(transforms[p]) if p in transforms else []) + [tr]

    result = []
    for r in rows:
        t = r['data']
        if not (('mWidth' in t and 'mHeight' in t) or r['class'] == 'UIGrid'):
            continue
        go = str(t['m_GameObject']['m_PathID'])
        if go not in go_transform:
            continue
        path = chain(go_transform[go])
        root_index = next((i for i, p in enumerate(path)
                           if str(p['data']['m_GameObject']['m_PathID']) in ui_roots), None)
        segment = path[root_index+1:] if root_index is not None else path
        pos = [0., 0., 0.]
        scale = [1., 1., 1.]
        for tr in segment:
            td = tr['data']
            q = td['m_LocalRotation']
            if abs(q['w']-1) > 1e-5 or any(abs(q[k]) > 1e-5 for k in 'xyz'):
                # Full original transform is kept; do not invent a rotated DOM rect.
                pos = None
                break
            for i, axis in enumerate('xyz'):
                pos[i] += td['m_LocalPosition'][axis] * scale[i]
                scale[i] *= td['m_LocalScale'][axis]
        size = [t.get('mWidth', 0), t.get('mHeight', 0)]
        rect = rect_top_left(pos, [size[0]*scale[0], size[1]*scale[1]], t.get('mPivot', 4)) if pos is not None else None
        result.append({'pathId': r['pathId'], 'class': r['class'],
            'name': by[go]['data']['m_Name'],
            'hierarchy': [by[str(p['data']['m_GameObject']['m_PathID'])]['data']['m_Name'] for p in path],
            'insideUIRoot': root_index is not None,
            'authoredPositionUI': pos, 'authoredScale': scale,
            'size': size, 'pivot': t.get('mPivot'), 'authoredRectTopLeft': rect,
            'activeSelf': by[go]['data'].get('m_IsActive'), 'enabled': t.get('m_Enabled'),
            'color': t.get('mColor'), 'depth': t.get('mDepth'), 'sprite': t.get('mSpriteName'),
            'text': t.get('mText'), 'fontSize': t.get('mFontSize'), 'fontRef': t.get('mFont'),
            'localizationKey': t.get('_localizationKey'), 'spriteType': t.get('mType'),
            'flip': t.get('mFlip'), 'anchors': {k: t[k] for k in ('leftAnchor','rightAnchor','bottomAnchor','topAnchor') if k in t},
            'coordinateStatus': 'serialized reference pose; anchors/controller may resize or reposition; no native runtime layout measured'})
    return result


def animation_records(rows):
    by = {r['pathId']: r for r in rows}
    transforms = {str(r['data']['m_GameObject']['m_PathID']): r for r in rows if r['type'] == 'Transform'}
    by_transform = {r['pathId']: r for r in transforms.values()}
    components = {}
    for r in rows:
        components.setdefault(str(r['data'].get('m_GameObject', {}).get('m_PathID')), []).append(r)

    def ancestry(row):
        tr = transforms.get(str(row['data'].get('m_GameObject', {}).get('m_PathID')))
        path = []
        while tr:
            path.append(tr)
            tr = by_transform.get(str(tr['data']['m_Father']['m_PathID']))
        return path

    clips = []
    events = []
    tweens = []
    for r in rows:
        t = r['data']
        if r['class'] == 'CinemaActorClipCurve':
            anc = [c for tr in ancestry(r) for c in components.get(str(tr['data']['m_GameObject']['m_PathID']), [])]
            group = next((a for a in anc if a['class'] == 'ActorTrackGroup'), None)
            cs = next((a for a in anc if a['class'] == 'Cutscene'), None)
            actor = str(group['data']['actor']['m_PathID']) if group else None
            actor_tr = by_transform.get(actor)
            clips.append({'pathId': r['pathId'], 'cutscenePathId': cs['pathId'] if cs else None,
                'actorTransformPathId': actor,
                'actorName': by[str(actor_tr['data']['m_GameObject']['m_PathID'])]['data']['m_Name'] if actor_tr else None,
                'start': t['firetime'], 'duration': t['duration'], 'curves': t['curveData'],
                'runtimeRevertMode': t['runtimeRevertMode']})
        if r['class'] and r['class'].startswith('Tween'):
            tweens.append({'pathId': r['pathId'], 'class': r['class'], 'data': t})
        if r['class'] == 'PostWwiseEvent':
            anc = [c for tr in ancestry(r) for c in components.get(str(tr['data']['m_GameObject']['m_PathID']), [])]
            cs = next((a for a in anc if a['class'] == 'Cutscene'), None)
            events.append({'pathId': r['pathId'], 'eventName': t['_eventId'], 'eventId': wwise_hash(t['_eventId']),
                'cutscenePathId': cs['pathId'] if cs else None, 'time': t['firetime'],
                'enabled': t['m_Enabled'], 'source': 'PostWwiseEvent.firetime'})
        if r['class'] == 'UITriggeredAudioEvent':
            events.append({'pathId': r['pathId'], 'eventName': t['_audioEventKey'],
                'eventId': wwise_hash(t['_audioEventKey']), 'trigger': t['_triggerEvent'],
                'triggerName': {0:'ON_CLICK',3:'ON_ENABLED',4:'ON_DISABLED'}.get(t['_triggerEvent']),
                'enabled': t['m_Enabled'], 'time': None, 'source': 'UITriggeredAudioEvent; lifecycle-relative, not an absolute timeline time'})
    return {'cinemaCurves': clips, 'tweens': tweens,
            'cutscenes': [{'pathId': r['pathId'], **r['data']} for r in rows if r['class'] == 'Cutscene'],
            'events': events,
            'viewControllers': [{'pathId': r['pathId'], 'class': r['class'], 'data': r['data']} for r in rows
                                if r['class'] in ('BattlePveRewardView','BattlePveVictoryView','BattleNoStarVictoryView','BattleCelebrationComponent')]}


def build(cache):
    import UnityPy
    src = Sources(cache)
    previous=json.loads((OUT/'manifest.json').read_bytes()) if (OUT/'manifest.json').exists() else {}
    manifest = {'schema': 'smart-run-native-rewards/1', 'sources': src.sources,
        'decoder': {'UnityPy': UnityPy.__version__, 'spriteCoordinates': 'NGUI top-left atlas rectangles, UnityPy top-left decoded RGBA'},
        'referenceViewport': {'width':1280,'height':720,'source':'UIRoot manualWidth/mManualHeight','fitHeight':True},
        'screens': {}, 'sprites': [], 'fonts': [], 'outputs': [], 'gaps': []}

    def output(name, raw):
        write(OUT/name, raw)
        manifest['outputs'].append({'path':name,'sha256':sha(raw),'bytes':len(raw)})

    sprite_requests = []
    sprite_images = {}
    for key in ('rewards','victory','victoryNoStars','currencyCell'):
        rows = prefab(src, key)
        widgets = layout(rows)
        animations = animation_records(rows)
        output(f'prefabs/{key}.json', encoded({'source':key,'objects':rows}))
        output(f'layout/{key}.json', encoded({'source':key,'widgets':widgets}))
        output(f'animation/{key}.json', encoded(animations))
        manifest['screens'][key] = {'source':key, 'prefab':f'prefabs/{key}.json',
            'layout':f'layout/{key}.json', 'animation':f'animation/{key}.json', 'objectCount':len(rows)}
        for row in rows:
            t = row['data']
            if t.get('mSpriteName') and t.get('mAtlas',{}).get('m_PathID'):
                sprite_requests.append((src.by_key[key][int(row['pathId'])], t['mAtlas'], t['mSpriteName'], key))
            # Export only the primary Continue button states, not unrelated shop/cancel sets.
            if row['class'] == 'SmartButton' and t.get('_stateConfigs'):
                cfg = t['_stateConfigs'][0]
                bg = src.resolve(src.by_key[key][int(row['pathId'])], t['_background'])
                atlas = src.tree(bg)['mAtlas']
                for n in ('_normalSprite','_hoverSprite','_pressedSprite','_disabledSprite'):
                    sprite_requests.append((bg,atlas,cfg[n],key))
    # Each crop resolves its own embedded atlas revision before following its texture pointer.
    # Currency-template atlas packing can differ from the rewards-window atlas packing.
    image_cache = {}
    seen = {}
    for obj, atlas_ref, name, screen in sprite_requests:
        atlas, at = src.atlas(obj, atlas_ref)
        sm = next(s for s in at['mSprites'] if s['name'] == name)
        mat = src.resolve(atlas, at['material'])
        mt = src.tree(mat)
        tex_ref = next(v['m_Texture'] for k, v in mt['m_SavedProperties']['m_TexEnvs'] if k == '_MainTex')
        tex = src.resolve(mat, tex_ref)
        texkey = (id(tex.assets_file), tex.path_id)
        if texkey not in image_cache:
            image_cache[texkey] = tex.read().image.convert('RGBA')
        image = image_cache[texkey]
        x,y,w,h = [sm[k] for k in ('x','y','width','height')]
        if x<0 or y<0 or x+w>image.width or y+h>image.height:
            raise ValueError('Atlas rectangle outside texture')
        crop = image.crop((x,y,x+w,y+h))
        digest = sha(crop.tobytes())
        identity = (name, digest)
        variant = {'screen':screen,'atlas':src.ref(atlas),'material':src.ref(mat),'texture':src.ref(tex),
                   'textureSize':list(image.size),'rect':[x,y,w,h],'nativeSprite':sm}
        if identity in seen:
            seen[identity]['uses'].append(variant)
            continue
        # Reuse an existing toast sprite only if it is literally the same pixel payload.
        existing = ROOT/'assets/quest-toast-native/sprites'/f'{name}.png'
        reuse = None
        if existing.exists():
            from PIL import Image
            if sha(Image.open(existing).convert('RGBA').tobytes()) == digest:
                reuse = '../quest-toast-native/sprites/'+name+'.png'
        filename = 'sprites/'+name+'-'+digest[:10]+'.png'
        if reuse:
            filename = reuse
        else:
            buffer = io.BytesIO(); crop.save(buffer,'PNG'); output(filename,buffer.getvalue())
        row = {'id':name,'key':name+':'+digest[:10],'path':filename,'size':[w,h], 'rgbaSha256':digest,
            'bordersLTRB':[sm[k] for k in ('borderLeft','borderRight','borderTop','borderBottom')],
            'paddingLTRB':[sm[k] for k in ('paddingLeft','paddingRight','paddingTop','paddingBottom')],
            'mirror':{k:sm.get(k,0) for k in ('mirrorHorizontal','mirrorVertical','mirrorRotate')},
            'uses':[variant], 'reusedExisting':bool(reuse)}
        seen[identity]=row;manifest['sprites'].append(row);sprite_images[name]=crop
    for screen in manifest['screens']:
        manifest['screens'][screen]['spriteBindings'] = {r['id']:r['key'] for r in manifest['sprites']
            if any(u['screen']==screen for u in r['uses'])}
    for pid in (-5777418815205038549,-3619015168467181621):
        obj = src.by_key['resources'][pid]
        t = src.tree(obj);raw = bytes(t['m_FontData'])
        existing = ROOT/'assets/quest-toast-native/fonts'/f'{t["m_Name"]}.ttf'
        if not existing.exists() or sha(existing.read_bytes()) != sha(raw):
            raise ValueError('Original font reuse target missing or changed')
        manifest['fonts'].append({'id':t['m_Name'],'source':src.ref(obj),
            'path':'../quest-toast-native/fonts/'+existing.name,'sha256':sha(raw),'bytes':len(raw),
            'role':'title' if pid == -3619015168467181621 else 'body/count/button','copied':False})
    # Strong role selectors for parent integrations; full source IDs remain in the prefab.
    roles = {'window':'-5297404812406499314','frame':'-5297404812406499314',
             'header':'750686258336565126','title':'-5986248516404815382',
             'description':'4997505475136528764','continueButton':'6440200395349342080',
             'rewardGrid':'-1036761336670591544'}
    reward_layout=json.loads((OUT/'layout/rewards.json').read_bytes())['widgets']
    manifest['screens']['rewards']['roles']={k:next(w for w in reward_layout if w['pathId']==v) for k,v in roles.items()}
    rows=json.loads((OUT/'prefabs/rewards.json').read_bytes())['objects']
    view=next(r['data'] for r in rows if r['class']=='BattlePveRewardView')
    grid=next(r['data'] for r in rows if r['class']=='UIGrid')
    template=next(r for r in rows if r['class']=='TilePrefabPresentation')
    manifest['rewardCell']={'sourceTemplate':str(view['_rewardListPrefab']['m_PathID']),
        'presentationStates':template['data']['States'],'currencyExample':'layout/currencyCell.json',
        'grid':{k:grid[k] for k in ('arrangement','sorting','pivot','maxPerLine','cellWidth','cellHeight')},
        'reveal':{k:v for k,v in view.items() if k.startswith('_rewardItem') and k not in ('_rewardItemVFXEffectPrefab',)},
        'runtimeInputs':['confirmed reward type/definition/icon/count/order','cell readiness and controller schedule','scroll target'],
        'exampleCentresTopLeft':[[365+132*(i%5),360+132*(i//5)] for i in range(10)],
        'exampleStatus':'Authoring-reference UIGrid origin + row-major cell spacing. Native data-dependent ResetPosition/scroll/anchor execution not measured.'}
    # Keep only relevant signature evidence, no whole decompilation/cache copy.
    signature_files=['Assembly-CSharp/BattlePveRewardView.cs','Assembly-CSharp/BattleResultsBaseView.cs',
        'Assembly-CSharp/BattlePveVictoryView.cs','Assembly-CSharp/BattleNoStarVictoryView.cs',
        'Assembly-CSharp/BaseBasicVictoryView.cs','Assembly-CSharp/BattleCelebrationComponent.cs',
        'Assembly-CSharp/UITriggeredAudioEvent.cs','Assembly-CSharp/CinemaDirector/CinemaActorClipCurve.cs']
    manifest['signatures']=[]
    for name in signature_files:
        p=SIGNATURES/name
        if p.exists():
            raw=p.read_bytes();target='evidence/signatures/'+p.name;output(target,raw)
            manifest['signatures'].append({'path':target,'originalPath':str(p),'sha256':sha(raw),
                'meaning':'Original recovered type/field/method signatures; empty method bodies do not prove controller flow'})
    manifest['gaps']=[
        'Static source layout and authored curves are proved. Active revision/runtime anchoring/NGUI text rasterization are not measured.',
        'Reward data, item readiness, reveal staggering and scroll decisions are controller/runtime inputs; no invented per-cell delay.',
        'Cinema clip duration can exceed enclosing cutscene duration. Enclosing cutscene duration is the playback boundary, not the final key time.',
        'Native victory stars are battle-result inputs. Smart Complete must not fabricate a star tier.',
        'Smart Complete successful terminal -> native victory/rewards is a parent adaptation, not a native Smart Complete controller.',
        'Particle systems/material metadata retained; particle rasterization and VFX programs are not recreated by a generic CSS substitute.'
    ]
    output('.gitattributes',b'*.json text eol=lf\n*.mjs text eol=lf\n*.png binary\n*.wav binary\n*.wem binary\n')
    retained={o['path'] for o in manifest['outputs']}
    for old in previous.get('outputs',[]):
        name=old['path']
        if name.startswith('sprites/') and name.endswith('.png') and name not in retained:
            path=(OUT/name).resolve()
            if not path.is_relative_to((OUT/'sprites').resolve()):raise ValueError('Unsafe obsolete crop path')
            if path.exists():path.unlink()
    write(OUT/'manifest.json',encoded(manifest))
    write(WORK/'extraction-summary.json',encoded({'schema':1,'sources':len(src.sources),
        'screens':list(manifest['screens']),'sprites':len(manifest['sprites']),
        'fontCopies':0,'manifestSha256':sha((OUT/'manifest.json').read_bytes())}))
    print(json.dumps({'screens':list(manifest['screens']),'sprites':len(manifest['sprites']),'fontsReused':2}))


def extract_audio(source, wwiser, vgmstream, extend_pins=False):
    """Exact selected Event/action/music closure and original media; no listening/playback."""
    import importlib.util
    import subprocess
    import xml.etree.ElementTree as ET
    spec=importlib.util.spec_from_file_location('existing_audio_reader',ROOT/'tools/extract_quest_toast_native_audio.py')
    aud=importlib.util.module_from_spec(spec);spec.loader.exec_module(aud)
    package_names=['data','sharedUI','Init','MUS_Stingers','MUS_Combat_Unit','MUS_Combat_Ship','MUS_AAT','MUS_Imperial','MUS_Onboarding']
    package_paths=[source/f'wwise.audio_{name}.pck' for name in package_names]
    # The exact Continue media is absent from Progressive/sharedUI but present
    # in the installed assetDownload bank. This is not a generic confirm cue.
    installed_continue=Path(r'C:/Program Files/EA Games/SWGoH/SWGoH_Data/StreamingAssets/Audio/GeneratedSoundBanks/StandaloneWindows64/wwise.audio_assetDownload.pck')
    if installed_continue.exists():package_paths.append(installed_continue)
    pins=[];banks={};objects={};object_source={};media_locations={};conflicts=[]
    for path in package_paths:
        name=path.stem.removeprefix('wwise.audio_');raw=path.read_bytes()
        pins.append({'name':path.name,'sha256':sha(raw),'bytes':len(raw)})
        for entry in aud.pck_entries(raw):
            if entry['kind']=='bank':
                bank=raw[entry['offset']:entry['offset']+entry['size']]
                if name in ('data','Init'):
                    banks[name]=(bank,entry,path.name)
                for oid,ob in aud.inspect_bank(bank).items():
                    if oid in objects and objects[oid]['payload']!=ob['payload']:
                        conflicts.append({'id':oid,'preferredDefinitionSource':object_source[oid]['package'],
                            'otherPackage':path.name,'preferredPayloadSha256':sha(objects[oid]['payload']),
                            'otherPayloadSha256':sha(ob['payload'])})
                    if oid not in objects:
                        objects[oid]=ob;object_source[oid]={'package':path.name,'bankId':entry['id'],
                            'packageRecordOffset':entry['offset']+ob['offset'],'bankRecordOffset':ob['offset']}
                for mid,media in aud.embedded_media(bank).items():
                    media_locations.setdefault(mid,[]).append({'package':path.name,'kind':'embedded',
                        'offset':entry['offset']+media['bankOffset'],'size':media['size'],'bytes':media['bytes']})
            else:
                media_locations.setdefault(entry['id'],[]).append({'package':path.name,'kind':entry['kind'],
                    'offset':entry['offset'],'size':entry['size'],'bytes':raw[entry['offset']:entry['offset']+entry['size']]})
    lock=OUT/'audio/source-pins.json'
    if lock.exists() and json.loads(lock.read_bytes())['packages']!=pins:
        old=json.loads(lock.read_bytes())['packages']
        if not extend_pins or any(row not in pins for row in old):
            raise ValueError('Pinned native audio package changed')
        write(lock,encoded({'schema':1,'packages':pins}))
    if not lock.exists():write(lock,encoded({'schema':1,'packages':pins}))
    xml_paths=[]
    tool_pins={'wwiserEntry':{'path':str(wwiser),'sha256':sha(wwiser.read_bytes())},
               'vgmstream':{'path':str(vgmstream),'sha256':sha(vgmstream.read_bytes())}}
    # Include local parser source-tree pins; do not alter that installed tool tree.
    if wwiser.suffix=='.py':
        parser_files=sorted(wwiser.parent.glob('wwiser/**/*.py'))
        tool_pins['wwiserModules']=[{'path':str(p.relative_to(wwiser.parent)).replace('\\','/'),'sha256':sha(p.read_bytes())} for p in parser_files]
    for name,(raw,entry,package) in banks.items():
        bnk=WORK/'audio'/f'{name}.bnk';xml=WORK/'audio'/f'{name}.xml';receipt=WORK/'audio'/f'{name}-xml-source.json'
        expected={'bankSha256':sha(raw),'wwiserSha256':tool_pins['wwiserEntry']['sha256']}
        # Existing analysis XML is accepted only with a matching pinned receipt.
        if not receipt.exists() or not xml.exists() or json.loads(receipt.read_bytes())!=expected:
            write(bnk,raw)
            subprocess.run([sys.executable,'-B',str(wwiser),str(bnk),'-d','xml','-dn',str(xml.with_suffix(''))],
                           check=True,capture_output=True,timeout=120)
            write(receipt,encoded(expected))
        xml_paths.append(xml)
    edge_names=('ulActionID','idExt','ulChildID','DirectParentID','OverrideBusId')
    index={}
    for path in xml_paths:
        for _,e in ET.iterparse(path,events=('end',)):
            if e.tag!='object':continue
            sid=e.find("field[@name='ulID']")
            if sid is None or e.find("field[@name='eHircType']") is None:continue
            fields=[dict(f.attrib) for f in e.iter('field')]
            index[int(sid.get('value'))]={'type':e.get('name'),'fields':fields,
                'edges':{n:[int(f['value']) for f in fields if f['name']==n] for n in edge_names}}
            e.clear()
    event_names=['PLAY_UI_BATTLEHUDVIEW_VICTORY','PLAY_UI_BATTLEVICTORY_REWARDS_SCREEN_START',
        'PLAY_UI_BATTLEVICTORY_CONTINUECLICKED','PLAY_UI_BATTLEVICTORY_STAR_01',
        'PLAY_UI_BATTLEVICTORY_STAR_02','PLAY_UI_BATTLEVICTORY_STAR_03',
        'PLAY_UI_BATTLEVICTORY_REVEALITEM','PLAY_UI_BATTLEVICTORY_REWARD_SELECT',
        'SET_GS_COMBAT_VICTORY','SET_GS_COMBAT_FINAL_VICTORY']
    ids={wwise_hash(n) for n in event_names}
    # Original combat-music switch's default victory branch (nine StepRandom
    # segments) and default final-victory segment. Context-specific alternatives
    # remain in the full original switch record and are not silently selected.
    music_roots={1057133776,524119831}
    limited_switches={187389368,46621213}
    def closure(roots,parents):
        seen=set();states=set();queue=[(i,True) for i in roots]
        while queue:
            oid,expand=queue.pop()
            if (oid,expand) in states or oid not in index:continue
            states.add((oid,expand));seen.add(oid);n=index[oid]
            if expand:
                if n['type']=='CAkEvent':children=n['edges']['ulActionID']
                elif n['type'].startswith('CAkAction'):children=n['edges']['idExt']
                elif oid not in limited_switches:children=n['edges']['ulChildID']
                else:children=[]
                queue += [(i,True) for i in children]
            # Routing ancestors are evidence only; do not recursively export
            # every sibling sound underneath a shared mixer/bus.
            if parents:queue += [(i,False) for i in n['edges']['DirectParentID']+n['edges']['OverrideBusId']]
        return seen
    wanted=closure(ids|music_roots|limited_switches,True)
    print(json.dumps({'audioClosureObjects':len(wanted)}),flush=True)
    nodes={};defaults={}
    for path in xml_paths:
        ns,rtpc=aud.xml_records(path,wanted,False);nodes.update(ns);defaults.update(rtpc)
    for oid,node in nodes.items():
        ob=objects[oid];node.update(source=object_source[oid],nativePayloadHex=ob['payload'].hex(),
                                   nativePayloadSha256=sha(ob['payload']))
    playable=set()
    for oid in ids:
        if oid not in index:continue
        for aid in index[oid]['edges']['ulActionID']:
            if index.get(aid,{}).get('type')=='CAkActionPlay':
                playable |= closure(index[aid]['edges']['idExt'],False)
    playable |= closure(music_roots,False)
    required_media={int(f['value']) for oid in playable if oid in nodes for f in nodes[oid]['fields'] if f['name']=='sourceID'}
    decoded=[];missing=[]
    for mid in sorted(required_media):
        choices=media_locations.get(mid,[])
        if not choices:
            missing.append(mid);continue
        # Streaming files override their shorter prefetch blocks. No concatenation.
        media=max(choices,key=lambda x:x['size'])
        raw=media['bytes'];wem=OUT/'audio'/f'{mid}.wem';wav=OUT/'audio'/f'{mid}.wav'
        write(wem,raw)
        subprocess.run([str(vgmstream),'-i','-W','4','-o',str(wav),str(wem)],check=True,capture_output=True,timeout=30)
        info,pcm,values=aud.read_float_wav(wav.read_bytes())
        decoded.append({'id':mid,'source':{k:v for k,v in media.items() if k!='bytes'},
            'wem':f'audio/{mid}.wem','wemSha256':sha(raw),'wav':f'audio/{mid}.wav',
            'wavSha256':sha(wav.read_bytes()),'pcmSha256':sha(pcm),'format':info,
            'duration':info['frames']/info['sampleRate'],'peak':max(abs(v) for v in values),
            'processing':'vgmstream -i -W 4; original channel count/sample rate, one pass float32; no gain, pitch, normalization or filtering baked in'})
    events=[]
    for name in event_names:
        oid=wwise_hash(name);node=nodes.get(oid)
        actions=[]
        for aid in index.get(oid,{}).get('edges',{}).get('ulActionID',[]):
            a=nodes[aid];actions.append({'id':aid,'type':a['type'],'target':aud.one(a,'idExt'),
                'properties':a['properties'],'fields':a['fields']})
        events.append({'name':name,'id':oid,'status':'empty-native-event' if node and not actions else
                       'native-graph-resolved' if node else 'not-found','actions':actions})
    graph={'schema':'smart-run-native-rewards-audio/1','definitionSource':'wwise.audio_data.pck and Init original HIRC v150',
        'packages':pins,'tools':tool_pins,'events':events,'objects':[nodes[i] for i in sorted(nodes)],
        'rtpcDefaults':{str(i):v for i,v in defaults.items() if any(f['name']=='RTPCID' and int(f['value'])==i for n in nodes.values() for f in n['fields'])},
        'decodedMedia':decoded,'missingMedia':missing,'bankDefinitionConflicts':conflicts,
        'music':{'globalSwitch':187389368,'combatSwitch':46621213,
            'combatSwitchGroups':[3674381472,1238077023,3525520431,2251668316],
            'victoryState':{'group':1238077023,'value':3320352073,'defaultRandomPlaylist':1057133776},
            'finalVictoryState':{'group':1238077023,'value':2854779314,'defaultSegment':524119831,'track':591149222,'media':992408796},
            'branchQualification':'Original branch defaults, not a claim of active battle music context. Full source switch keys/rules retained. MUS_Stingers does not contain these combat-victory media; exact matching packages are pinned.',
            'nativeRandomState':'Nine-entry StepRandom playlist; current Wwise history/PRNG/input state unavailable. Do not call one arbitrarily picked segment the uniquely selected native sting.'},
        'limits':['Decoded source WAVs are not a mixdown of native gain/pitch/routing/state/FX or music track trim rules.',
            'PLAY_UI_BATTLEHUDVIEW_VICTORY is an empty Event in this native data bank. Do not synthesize a cue for that event.',
            'SmartButton default Continue override is 674417274; generic Play_UI_confirm is not a substitute.',
            'Controller/state timing and active bank load composition need source-code evidence; native packets/current gameplay were not accessed.',
            'Other bank definitions sharing music-switch IDs differ and are recorded, not silently declared equivalent.']}
    write(OUT/'audio/graph.json',encoded(graph))
    m=json.loads((OUT/'manifest.json').read_bytes())
    m['audio']={'graph':'audio/graph.json','eventCount':len(events),'decodedMediaCount':len(decoded),
                'successStateEvent':1515293301,'rewardsStartEvent':569427102,'continueDefaultEvent':674417274,
                'displayOnlyVictoryEvent':3083728376,'missingMedia':missing}
    m['outputs']=[o for o in m['outputs'] if not o['path'].startswith('audio/')]
    for path in sorted((OUT/'audio').rglob('*')):
        if path.is_file():
            raw=path.read_bytes();m['outputs'].append({'path':path.relative_to(OUT).as_posix(),'bytes':len(raw),'sha256':sha(raw)})
    write(OUT/'manifest.json',encoded(m))
    print(json.dumps({'events':len(events),'graphObjects':len(nodes),'decodedMedia':len(decoded),'missingMedia':missing}))


def native_proof():
    """Disassemble bounded original methods; never load/execute game binaries."""
    import capstone
    sys.path.insert(0,str(ROOT/'tools'))
    from cantina_modern_home_state_probe import Metadata, NativePE
    meta=Metadata();pe=NativePE()
    selections={
        'BattleControllerPveModule':{'get_BattleVictoryKey','get_EncounterVictoryAudioKey','LoadVictoryView','LoadResultsView'},
        'BattlePveVictoryView':{'IBattleVictoryView.Show','VictoryCelebrationShown','ShowVictoryStarCelebrationSequence','VictoryCelebrationHidden'},
        'BattlePveRewardView':{'AnimateItemTile','AnimateRewardItems','PrepareUIAfterAnimationStart','RewardsTitleCutsceneFinished'},
        'BaseBasicVictoryView':{'Initialize','Show','Hide'},
        'BattleResultsBaseView':{'Enabled','OnButtonClick'},
        'SmartButton':{'ApplyConfig','SetState','Refresh','set_State'},
    }
    methods=[]
    for i in range(meta.s[19][2]):
        offset=meta.s[19][0]+i*82
        name=meta.string(struct.unpack_from('<I',meta.raw,offset)[0])
        if name not in selections:continue
        table=meta.methods(i,pe)
        for method in table['methods']:
            if method['name'] not in selections[name]:continue
            span=method['function']
            if not span or span[1]-span[0]>0x10000:continue
            begin,end=span;raw=pe.read(begin,end-begin);instructions=pe.block(begin,end)
            literals=[]
            for ins in instructions:
                for op in ins.operands:
                    if op.type!=capstone.CS_OP_MEM or op.mem.base!=capstone.x86.X86_REG_RIP:continue
                    slot=ins.address+ins.size+op.mem.disp-pe.base
                    try:encoded_usage=struct.unpack('<Q',pe.read(slot,8))[0]
                    except ValueError:continue
                    if encoded_usage>>29!=5:continue
                    index=(encoded_usage&0x1fffffff)>>1
                    if index>=meta.s[0][2]-1:continue
                    a,b=struct.unpack_from('<2I',meta.raw,meta.s[0][0]+index*4)
                    value=meta.raw[meta.s[1][0]+a:meta.s[1][0]+b]
                    if b-a>512:continue
                    literals.append({'instructionRva':hex(ins.address-pe.base),'slotRva':hex(slot),
                        'literalIndex':index,'metadataByteOffset':meta.s[1][0]+a,'value':value.decode('utf8')})
            methods.append({'type':name,**method,'sourceSha256':sha(pe.raw),
                'fileOffset':pe.pe.get_offset_from_rva(begin),'spanSha256':sha(raw),'bytesHex':raw.hex(),
                'regionScope':'PE unwind region containing method entry; chained/hot-cold continuation outside this region is not claimed complete',
                'literals':literals,'disassembly':[f'{ins.address-pe.base:08x} {ins.bytes.hex()} {ins.mnemonic} {ins.op_str}' for ins in instructions]})
    result={'schema':1,'GameAssembly':{'sha256':sha(pe.raw),'path':str(pe.path)},
        'metadata':{'sha256':sha(meta.raw),'path':str(meta.path),'version':39},
        'methods':methods,'scope':'Original bounded static code, no game process access/execution. Literal references and method bytes proved; complete controller behavior requires interpreting the actual branches/calls.'}
    write(OUT/'evidence/native-code.json',encoded(result))
    manifest=json.loads((OUT/'manifest.json').read_bytes())
    manifest['nativeCode']='evidence/native-code.json'
    manifest['outputs']=[o for o in manifest['outputs'] if o['path']!='evidence/native-code.json']
    raw=encoded(result);manifest['outputs'].append({'path':'evidence/native-code.json','sha256':sha(raw),'bytes':len(raw)})
    write(OUT/'manifest.json',encoded(manifest))
    print(json.dumps({'nativeMethods':len(methods),'literalMatches':sum(len(m['literals']) for m in methods)}))


def seal():
    manifest=json.loads((OUT/'manifest.json').read_bytes())
    if (OUT/'audio/graph.json').exists():
        graph=json.loads((OUT/'audio/graph.json').read_bytes())
        manifest['audio']={'graph':'audio/graph.json','eventCount':len(graph['events']),
            'decodedMediaCount':len(graph['decodedMedia']),'successStateEvent':1515293301,
            'rewardsStartEvent':569427102,'continueDefaultEvent':674417274,
            'displayOnlyVictoryEvent':3083728376,'missingMedia':graph['missingMedia']}
    if (OUT/'evidence/native-code.json').exists():manifest['nativeCode']='evidence/native-code.json'
    manifest['outputs']=[{'path':p.relative_to(OUT).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())}
        for p in sorted(OUT.rglob('*')) if p.is_file() and p.name!='manifest.json']
    write(OUT/'manifest.json',encoded(manifest))
    summary={'schema':1,'manifestSha256':sha((OUT/'manifest.json').read_bytes()),
        'files':len(manifest['outputs'])+1,'payloadBytes':sum(o['bytes'] for o in manifest['outputs']),
        'sources':len(manifest['sources']),'sprites':len(manifest['sprites']),
        'screens':list(manifest['screens']),'audio':manifest.get('audio'),
        'writeScope':['assets/smart-run-native-rewards/**','work/smart-run-native-rewards/**'],
        'gameOrAccountRequests':0,'buildDistWrites':0,'fontCopies':0}
    write(WORK/'extraction-summary.json',encoded(summary))
    print(json.dumps(summary))


def contact_sheet():
    from PIL import Image, ImageDraw, ImageFont
    manifest=json.loads((OUT/'manifest.json').read_bytes())
    font=ImageFont.truetype(str(OUT/'../quest-toast-native/fonts/TradeGothicLTCom-BdCn20.ttf'),18)
    sheet=Image.new('RGBA',(1280,1410),(10,18,28,255));draw=ImageDraw.Draw(sheet)
    draw.text((18,12),'ORIGINAL MISSION VICTORY / REWARDS — EXTRACTED PIXEL CONTACT SHEET',font=font,fill='white')
    draw.text((18,36),'Raw source crops; thumbnail display only. Borders, tints, mirrors and layout remain native manifest inputs.',font=font,fill='#9ddbea')
    for i,sprite in enumerate(manifest['sprites']):
        x=18+(i%5)*254;y=76+(i//5)*218
        draw.text((x,y),sprite['id'],font=font,fill='white')
        draw.text((x,y+20),f"{sprite['size']}  LRTB {sprite['bordersLTRB']}",font=font,fill='#7fa7bb')
        image=Image.open(OUT/sprite['path']).convert('RGBA');image.thumbnail((230,160))
        sheet.alpha_composite(image,(x,y+46))
    buf=io.BytesIO();sheet.save(buf,'PNG');write(WORK/'pixel-contact-sheet.png',buf.getvalue())


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,default=CACHE)
    p.add_argument('--init-pins',action='store_true')
    p.add_argument('--select-matched-revisions',action='store_true')
    p.add_argument('--audio',action='store_true')
    p.add_argument('--extend-audio-pins',action='store_true')
    p.add_argument('--native-proof',action='store_true')
    p.add_argument('--seal',action='store_true')
    p.add_argument('--contact-sheet',action='store_true')
    p.add_argument('--audio-source',type=Path,default=Path.home()/'AppData/Local/Temp/Electronic Arts/SWGoH/Progressive/Audio')
    p.add_argument('--wwiser',type=Path,default=Path(r'C:/Users/drhoo/Documents/Codex/2026-12-04/pleas/outputs/swgoh-browser/work/audio-tools/wwiser-master/wwiser.py'))
    p.add_argument('--vgmstream',type=Path,default=Path(r'C:/Users/drhoo/Documents/Codex/2026-12-04/pleas/outputs/swgoh-browser/work/audio-tools/vgmstream/vgmstream-cli.exe'))
    args=p.parse_args()
    if args.init_pins: init_pins(args.cache)
    elif args.select_matched_revisions: select_matched_revisions(args.cache)
    elif args.audio: extract_audio(args.audio_source,args.wwiser,args.vgmstream,args.extend_audio_pins)
    elif args.native_proof: native_proof()
    elif args.seal: seal()
    elif args.contact_sheet: contact_sheet()
    else: build(args.cache)
