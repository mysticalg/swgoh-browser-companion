"""Serial original Modern Cantina scene export; never modifies installed/cache inputs.

uv run --with UnityPy==1.25.4 --with numpy==2.4.2 python -B tools/extract_modern_cantina_assets.py
Only assets/cantina-modern and work/cantina-modern are writable.
"""
import os
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','DOTNET_PROCESSOR_COUNT'):
    os.environ[_key]='1'
import hashlib
import dataclasses
import io
import json
import math
import importlib.metadata
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'assets/cantina-modern'
WORK=ROOT/'work/cantina-modern'
GAME=Path(r'C:/Program Files/EA Games/SWGoH/SWGoH_Data')
CACHE=Path(r'C:/Users/drhoo/AppData/LocalLow/Unity/Electronic Arts_SWGoH')
MANIFEST=Path(r'C:/Users/drhoo/AppData/Local/Temp/Electronic Arts/SWGoH/manifest.data')
REFERENCE_SHA='79573713dbaf7245d6e8e31dfe173c5243b14ada9ad364b810af0d2385df7945'


def sha(raw):return hashlib.sha256(raw).hexdigest()


def clean(x,key=''):
    if isinstance(x,float) and not math.isfinite(x):return 'NaN' if math.isnan(x) else 'Infinity' if x>0 else '-Infinity'
    if dataclasses.is_dataclass(x):return clean(dataclasses.asdict(x),key)
    if hasattr(x,'__attrs_attrs__'):return clean({a.name:getattr(x,a.name) for a in x.__attrs_attrs__},key)
    if isinstance(x,dict):return {str(k):clean(v,str(k)) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [clean(v) for v in x]
    if isinstance(x,int) and (key in ('m_PathID','pathId') or abs(x)>2**53):return str(x)
    if hasattr(x,'item'):return clean(x.item(),key)
    return x


def write(path,raw):
    path=path.resolve()
    if not any(path.is_relative_to(p.resolve()) for p in (OUT,WORK)):raise ValueError('Output outside reserved modern paths')
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)


def dump(path,value):write(path,(json.dumps(clean(value),separators=(',',':'),allow_nan=False)+'\n').encode())


def wire(raw):
    at=0;result=[]
    def varint():
        nonlocal at
        n=0;shift=0
        while at<len(raw) and shift<70:
            byte=raw[at];at+=1;n|=(byte&127)<<shift
            if byte<128:return n
            shift+=7
        raise ValueError('Invalid varint')
    while at<len(raw):
        tag=varint();kind=tag&7
        if kind==0:value=varint()
        elif kind in (1,5):
            size=8 if kind==1 else 4;value=raw[at:at+size];at+=size
        elif kind==2:size=varint();value=raw[at:at+size];at+=size
        else:raise ValueError('Unsupported wire field')
        if at>len(raw):raise ValueError('Truncated wire value')
        result.append((tag>>3,value))
    return result


def catalogue():
    raw=MANIFEST.read_bytes();packages={};headers={}
    for field,value in wire(raw):
        if field!=2:
            headers[str(field)]=value.decode() if isinstance(value,bytes) else value;continue
        values=wire(value);name=next(v.decode() for k,v in values if k==1)
        packages[name]={'name':name,'version':str(next(v for k,v in values if k==2)),
            'declaredDownloadBytes':next(v for k,v in values if k==3),
            'dependencies':[v.decode() for k,v in values if k==9]}
    return {'path':str(MANIFEST),'sha256':sha(raw),'headers':headers,'packageCount':len(packages)},packages


def cache_version(version):
    n=int(version);return struct.pack('<II',n>>32,n&0xffffffff).hex()+'0'*16


def matrix(tree):
    import numpy as np
    q=tree['m_LocalRotation'];x,y,z,w=(q[k] for k in 'xyzw')
    r=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]],dtype=np.float64)
    out=np.eye(4);out[:3,:3]=r@np.diag([tree['m_LocalScale'][k] for k in 'xyz'])
    out[:3,3]=[tree['m_LocalPosition'][k] for k in 'xyz'];return out


def build():
    import numpy as np
    import UnityPy
    from UnityPy.helpers.MeshHelper import MeshHandler
    if sha((WORK/'reference.png').read_bytes())!=REFERENCE_SHA:raise ValueError('Reference differs')
    manifest,packages=catalogue();sources={};envs={};files={};objects={};trees={};gaps=[]
    def load(path):
        path=Path(path).resolve()
        if str(path) in envs:return envs[str(path)]
        env=UnityPy.load(str(path));envs[str(path)]=env
        sources[str(path)]={'path':str(path),'sha256':sha(path.read_bytes()),'bytes':path.stat().st_size}
        for obj in env.objects:
            filename=obj.assets_file.name;files[filename]=obj.assets_file
            objects[(filename,obj.path_id)]=obj
        return env
    def cached(name):
        entry=packages[name];revision=cache_version(entry['version']);path=CACHE/name/revision/'__data'
        if not path.exists():raise FileNotFoundError(f'Missing referenced bundle {name}, version {entry["version"]}, Unity key {revision}')
        entry['cachePath']=str(path);entry['cacheRevision']=revision
        return load(path)
    def tree(key):
        if key not in trees:trees[key]=objects[key].read_typetree()
        return trees[key]
    def ref(origin,pointer):
        pid=int(pointer['m_PathID']);fid=int(pointer['m_FileID'])
        if not pid:return None
        filename=origin
        if fid:
            external=files[origin].externals[fid-1].path.replace('\\','/')
            filename=external.split('/')[-1]
        if (filename,pid) not in objects:
            gap={'origin':origin,'unresolvedPPtr':pointer,'targetFile':filename}
            if gap not in gaps:gaps.append(gap)
            return None
        return (filename,pid)
    def sid(key):return key[0]+':'+str(key[1])
    for name in ('level2','sharedassets2.assets','sharedassets0.assets','resources.assets','globalgamemanagers.assets','globalgamemanagers'):
        load(GAME/name)
    load(GAME/'Resources'/'unity default resources')
    load(GAME/'Resources'/'unity_builtin_extra')
    scene='level2';scene_keys=[k for k in objects if k[0]==scene]
    classic=cached('env_home_screen_cantina_01_pre');classic_file=next(iter(classic.objects)).assets_file.name
    camera_env=cached('rotation_camera_rig')
    ui_env=cached('homebaseui_v2_view');ui_file=next(iter(ui_env.objects)).assets_file.name
    gm='globalgamemanagers.assets'
    script_names={k[1]:tree(k).get('m_Name') for k,o in objects.items() if k[0]==gm and o.type.name=='MonoScript'}
    schemas={}
    for env in (classic,camera_env,ui_env):
        local={o.path_id:o for o in env.objects}
        for obj in env.objects:
            if obj.type.name!='MonoBehaviour':continue
            t=obj.read_typetree();sp=t.get('m_Script',{});script=local.get(sp.get('m_PathID'))
            if script and script.type.name=='MonoScript':schemas[script.read_typetree()['m_Name']]=obj.serialized_type.node
    nodes={};transforms={};bygo={}
    for key in scene_keys:
        typ=objects[key].type.name
        if typ=='GameObject':
            t=tree(key);nodes[key[1]]={'id':str(key[1]),'name':t['m_Name'],'activeSelf':t['m_IsActive'],'layer':t['m_Layer'],'components':[]}
        if typ=='Transform':
            t=tree(key);transforms[key[1]]=t;bygo[int(t['m_GameObject']['m_PathID'])]=key[1]
    world={};effective={}
    def world_of(tid):
        if tid not in world:
            t=transforms[tid];parent=int(t['m_Father']['m_PathID']);local=matrix(t)
            world[tid]=world_of(parent)@local if parent else local
        return world[tid]
    def active(tid):
        if tid not in effective:
            t=transforms[tid];go=int(t['m_GameObject']['m_PathID']);p=int(t['m_Father']['m_PathID'])
            effective[tid]=nodes[go]['activeSelf'] and (active(p) if p else True)
        return effective[tid]
    for go,node in nodes.items():
        tid=bygo[go];t=transforms[tid];node.update({'transformId':str(tid),'transform':t,
            'parentId':str(int(transforms[int(t['m_Father']['m_PathID'])]['m_GameObject']['m_PathID'])) if int(t['m_Father']['m_PathID']) else None,
            'worldMatrix':world_of(tid).T.flatten().tolist(),'activeInAuthoredHierarchy':active(tid)})
    for key in scene_keys:
        obj=objects[key]
        if obj.type.name!='MonoBehaviour':continue
        header=obj.read_typetree(check_read=False);name=script_names.get(int(header['m_Script']['m_PathID']),'unknown')
        record={'id':str(key[1]),'script':name,'header':header,'bytes':obj.byte_size,'nativeSha256':sha(obj.get_raw_data())}
        if name in schemas:
            try:
                record['data']=obj.read_typetree(nodes=schemas[name]);record['decode']='matching cached class schema; full byte consumption checked'
            except Exception as error:record['decodeGap']=str(error)
        else:record['decodeGap']='No compatible serialized script schema in the inspected matching-class bundles'
        go=int(header['m_GameObject']['m_PathID'])
        if go in nodes:nodes[go]['components'].append(record)
    texture_specs={};material_specs={};mesh_specs={};shader_specs={};renderer_specs=[]
    def texture(key):
        if not key:return None
        ident=sid(key)
        if ident in texture_specs:return ident
        obj=objects[key];t=tree(key)
        if obj.type.name!='Texture2D':gaps.append({'textureReference':ident,'type':obj.type.name});return None
        image=obj.read().image.convert('RGBA');buf=io.BytesIO();image.save(buf,'PNG')
        relative='textures/'+ident.replace(':','_')+'.png';write(OUT/relative,buf.getvalue())
        metadata={k:v for k,v in t.items() if k not in ('image data','m_PlatformBlob')}
        texture_specs[ident]={'id':ident,'path':relative,'name':t['m_Name'],'size':list(image.size),
            'rgbaSha256':sha(image.tobytes()),'pngSha256':sha(buf.getvalue()),'nativeSerializedSha256':sha(obj.get_raw_data()),'metadata':metadata}
        stream=t.get('m_StreamData',{})
        if stream.get('path'):
            stream_path=GAME/Path(stream['path']).name
            if stream_path.exists() and str(stream_path) not in sources:
                sources[str(stream_path)]={'path':str(stream_path),'sha256':sha(stream_path.read_bytes()),'bytes':stream_path.stat().st_size}
        return ident
    def material(key):
        if not key:return None
        ident=sid(key)
        if ident in material_specs:return ident
        t=tree(key);slots=[]
        for name,slot in t['m_SavedProperties']['m_TexEnvs']:
            tk=ref(key[0],slot['m_Texture']);slots.append({'property':name,'texture':texture(tk),'native':slot})
        sk=ref(key[0],t['m_Shader']);shader=None
        if sk:
            shader=sid(sk)
            if shader not in shader_specs:
                st=tree(sk);parsed=st.get('m_ParsedForm',{});relative='shaders/'+shader.replace(':','_')+'.unity-shader.bin'
                raw=objects[sk].get_raw_data();write(OUT/relative,raw)
                shader_specs[shader]={'id':shader,'name':parsed.get('m_Name',st.get('m_Name')),'originalSerializedPath':relative,
                    'sha256':sha(raw),'parsedForm':parsed,'note':'Original Unity shader data; no WebGL parity claimed'}
        material_specs[ident]={'id':ident,'name':t['m_Name'],'shader':shader,'native':t,'nativeSerializedSha256':sha(objects[key].get_raw_data()),'textures':slots}
        return ident
    def mesh(key):
        if not key:return None
        ident=sid(key)
        if ident in mesh_specs:return ident
        native=objects[key].read();handler=MeshHandler(native);handler.process();buffer=bytearray();attributes={}
        def append(name,values,dtype,size):
            if values is None or len(values)==0:return
            array=np.asarray(values,dtype=dtype)
            if array.ndim==2:size=array.shape[1]
            array=array.reshape(-1,size)
            data=array.tobytes();attributes[name]={'offset':len(buffer),'bytes':len(data),'itemSize':size,'count':len(array),'type':dtype}
            buffer.extend(data)
        append('position',handler.m_Vertices,'<f4',3);append('normal',handler.m_Normals,'<f4',3)
        append('uv',handler.m_UV0,'<f4',2);append('uv1',handler.m_UV1,'<f4',2)
        append('uv2',handler.m_UV2,'<f4',2);append('color',handler.m_Colors,'<f4',4)
        append('skinIndex',handler.m_BoneIndices,'<u2',4);append('skinWeight',handler.m_BoneWeights,'<f4',4)
        groups=[];start=0
        for i,triangles in enumerate(handler.get_triangles()):
            array=np.asarray(triangles,dtype='<u4').reshape(-1)+native.m_SubMeshes[i].baseVertex
            groups.append({'start':start,'count':len(array),'nativeSubMesh':i});start+=len(array)
        index=np.concatenate([np.asarray(t,dtype='<u4').reshape(-1)+native.m_SubMeshes[i].baseVertex for i,t in enumerate(handler.get_triangles())])
        if len(index) and int(index.max())>=handler.m_VertexCount:raise ValueError('Mesh index outside vertex buffer')
        attributes['index']={'offset':len(buffer),'bytes':len(index.tobytes()),'itemSize':1,'count':len(index),'type':'<u4'};buffer.extend(index.tobytes())
        relative='meshes/'+ident.replace(':','_')+'.bin';write(OUT/relative,bytes(buffer))
        mesh_specs[ident]={'id':ident,'name':native.m_Name,'path':relative,'sha256':sha(buffer),'vertexCount':handler.m_VertexCount,
            'nativeSerializedSha256':sha(objects[key].get_raw_data()),'attributes':attributes,'groups':groups,
            'bindPoses':[m.__dict__ if hasattr(m,'__dict__') else m for m in (native.m_BindPose or [])]}
        return ident
    # All original authored renderers, including disabled alternatives; loader filters active hierarchy.
    bounds_by_renderer={};skipped_renderers=[]
    for key in scene_keys:
        obj=objects[key]
        if obj.type.name not in ('MeshRenderer','SkinnedMeshRenderer'):continue
        t=tree(key);go=int(t['m_GameObject']['m_PathID']);node=nodes[go];mk=None
        if obj.type.name=='SkinnedMeshRenderer':mk=ref(scene,t['m_Mesh'])
        else:
            for component in tree((scene,go))['m_Component']:
                ck=ref(scene,component['component'])
                if ck and objects[ck].type.name=='MeshFilter':mk=ref(scene,tree(ck)['m_Mesh']);break
        if not mk:
            skipped_renderers.append({'id':str(key[1]),'nodeId':str(go),'name':node['name'],'reason':'Native renderer has no resolvable MeshFilter/mesh PPtr'})
            continue
        mid=mesh(mk);mats=[material(ref(scene,p)) for p in t['m_Materials']]
        batch=t.get('m_StaticBatchInfo',{'firstSubMesh':0,'subMeshCount':0});is_batch=batch['subMeshCount']>0
        # Unity static-batch vertices are in batch-root/world space, not renderer local space.
        batch_root=ref(scene,t.get('m_StaticBatchRoot',{'m_FileID':0,'m_PathID':0}))
        wm=world_of(batch_root[1]) if is_batch and batch_root and batch_root[0]==scene else np.eye(4) if is_batch else world_of(bygo[go])
        spec=mesh_specs[mid];first=batch['firstSubMesh'] if is_batch else 0;count=batch['subMeshCount'] if is_batch else len(spec['groups'])
        blob=(OUT/spec['path']).read_bytes();a=spec['attributes']['position'];positions=np.frombuffer(blob,dtype='<f4',count=a['count']*3,offset=a['offset']).reshape(-1,3)
        ix=spec['attributes']['index'];indices=np.frombuffer(blob,dtype='<u4',count=ix['count'],offset=ix['offset'])
        selected=np.concatenate([indices[g['start']:g['start']+g['count']] for g in spec['groups'][first:first+count]])
        vertices=positions[np.unique(selected)];ws=vertices@wm[:3,:3].T+wm[:3,3]
        bounds={'min':ws.min(axis=0).tolist(),'max':ws.max(axis=0).tolist()};bounds_by_renderer[key[1]]=bounds
        renderer_specs.append({'id':str(key[1]),'nodeId':str(go),'type':obj.type.name,'mesh':mid,'materials':mats,'native':t,
            'groups':{'first':first,'count':count},'geometryWorldMatrix':wm.T.flatten().tolist(),'staticBatched':is_batch,
            'authoredVisible':bool(t['m_Enabled'] and node['activeInAuthoredHierarchy']),'boundsNative':bounds})
    lightmaps=[]
    settings={}
    for key in scene_keys:
        if objects[key].type.name in ('RenderSettings','LightmapSettings','NavMeshSettings'):
            settings[objects[key].type.name]=tree(key)
            if objects[key].type.name=='LightmapSettings':
                for lm in tree(key)['m_Lightmaps']:lightmaps.append(texture(ref(scene,lm['m_Lightmap'])))
    extras=[]
    for key in scene_keys:
        if objects[key].type.name in ('Light','BoxCollider','CapsuleCollider','MeshCollider','Animator','Animation','PlayableDirector'):
            extras.append({'id':str(key[1]),'type':objects[key].type.name,'data':tree(key)})
    # The installed embedded arc rig is distinct from the old cached horizontal rig.
    cameras=[];camera_gos={9157};pending=[14191]
    while pending:
        tid=pending.pop();ct=tree(('resources.assets',tid))
        camera_gos.add(int(ct['m_GameObject']['m_PathID']))
        pending.extend(int(p['m_PathID']) for p in ct['m_Children'])
    for go in camera_gos:
        cameras.append({'id':str(go),'type':'GameObject','data':tree(('resources.assets',go))})
        for c in tree(('resources.assets',go))['m_Component']:
            ck=ref('resources.assets',c['component']);obj=objects[ck]
            record={'id':str(ck[1]),'type':obj.type.name,'source':sid(ck)}
            if obj.type.name=='MonoBehaviour':
                header=obj.read_typetree(check_read=False);name=script_names.get(int(header['m_Script']['m_PathID']),'unknown')
                record.update({'script':name,'data':header,'nativeSha256':sha(obj.get_raw_data())})
                if name in schemas:
                    try:record['data']=obj.read_typetree(nodes=schemas[name]);record['decode']='Matching class schema; full byte consumption checked'
                    except Exception as error:record['decodeGap']=str(error)
            else:record['data']=tree(ck)
            cameras.append(record)
    animation_records=[];animation_keys=set()
    for extra in extras:
        if extra['type']=='Animator':
            k=ref(scene,extra['data']['m_Controller'])
            if k:animation_keys.add(k)
            k=ref(scene,extra['data']['m_Avatar'])
            if k:animation_keys.add(k)
        elif extra['type']=='Animation':
            for pointer in [extra['data']['m_Animation']]+extra['data']['m_Animations']:
                k=ref(scene,pointer)
                if k:animation_keys.add(k)
    for key in list(animation_keys):
        for pointer in tree(key).get('m_AnimationClips',[]):
            k=ref(key[0],pointer)
            if k:animation_keys.add(k)
    for key in sorted(animation_keys):
        obj=objects[key];relative='animation/'+sid(key).replace(':','_')+'.unity-native.bin'
        raw=obj.get_raw_data();write(OUT/relative,raw)
        animation_records.append({'id':sid(key),'type':obj.type.name,'originalSerializedPath':relative,'sha256':sha(raw),'native':tree(key)})
    dump(OUT/'native-animation.json',animation_records)
    # Preserve original effect payloads and useful top-level timing, without
    # pretending that the review loader implements Unity's particle system.
    effects=[]
    for key in scene_keys:
        obj=objects[key]
        if obj.type.name not in ('ParticleSystem','ParticleSystemRenderer'):continue
        t=tree(key);relative='effects/'+str(key[1])+'.unity-native.bin';raw=obj.get_raw_data();write(OUT/relative,raw)
        if obj.type.name=='ParticleSystemRenderer':
            for p in t['m_Materials']:material(ref(scene,p))
        effects.append({'id':str(key[1]),'type':obj.type.name,'nodeId':str(t['m_GameObject']['m_PathID']),
            'sha256':sha(raw),'originalSerializedPath':relative,
            'nativeTimingAndRenderer':{k:v for k,v in t.items() if k not in ('m_GameObject',) and not k.endswith('Module')}})
    dump(OUT/'native-effects.json',effects)
    ui_components=[]
    local_scripts={o.path_id:o.read_typetree().get('m_Name') for o in ui_env.objects if o.type.name=='MonoScript'}
    for obj in ui_env.objects:
        if obj.type.name=='MonoBehaviour':
            t=obj.read_typetree();s=local_scripts.get(t.get('m_Script',{}).get('m_PathID'))
            if s=='HomeBaseView':ui_components.append({'script':s,'id':str(obj.path_id),'data':t})
    roots=[n for n in nodes.values() if n['parentId'] is None]
    if len(roots)!=1 or roots[0]['name']!='env_home_pre':raise ValueError('Modern source identity differs')
    def bounds_for(go):
        descendants=set();pending=[go]
        while pending:
            v=pending.pop();descendants.add(v);pending.extend(int(n['id']) for n in nodes.values() if n['parentId']==str(v))
        boxes=[r['boundsNative'] for r in renderer_specs if int(r['nodeId']) in descendants]
        if not boxes:return None
        return {'min':np.min([b['min'] for b in boxes],axis=0).tolist(),'max':np.max([b['max'] for b in boxes],axis=0).tolist()}
    marker_names=('Prop Campaign','Prop Event','Prop Era','env_campaign_table_pre','env_holotable_table_pre','home_holotable_events','home_holotable_campaign','home_patron_moncalamari_01',
        'home_wall_doorway_01','home_wall_doorway','home_door_frame_01','home_door_01','home_floor_01','home_floor_02','home_bar_floor_01')
    markers=[{'nodeId':n['id'],'name':n['name'],'worldMatrix':n['worldMatrix'],'boundsNative':bounds_for(int(n['id'])),
              'evidence':'Original node hierarchy and referenced renderer vertices; not an invented arrival coordinate'} for n in nodes.values() if n['name'] in marker_names]
    body_references=[]
    for extra in extras:
        if extra['type']!='Animator':continue
        go=int(extra['data']['m_GameObject']['m_PathID']);n=nodes[go];wm=world_of(bygo[go])
        body_references.append({'nodeId':str(go),'name':n['name'],'animatorId':extra['id'],
            'localScale':n['transform']['m_LocalScale'],'worldScale':np.linalg.norm(wm[:3,:3],axis=0).tolist(),
            'rootPositionNative':wm[:3,3].tolist(),'boundsAuthoredNative':bounds_for(go),
            'note':'Native authored geometry/bind pose, not a calibrated replacement-character scale or animated swept bound'})
    schema={'id':'modern-native-level2','preferredDefaultVariant':'modern','legacyVariantId':'classic',
        'nativeScene':'Assets/Scenes/scene.home_scene.unity','buildIndex':2,'nativeRoot':roots[0]['id'],'nativeRootName':'env_home_pre',
        'coordinateContract':{'source':'Untouched Unity local TRS and left-handed source coordinates','threeConversion':'Wrap root once in scale(1,1,-1); keep source winding metadata; do not bake legacy .72 multiplier','nativeRootScale':[1,1,1]},
        'nodes':list(nodes.values()),'renderers':renderer_specs,'meshes':list(mesh_specs.values()),'materials':list(material_specs.values()),
        'textures':list(texture_specs.values()),'shaders':list(shader_specs.values()),'lightmaps':lightmaps,'settings':settings,
        'extras':extras,'cameraRig':cameras,'cameraSource':{'file':'resources.assets','rootId':'9157','rootName':'prefab.rotation_camera_rig_embedded','runtimeSelectionVerified':False},
        'homeBaseView':ui_components,'markers':markers,'bodyReferences':body_references,'skippedRenderers':skipped_renderers,
        'nativeAnimationPath':'native-animation.json','nativeEffectsPath':'native-effects.json',
        'integration':'Scene only; no account HUD, tasks, arrivals, manual battle entry or navigation state belongs to this variant',
        'gaps':gaps+['Some installed script classes expose only a verified header; unknown controller state remains explicit.',
                    'Dynamic Jyn/era and Events card selection requires native current content state; source scene placeholders are not fabricated.',
                    'Preview is textured native geometry/lightmap review, not full native shader/particle/animation parity.']}
    dump(OUT/'scene-spec.json',schema)
    build_settings=next(tree(k) for k,o in objects.items() if k[0]=='globalgamemanagers' and o.type.name=='BuildSettings')
    dump(OUT/'source-proof.json',{'referenceSha256':REFERENCE_SHA,'sourceFiles':list(sources.values()),'catalogue':manifest,
        'exporter':{'UnityPy':importlib.metadata.version('UnityPy'),'numpy':np.__version__,'threads':1},
        'installedFileDependencies':{f:[{'path':e.path,'guid':e.guid.hex(),'type':e.type} for e in files[f].externals]
            for f in ('level2','sharedassets2.assets','resources.assets')},
        'buildSettings':{'scenes':build_settings['scenes'],'version':build_settings.get('m_Version')},
        'catalogueSelections':{k:v for k,v in packages.items() if k in ('env_home_screen_cantina_01_pre','rotation_camera_rig','homebaseui_v2_view')},
        'classicComparison':{'cacheRoot':'env.env_home_screen_cantina_01_pre','modernRoot':'env_home_pre','classicSource':str(CACHE/'env_home_screen_cantina_01_pre'/cache_version(packages['env_home_screen_cantina_01_pre']['version'])/'__data'),
            'nativeModernIdentifiers':['home_holotable_campaign','home_patron_moncalamari_01','home_holotable_events_01_mesh','Prop Era'],'modernIsDistinctInstalledScene':True},
        'discovery':{'progressive':'Audio only; GameData directory empty','libraries':'Both 16-byte Library files identify cache format only, not scene geometry','alternateHeroesUnityCache':'35 non-room UI/icon packages; no replacement room found'},
        'readOnlySources':True,'serialExporter':True})
    dump(WORK/'extraction-receipt.json',{'nodes':len(nodes),'renderers':len(renderer_specs),'visibleRenderers':sum(r['authoredVisible'] for r in renderer_specs),
        'meshes':len(mesh_specs),'textures':len(texture_specs),'materials':len(material_specs),'shaders':len(shader_specs),'root':roots[0]['name'],
        'unresolvedTextureRefs':gaps,'sceneSpecSha256':sha((OUT/'scene-spec.json').read_bytes())})
    inventory=[{'path':p.relative_to(ROOT).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())}
        for p in sorted(OUT.rglob('*')) if p.is_file() and p.name!='inventory.json']
    dump(OUT/'inventory.json',{'note':'Exact package payload inventory; this inventory excludes itself. Reference/review evidence lives in work/cantina-modern.',
        'files':inventory,'fileCount':len(inventory),'totalBytes':sum(f['bytes'] for f in inventory)})
    print(json.dumps({'nodes':len(nodes),'renderers':len(renderer_specs),'meshes':len(mesh_specs),'textures':len(texture_specs),'materials':len(material_specs)}))


if __name__=='__main__':build()
