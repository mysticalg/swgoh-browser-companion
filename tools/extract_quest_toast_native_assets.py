"""Export only referenced quest-toast assets from pinned local Unity bundles.

uv run --with UnityPy --with fonttools python tools/extract_quest_toast_native_assets.py
No network/game requests. Writes only assets/quest-toast-native and work/quest-toast-native.
All int64 Unity path IDs are serialized as strings. Original inputs are read-only.
"""
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'assets/quest-toast-native'
WORK = ROOT / 'work/quest-toast-native'
SPRITES = ('toast_bg_standard', 'toast_bg_completed', 'toast_bg_burst',
           'checkmark_complete', 'checkmark_complete_blue',
           'progress_bar_frame', 'progress_bar_fill', 'progress_bar_full')
DEPENDENCIES = {
    'shared_uicontainer/e4f12010506381000000000000000000/__data': 'a178e7449fa59f046ae0844cbe66f6c5bca6c5f2b048f433220eb68e21627c3d',
    'shared_uicontainer/f2235a57d34f81000000000000000000/__data': '2931e9537a0ee13b426d35508c2bb3cb86a02be670a0a49c26d823f94214b5f1',
    'shared_resourcecontainer/6384382a935f51000000000000000000/__data': 'c23189d63c073554ab9d01869e735320ae89605ec720f7a0cc4e96aeaf303a81',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def clean(value, key=''):
    if isinstance(value, dict): return {k: clean(v, k) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [clean(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return '+Infinity' if value > 0 else '-Infinity' if value < 0 else 'NaN'
    if isinstance(value, int) and (key in ('m_PathID', 'pathId') or abs(value) > 2**53): return str(value)
    return value


def json_bytes(value):
    return (json.dumps(clean(value), indent=2, allow_nan=False)+'\n').encode('utf8')


def safe_write(path, data):
    path = path.resolve()
    if not any(path.is_relative_to(r.resolve()) for r in (PACKAGE, WORK)):
        raise ValueError('Output is outside the two exclusively owned directories')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def streamed_frames(words):
    """Unity StreamedClip: time/count, then index + four cubic coefficients.

    Original words are also exported, including boundary sentinel frames.
    For a channel key, value(dt)=((coeff[0]*dt+coeff[1])*dt+coeff[2])*dt+coeff[3].
    """
    raw = struct.pack('<'+'I'*len(words), *words); offset = 0; frames = []
    while offset < len(raw):
        if offset+8 > len(raw): raise ValueError('Truncated streamed frame')
        time, count = struct.unpack_from('<fi', raw, offset); offset += 8
        if count < 0 or offset+count*20 > len(raw): raise ValueError('Invalid streamed key count')
        keys = []
        for _ in range(count):
            index, *coefficients = struct.unpack_from('<i4f', raw, offset); offset += 20
            keys.append({'index': index, 'coefficients': coefficients, 'value': coefficients[3]})
        frames.append({'time': time, 'keys': keys})
    return frames


def binding_properties(trees):
    result = {}
    def walk(value, prefix=''):
        if not isinstance(value, dict): return
        for key, child in value.items():
            name = prefix+'.'+key if prefix else key
            result[zlib.crc32(name.encode())] = name
            if isinstance(child, dict): walk(child, name)
    for tree in trees: walk(tree)
    return result


def animation(tree, properties):
    muscle = tree['m_MuscleClip']; clip = muscle['m_Clip']['data']
    stream = clip['m_StreamedClip']; dense = clip['m_DenseClip']; constants = clip['m_ConstantClip']['data']
    bindings = tree['m_ClipBindingConstant']['genericBindings']
    if any(b['typeID'] != 114 for b in bindings):
        raise ValueError('Unexpected non-scalar/non-UI animation binding')
    if len(bindings) != stream['curveCount']+dense['m_CurveCount']+len(constants):
        raise ValueError('Animation channel layout differs')
    frames = streamed_frames(stream['data'])
    channels = []
    for index, binding in enumerate(bindings):
        row = {'index': index, 'binding': binding,
               'property': properties.get(binding['attribute']),
               'storage': 'streamed' if index < stream['curveCount'] else
                   'dense' if index < stream['curveCount']+dense['m_CurveCount'] else 'constant'}
        if row['storage'] == 'streamed':
            row['keys'] = [{'time': f['time'], **key} for f in frames for key in f['keys'] if key['index'] == index]
        elif row['storage'] == 'constant':
            row['value'] = constants[index-stream['curveCount']-dense['m_CurveCount']]
        channels.append(row)
    return {'name': tree['m_Name'], 'start': muscle['m_StartTime'], 'stop': muscle['m_StopTime'],
            'sampleRate': tree['m_SampleRate'], 'loop': muscle['m_LoopTime'],
            'streamed': {'words': stream['data'], 'curveCount': stream['curveCount'], 'frames': frames},
            'dense': dense, 'constants': constants, 'channels': channels,
            'events': tree['m_Events'],
            'unresolvedPropertyHashes': [b['attribute'] for b in bindings if b['attribute'] not in properties]}


def wwise_hash(name):
    value = 2166136261
    for byte in name.lower().encode('ascii'): value = ((value*16777619)^byte) & 0xffffffff
    return value


def sound_inventory(audio_root, event_names):
    """Read installed package HIRC tables; never substitute unrelated media.

    The inspected installation lacks all five requested events. A future event
    match is reported as requiring action/media resolution, never auto-exported.
    """
    sources = []; matches = {name: [] for name in event_names}
    for path in sorted(audio_root.glob('*.pck')):
        raw = path.read_bytes(); banks = []; position = 0
        while True:
            start = raw.find(b'BKHD', position)
            if start < 0: break
            position = start+4; at = start; bank = {'offset': start, 'events': []}
            while at+8 <= len(raw):
                tag = raw[at:at+4]; size = struct.unpack_from('<I', raw, at+4)[0]; end = at+8+size
                if end > len(raw) or not all(32 <= c < 127 for c in tag): break
                if tag == b'BKHD' and at != start: break
                if tag == b'BKHD' and size >= 8:
                    bank['version'], bank['bankId'] = struct.unpack_from('<II', raw, at+8)
                if tag == b'HIRC':
                    count = struct.unpack_from('<I', raw, at+8)[0]; cursor = at+12
                    for _ in range(count):
                        kind, length, oid = struct.unpack_from('<BII', raw, cursor)
                        if length < 4 or cursor+5+length > end: raise ValueError('Invalid HIRC object')
                        if kind == 4:
                            bank['events'].append(oid)
                            for name in event_names:
                                if wwise_hash(name) == oid:
                                    matches[name].append({'path': str(path), 'bankOffset': start, 'eventId': oid})
                        cursor += 5+length
                    if cursor != end: raise ValueError('HIRC chunk not completely parsed')
                at = end
            banks.append(bank)
        sources.append({'path': str(path), 'sha256': sha(raw), 'bytes': len(raw), 'banks': banks})
    return {'hashAlgorithm': 'Wwise lowercase ASCII FNV-1 multiply then xor, uint32',
            'sources': sources,
            'events': [{'name': name, 'id': wwise_hash(name), 'matches': matches[name],
                        'status': 'event-found-action-media-unresolved' if matches[name] else 'not-in-inspected-installed-banks'}
                       for name in sorted(event_names)],
            'decodedAudio': [], 'gap': 'No matching quest-toaster Event HIRC object in the five installed .pck files; downloaded UI sound bank not supplied/found in inspected named cache roots. No unrelated cue or soundtrack exported.'}


def nine_slice(image, size, border):
    from PIL import Image
    left, right, top, bottom = border
    if size[0] < left+right or size[1] < top+bottom: raise ValueError('Destination smaller than fixed borders')
    source_x = (0, left, image.width-right, image.width)
    source_y = (0, top, image.height-bottom, image.height)
    target_x = (0, left, size[0]-right, size[0]); target_y = (0, top, size[1]-bottom, size[1])
    result = Image.new('RGBA', size)
    for y in range(3):
        for x in range(3):
            box = (source_x[x], source_y[y], source_x[x+1], source_y[y+1])
            dest = (target_x[x], target_y[y], target_x[x+1], target_y[y+1])
            if dest[2] == dest[0] or dest[3] == dest[1]: continue
            tile = image.crop(box).resize((dest[2]-dest[0], dest[3]-dest[1]), Image.Resampling.BILINEAR)
            result.paste(tile, dest[:2])
    return result


def build(cache, audio_root):
    import UnityPy
    from fontTools.ttLib import TTFont
    from PIL import Image, ImageDraw, ImageFont
    evidence = json.loads((ROOT/'work/quest-overlay/native-toast-metadata.json').read_text())
    pins = {Path(b['path']).relative_to(cache).as_posix(): b['sha256'] for b in evidence}
    pins.update(DEPENDENCIES)
    sources = []; loaded = {}
    for relative, digest in pins.items():
        path = cache/relative; raw = path.read_bytes()
        if sha(raw) != digest: raise ValueError('Pinned source changed: '+str(path))
        env = UnityPy.load(str(path)); objects = {o.path_id: o for o in env.objects}
        loaded[relative] = (env, objects)
        serialized = {o.assets_file.name: o.assets_file for o in env.objects}
        sources.append({'id': relative, 'path': str(path), 'sha256': digest, 'bytes': len(raw),
                        'cabs': sorted({o.assets_file.name for o in env.objects}),
                        'externals': {name: [x.path for x in f.externals] for name,f in serialized.items()},
                        'containers': list(env.container)})
    ui_ids = list(DEPENDENCIES)[:2]; resource_id = list(DEPENDENCIES)[2]
    view_id = next(k for k in pins if k.startswith('challengetoastui_view/1fff'))
    manifest = {'schema': 1, 'scope': 'LOCAL integration review only; original native assets. No public release or app integration.',
        'revisionPolicy': 'Explicit hash-pinned source set from prior evidence; active runtime revision unknown. Selected geometry and pixel hashes compared across both local shared UI revisions.',
        'decoder': {'UnityPy': UnityPy.__version__, 'textureOrientation': 'UnityPy image top-left; NGUI atlas x/y rectangles are top-left. Original RGBA preserved; no color matching or alpha premultiplication.'},
        'sources': sources, 'sprites': [], 'fonts': [], 'materials': [], 'outputs': [], 'gaps': []}
    def output(relative, data):
        safe_write(PACKAGE/relative, data)
        manifest['outputs'].append({'path': relative, 'bytes': len(data), 'sha256': sha(data)})
    def pointer(row, pid):
        return {'source': row, 'pathId': str(pid)}
    output('.gitattributes', b'*.json text eol=lf\n*.html text eol=lf\n.gitattributes text eol=lf\n*.png binary\n*.ttf binary\n*.otf binary\n')
    image_cache = {}; sprite_images = {}
    for name in SPRITES:
        variants = []
        for source in ui_ids:
            _, objects = loaded[source]
            atlas_id = -5383612128047702067 if name.startswith(('toast', 'checkmark')) else -3876598707914989183
            atlas = objects[atlas_id].read_typetree()
            sprite = next(s for s in atlas['mSprites'] if s['name'] == name)
            material_id = atlas['material']['m_PathID']; material = objects[material_id].read_typetree()
            slots = material['m_SavedProperties']['m_TexEnvs']
            texture_id = next(v['m_Texture']['m_PathID'] for k, v in slots if k == '_MainTex')
            if (source, texture_id) not in image_cache:
                image_cache[(source, texture_id)] = objects[texture_id].read().image.convert('RGBA')
            image = image_cache[(source, texture_id)]
            rect = [sprite[k] for k in ('x', 'y', 'width', 'height')]; x, y, w, h = rect
            if x < 0 or y < 0 or x+w > image.width or y+h > image.height: raise ValueError('Sprite outside atlas')
            crop = image.crop((x, y, x+w, y+h))
            variant = {'atlas': pointer(source, atlas_id), 'material': pointer(source, material_id),
                       'texture': pointer(source, texture_id), 'textureSize': list(image.size),
                       'atlasRgbaSha256': sha(image.tobytes()), 'rect': rect, 'spriteMetadata': sprite,
                       'cropRgbaSha256': sha(crop.tobytes())}
            variants.append(variant)
            if source == ui_ids[0]:
                sprite_images[name] = crop
                buffer = io.BytesIO(); crop.save(buffer, 'PNG'); output('sprites/'+name+'.png', buffer.getvalue())
        if variants[0]['spriteMetadata'] != variants[1]['spriteMetadata'] or variants[0]['cropRgbaSha256'] != variants[1]['cropRgbaSha256']:
            raise ValueError('Shared UI revisions differ for '+name+'; explicit separate package needed')
        x, y, w, h = variants[0]['rect']; tw, th = variants[0]['textureSize']; sm = variants[0]['spriteMetadata']
        manifest['sprites'].append({'id': name, 'path': 'sprites/'+name+'.png', 'size': [w,h],
            'bordersLTRB': [sm[k] for k in ('borderLeft','borderRight','borderTop','borderBottom')],
            'paddingLTRB': [sm[k] for k in ('paddingLeft','paddingRight','paddingTop','paddingBottom')],
            'uvTopLeft': [x/tw,y/th,(x+w)/tw,(y+h)/th],
            'uvUnityBottomLeft': [x/tw,1-(y+h)/th,(x+w)/tw,1-y/th],
            'pivot': 'Per UISprite widget mPivot, not stored on NGUI sprite rectangle; see prefab.json',
            'variants': variants})
    _, resource_objects = loaded[resource_id]
    for font_id in (-5777418815205038549, -3619015168467181621):
        font = resource_objects[font_id].read_typetree(); raw = bytes(font['m_FontData'])
        parsed = TTFont(io.BytesIO(raw)); extension = '.otf' if raw[:4] == b'OTTO' else '.ttf'
        filename = 'fonts/'+font['m_Name']+extension; output(filename, raw)
        metrics = {k:v for k,v in font.items() if k not in ('m_FontData','m_CharacterRects')}
        manifest['fonts'].append({'id': font['m_Name'], 'path': filename, 'source': pointer(resource_id,font_id),
            'originalBytesSha256': sha(raw), 'unityMetrics': metrics,
            'openTypeMetrics': {'unitsPerEm': parsed['head'].unitsPerEm,
                'ascent': parsed['hhea'].ascent, 'descent': parsed['hhea'].descent, 'lineGap': parsed['hhea'].lineGap,
                'embeddingFsType': parsed['OS/2'].fsType, 'glyphCount': parsed['maxp'].numGlyphs},
            'glyphAdvances': {c: parsed['hmtx'].metrics[g] for c,g in sorted(parsed.getBestCmap().items())}})
    # Exact referenced atlas/font materials, retaining shaders and saved scalar/vector/texture properties.
    material_refs = {(ui_ids[0], str(s['variants'][0]['material']['pathId'])) for s in manifest['sprites']}
    material_refs.update((resource_id, str(f['unityMetrics']['m_DefaultMaterial']['m_PathID'])) for f in manifest['fonts'])
    for source, pid in sorted(material_refs):
        _, objects = loaded[source]
        if int(pid) in objects:
            tree = objects[int(pid)].read_typetree(); ref = tree['m_Shader']; shader = None
            if ref['m_FileID'] == 0 and ref['m_PathID'] in objects:
                shader_tree = objects[ref['m_PathID']].read_typetree()
                parsed = shader_tree.get('m_ParsedForm', {})
                shader = {'source': pointer(source, ref['m_PathID']), 'name': parsed.get('m_Name', shader_tree.get('m_Name')),
                          'propertyDefinitions': parsed.get('m_PropInfo')}
            manifest['materials'].append({'source': pointer(source,pid), 'metadata': tree,
                'resolvedShader': shader,
                'shaderGap': None if shader else 'Engine builtin shader reference; no standalone shader program exported'})
        else: manifest['gaps'].append('Unresolved material '+source+':'+pid)
    _, view_objects = loaded[view_id]
    trees = {pid: obj.read_typetree() for pid,obj in view_objects.items()
             if obj.type.name in ('MonoBehaviour','MonoScript','GameObject','Transform','PlayableDirector','AnimationClip')}
    properties = binding_properties(trees.values())
    animations = {'source': view_id, 'pathIdConvention': 'int64 strings', 'clips': [], 'timelines': []}
    prefab = {'source': view_id, 'objects': []}; sounds = set()
    for pid, tree in trees.items():
        typ = view_objects[pid].type.name
        if typ == 'AnimationClip':
            animations['clips'].append({'pathId': str(pid), **animation(tree, properties)})
        else:
            prefab['objects'].append({'pathId': str(pid), 'type': typ, 'data': tree})
            if tree.get('_properties', {}).get('eventName'): sounds.add(tree['_properties']['eventName'])
            if 'm_Tracks' in tree:
                visited = set(); tracks = []
                def walk(ref):
                    tid = ref['m_PathID']
                    if tid in visited: return
                    visited.add(tid); track = trees[tid]
                    tracks.append({'pathId': str(tid), 'data': track})
                    for child in track.get('m_Children',[]): walk(child)
                for ref in tree['m_Tracks']: walk(ref)
                timeline_clips = [c for t in tracks for c in t['data'].get('m_Clips',[])]
                animations['timelines'].append({'pathId': str(pid), 'name': tree['m_Name'],
                    'durationMode': tree['m_DurationMode'], 'storedFixedDuration': tree['m_FixedDuration'],
                    'configuredClipEnd': max((c['m_Start']+c['m_Duration'] for c in timeline_clips), default=0),
                    'tracks': tracks})
    output('animation-curves.json',json_bytes(animations)); output('prefab.json',json_bytes(prefab))
    audio = sound_inventory(audio_root, sounds)
    for event in audio['events']:
        event['uses'] = []
        for timeline in animations['timelines']:
            for track in timeline['tracks']:
                for clip in track['data'].get('m_Clips', []):
                    asset = clip['m_Asset']
                    if asset['m_FileID'] != 0: continue
                    tree = trees.get(asset['m_PathID'], {})
                    if tree.get('_properties', {}).get('eventName') == event['name']:
                        event['uses'].append({'source': view_id, 'timeline': timeline['name'],
                            'timelinePathId': str(timeline['pathId']), 'trackPathId': str(track['pathId']),
                            'clipAssetPathId': str(asset['m_PathID']), 'start': clip['m_Start'],
                            'clipDuration': clip['m_Duration'], 'trackMuted': track['data'].get('m_Muted', 0)})
    output('sound-cues.json',json_bytes(audio))
    manifest['gaps'].append(audio['gap'])
    manifest['gaps'].append('Active cached revision, native controller branch order/hold time and runtime scene composition remain unverified. Timeline clip spans are configured durations, not measured screen dwell.')
    # Every sprite occurrence retains its own actual native widget dimensions/pivot/type/color/depth.
    manifest['widgetReferences'] = [{'pathId': str(pid), 'data': tree} for pid,tree in trees.items()
        if tree.get('mSpriteName') in SPRITES]
    manifest['animation'] = {'path': 'animation-curves.json', 'clipCount': len(animations['clips']),
        'timelineCount': len(animations['timelines']), 'source': view_id,
        'propertyResolution': 'CRC32 of serialized property names matched each binding hash; unresolved hashes retained explicitly'}
    manifest['audio'] = {'path': 'sound-cues.json','eventCount':len(sounds),'decodedCueCount':0}
    # Review montage: native pixels stretched using their recorded nine-slice geometry.
    canvas = Image.new('RGBA',(980,900),(12,18,26,255)); draw = ImageDraw.Draw(canvas)
    font_path = PACKAGE/manifest['fonts'][0]['path']; title = ImageFont.truetype(str(font_path),24)
    small = ImageFont.truetype(str(font_path),18)
    draw.text((24,16),'EXTRACTED NATIVE QUEST TOAST ASSETS — LOCAL REVIEW',font=title,fill='white')
    for index, name in enumerate(SPRITES):
        column=index%2; row=index//2; x=24+column*480; y=65+row*195
        draw.text((x,y),name,font=small,fill='#bfefff')
        image=sprite_images[name]; record=next(s for s in manifest['sprites'] if s['id']==name)
        if name.startswith('toast'):
            image=nine_slice(image,(410,max(152,record['bordersLTRB'][2]+record['bordersLTRB'][3]+2)),record['bordersLTRB'])
        elif name.startswith('progress'):
            image=nine_slice(image,(346,48 if name.endswith('full') else 8),record['bordersLTRB'])
        canvas.alpha_composite(image,(x,y+26))
    buffer=io.BytesIO();canvas.save(buffer,'PNG');output('montage.png',buffer.getvalue())
    html = '''<!doctype html><meta charset="utf-8"><title>Native quest-toast asset review</title>
<style>@font-face{font-family:Native;src:url(fonts/TradeGothicLTCom-BdCn20.ttf)}
body{background:#0c121a;color:#ecf7ff;font:20px Native,sans-serif;margin:24px}img{max-width:100%;height:auto}
a{color:#8de7ff}</style><h1>Native quest-toast asset review</h1>
<p>Original extracted pixels and font. Static nine-slice review; no account data or scene integration.</p>
<img src="montage.png" width="980" height="900" alt="Eight native quest toast frames/checkmarks/progress sprites">
<p><a href="manifest.json">Provenance and metrics</a> · <a href="animation-curves.json">Original animation channels</a>
 · <a href="sound-cues.json">Verified sound event references and coverage gaps</a></p>'''
    output('preview.html', html.encode('utf8'))
    safe_write(PACKAGE/'manifest.json',json_bytes(manifest))
    safe_write(WORK/'extraction-summary.json',json_bytes({'sources':len(sources),'sprites':len(SPRITES),
        'fonts':len(manifest['fonts']), 'animationClips':len(animations['clips']),
        'timelines':len(animations['timelines']), 'soundEvents':len(sounds), 'decodedCues':0,
        'packageManifestSha256':sha((PACKAGE/'manifest.json').read_bytes())}))
    print(json.dumps({'sprites':len(SPRITES),'fonts':len(manifest['fonts']),
        'clips':len(animations['clips']),'timelines':len(animations['timelines']),'soundEvents':len(sounds),'decodedCues':0}))


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,default=Path.home()/'AppData/LocalLow/Unity/Electronic Arts_SWGoH')
    p.add_argument('--audio-root',type=Path,default=Path(r'C:/Program Files/EA Games/SWGoH/SWGoH_Data/StreamingAssets/Audio/GeneratedSoundBanks/StandaloneWindows64'))
    args=p.parse_args();build(args.cache,args.audio_root)
