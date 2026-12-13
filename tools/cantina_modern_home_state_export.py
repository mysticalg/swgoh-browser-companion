"""Serial, read-only home defaults/rig/scene-lighting catalogue.
uv run --with UnityPy==1.25.4 --with pefile --with capstone --with unicorn python -B tools/cantina_modern_home_state_export.py
"""
import json,struct,hashlib
from pathlib import Path
from cantina_modern_home_state_probe import ROOT,WORK,GAME,Metadata,NativePE,excerpt,dump,sha
from extract_modern_cantina_assets import catalogue,cache_version,CACHE,clean
OUT=ROOT/'assets/cantina-modern-home-state'
BASE='ea0b689364f9008b530dc419dd5b2be094bdd311'

def save(name,value):
    p=(OUT/name).resolve()
    if not p.is_relative_to(OUT.resolve()):raise ValueError('Outside owned catalogue')
    p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((json.dumps(clean(value),indent=2,allow_nan=False)+'\n').encode())

def source_literal(meta,pe,slot):
    value=struct.unpack('<Q',pe.read(slot,8))[0]
    if value>>29!=5:raise ValueError('Not an original string literal usage')
    index=(value&0x1fffffff)>>1
    if not 0<=index<meta.s[0][2]-1:raise ValueError('Literal outside v39 offset table')
    a,b=struct.unpack_from('<2I',meta.raw,meta.s[0][0]+index*4)
    if not 0<=b-a<=256 or b>meta.s[1][1]:raise ValueError('Unbounded literal refused')
    raw=meta.raw[meta.s[1][0]+a:meta.s[1][0]+b]
    return {'slotRva':hex(slot),'encodedUsage':hex(value),'literalIndex':index,'metadataByteOffset':meta.s[1][0]+a,'utf8Hex':raw.hex(),'value':raw.decode()}

def original_numeric(pe):
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_64
    from unicorn.x86_const import UC_X86_REG_RCX,UC_X86_REG_RDX,UC_X86_REG_R8,UC_X86_REG_RSP,UC_X86_REG_XMM1,UC_X86_REG_RAX
    vm=Uc(UC_ARCH_X86,UC_MODE_64);base=pe.base
    vm.mem_map(base+0x17b0000,0x2000);vm.mem_write(base+0x17b0fa0,pe.read(0x17b0fa0,0x70))
    literal=0x17b0fb3+8+0x3bb4331;page=literal&~4095
    vm.mem_map(base+page,4096);vm.mem_write(base+literal,pe.read(literal,4))
    ram=0x10000000;vm.mem_map(ram,0x10000);yaw=[]
    for value in [-.25,0,.25,.5,.75,1,1.25]:
        vm.mem_write(ram+0x48,b'\1');vm.mem_write(ram+0x4c,struct.pack('<2f',-35,35));vm.reg_write(UC_X86_REG_RCX,ram);vm.reg_write(UC_X86_REG_XMM1,struct.unpack('<I',struct.pack('<f',value))[0])
        vm.emu_start(base+0x17b0faf,base+0x17b0ff0,count=64)
        yaw.append({'normalizedScroll':value,'targetYaw':struct.unpack('<f',vm.mem_read(ram+0x60,4))[0]})
    vm.mem_map(base+0x24c2000,4096);vm.mem_write(base+0x24c2ae0,pe.read(0x24c2ae0,0x56));compare=[]
    stop=ram+0xf000
    for ap,bp,aa,ba in [(50,10,0,0),(10,50,0,0),(50,50,3,7),(50,50,7,3)]:
        vm.mem_write(ram+0x13c,struct.pack('<2i',ap,aa));vm.mem_write(ram+0x23c,struct.pack('<2i',bp,ba));vm.reg_write(UC_X86_REG_RDX,ram+0x100);vm.reg_write(UC_X86_REG_R8,ram+0x200);vm.reg_write(UC_X86_REG_RSP,ram+0xe008);vm.mem_write(ram+0xe008,struct.pack('<Q',stop));vm.emu_start(base+0x24c2ae0,stop,count=64)
        result=vm.reg_read(UC_X86_REG_RAX)&0xffffffff;result=result if result<0x80000000 else result-0x100000000
        compare.append({'priorityA':ap,'priorityB':bp,'activationA':aa,'activationB':ba,'result':result})
    return {'method':'Exact original GameAssembly arithmetic, synthetic objects, bounded Unicorn; no DLL/OS/client execution','yawRva':'0x17b0faf..0x17b0ff0','yaw':yaw,'priorityRva':'0x24c2ae0','priorityComparator':compare}

def main():
    import UnityPy
    pe=NativePE(unwind=False);meta=Metadata();spec=json.loads((ROOT/'assets/cantina-modern/scene-spec.json').read_bytes());globals=json.loads((ROOT/'assets/cantina-modern-engine-globals/catalogue.json').read_bytes())
    sources=json.loads((ROOT/'assets/cantina-modern/source-proof.json').read_bytes())['sourceFiles']
    selected=[r for r in sources if Path(r['path']).name in ('level2','sharedassets2.assets','resources.assets','globalgamemanagers.assets')]
    for r in selected:
        if sha(Path(r['path']).read_bytes())!=r['sha256']:raise ValueError('Original source changed')
    manifest,packages=catalogue();entry=packages['rotation_camera_rig'];path=CACHE/entry['name']/cache_version(entry['version'])/'__data';env=UnityPy.load(str(path));objects={o.path_id:o for o in env.objects}
    scripts={o.path_id:o.read_typetree()['m_Name'] for o in objects.values() if o.type.name=='MonoScript'};rig=[]
    for o in objects.values():
        if o.type.name not in ('GameObject','Transform','Camera','MonoBehaviour'):continue
        t=o.read_typetree();script=scripts.get(t.get('m_Script',{}).get('m_PathID'))
        if o.type.name=='MonoBehaviour' and script not in ('EnvironmentArcCameraController','CinemachineVirtualCamera','CinemachinePipeline','CinemachineBrain'):continue
        rig.append({'id':str(o.path_id),'type':o.type.name,'script':script,'serializedSha256':sha(o.get_raw_data()),'data':t})
    # Read exactly the two original constructor stores used by the named getters.
    defaults={}
    for field,offset,store,slot in [('HomeBaseEnvironment',0x11b0,0x125d396,0x58576e8),('HomeBaseTableLayout',0x11f8,0x125d414,0x5857ea0)]:
        defaults[field]={'fieldOffset':hex(offset),'storeRva':hex(store),'literal':source_literal(meta,pe,slot)};excerpt(pe,store-7,store+7)
    if defaults['HomeBaseEnvironment']['literal']['value']!='scene.home_scene' or defaults['HomeBaseTableLayout']['literal']['value']!='prefab.rotation_camera_rig':raise ValueError('Original home defaults changed')
    ui_name='homebaseui_v2_view';up=CACHE/ui_name/cache_version(packages[ui_name]['version'])/'__data';ue=UnityPy.load(str(up));uo={o.path_id:o for o in ue.objects};ui=[]
    for start in (4002755495061393309,2841512569301618374):
        ident=start
        while ident:
            o=uo[ident];t=o.read_typetree()
            if o.type.name=='GameObject':ident=next(x['component']['m_PathID'] for x in t['m_Component'] if uo[x['component']['m_PathID']].type.name=='Transform');continue
            go=uo[t['m_GameObject']['m_PathID']].read_typetree();ui.append({'id':str(ident),'name':go['m_Name'],'data':t,'serializedSha256':sha(o.get_raw_data())});ident=t['m_Father']['m_PathID']
    # Timeline root header + count/PPtr array anchored to original metadata fields.
    shared=UnityPy.load(str(GAME/'SWGoH_Data/sharedassets2.assets'));so={o.path_id:o for o in shared.objects if o.assets_file.name=='sharedassets2.assets'};gm=UnityPy.load(str(GAME/'SWGoH_Data/globalgamemanagers.assets'));ms={o.path_id:o for o in gm.objects if o.type.name=='MonoScript'}
    raw=so[739].get_raw_data();header=so[739].read_typetree(check_read=False);version,count=struct.unpack_from('<2i',raw,60)
    if len(raw)!=236 or version!=0 or count!=11:raise ValueError('Timeline prefix layout changed')
    tracks=[]
    for i in range(count):
        file,id=struct.unpack_from('<iq',raw,68+i*12)
        if file!=0:raise ValueError('Unexpected track dependency')
        o=so[id];t=o.read_typetree(check_read=False);script=ms[t['m_Script']['m_PathID']].read_typetree();tracks.append({'id':str(id),'name':t['m_Name'],'class':script['m_ClassName'],'namespace':script['m_Namespace'],'serializedSha256':sha(o.get_raw_data())})
    director=next(e for e in spec['extras'] if e['type']=='PlayableDirector')
    numeric=original_numeric(pe);dump(WORK/'native-numerical-checks.json',numeric)
    # Curated exact, instruction-aligned spans used by the report/helper.
    spans=[(0x17b0420,0x17b0730),(0x17b0990,0x17b0c60),(0x17b0fa0,0x17b1010),(0x17de500,0x17df720),(0x17eda30,0x17edb20),(0x1c700b0,0x1c70880),(0xcb7130,0xcb72f0),(0xcb72f0,0xcb74c5),(0xcb76e0,0xcb7900),(0xcb7900,0xcb7b30),(0x247eca0,0x247ef90),(0x24c0050,0x24c01f0),(0x24c2ae0,0x24c2b36),(0x24c72b0,0x24c7570)]
    spans.extend([(0x17dd680,0x17dd900),(0x17b29e0,0x17b2a00),(0x1c70880,0x1c70a05),(0x17ea2d9,0x17ea500)])
    for a,b in spans:excerpt(pe,a,b)
    index=[]
    for type_id in [2679,2700,2795,4729,12459,23268,23365,23364]:
        record=meta.methods(type_id,pe)
        record['methods']=[r for r in record['methods'] if any(k in r['name'] for k in ['ResourcesLoaded','GetLayoutName','OnRelease','cctor','Awake','ApplyRotation','RotateCamera','TriggerRotation','SetFinalCameraPosition','InitCameraRig','SetupLighting','CleanUpLighting','GlobalSettings','CameraFromPriority','GetVirtualCamera','b__30_0'])]
        index.append(record)
    dump(WORK/'method-index.json',index)
    main=next(r for r in rig if r['type']=='Camera');arc=next(r for r in rig if r['script']=='EnvironmentArcCameraController')
    output={'schema':1,'baseCommit':BASE,'runtimeCommit':'b9040af366bb75357cfdc731f08c863859b8fe28','sceneCommit':'1e21851b8f3f6ac8711b7c41db4c126d496114c5','engineGlobalsCommit':'f712b478f0224f2c82f9ec70c3ec403cc4e549c7',
        'gameAssembly':{'path':str(pe.path),'sha256':sha(pe.raw)},'metadata':{'path':str(meta.path),'sha256':sha(meta.raw),'version':39,'literalLayout':'uint32 offset table with terminal sentinel; exact UTF8 spans'},'sources':selected,
        'sceneSpecSha256':sha((ROOT/'assets/cantina-modern/scene-spec.json').read_bytes()),'constructorDefaults':defaults,
        'rig':{'requestedKey':'prefab.rotation_camera_rig','package':entry,'catalogueSha256':manifest['sha256'],'cachePath':str(path),'cacheSha256':sha(path.read_bytes()),'records':rig,
            'embeddedComparison':'Same named native TRS, lens, priorities and arc settings as resources.assets embedded rig used by b904; cache has its own original object IDs','originalActiveSelf':False,'entryActivationRva':'0x17def45'},
        'uiParents':{'sourcePackage':ui_name,'cachePath':str(up),'cacheSha256':sha(up.read_bytes()),'sceneRootGameObjectId':'4002755495061393309','environmentMarkerTransformId':'2841512569301618374','authoredChains':ui,'runtimeMountNotObserved':True},
        'homeEntry':{'resourcesLoadedRva':'0x17de500','lightingSetupCallRva':'0x17de7a0','rigParentingCallRva':'0x17deff9','scrollField':'HomeBaseView._scrollBarValue','scrollInitialValue':.5,'scrollInitializerRva':'0x17edb0a','scrollReadRva':'0x17df058','rotateCallRva':'0x17df060','triggerRotationRva':'0x17df077','selectionScope':'Conditional original constructor-default resources-loaded home entry; not live/current state attestation'},
        'cameraPolicy':{'priorityComparatorRva':'0x24c2ae0','priorityFieldOffset':'0x3c','activationFieldOffset':'0x40','order':'descending priority; descending activation ID for equal priority','brainSelectionRva':'0x247eca0','layerFilter':'first sorted camera whose GameObject layer is in output camera culling mask','extraCameraOrOverrideSelectionUnproved':True,'coldDefaultVcamName':'VCam_ArcMain','yawFormula':'clamp((1-scroll)*minYaw+scroll*maxYaw,minYaw,maxYaw)','yawSpace':'rotation about world up from Awake-captured horizontal initialForward; descriptor is source-native authored parent frame','lookAt':None,'follow':None,'syntheticOrbitTarget':None,'aspectInput':'caller viewport width/height; preserved vertical source lens; no fitted aspect-dependent pose'},
        'environmentPolicy':{'setupRva':'0x1c700b0','handleTypeTestSlotRva':'0x5862770','sceneHandleClass':'RC.SceneResourceHandle','sceneHandleTypeIndex':14007,'sceneBranchRva':'0x1c70782','sceneLookupCallRva':'0x1c7079c','transferCallRva':'0x1c707bc','transferMethod':'SceneUtil.TransferToMainGlobalSettings','transferRva':'0xcb72f0','mainSceneName':source_literal(meta,pe,0x5900890),
            'order':['remember caller active scene','lazily snapshot original main fog/ambient','read requested scene fog/ambient','apply that snapshot to main','restore caller active scene'],
            'sceneFogProfile':'scene-authored','sceneBranchCallsEnvironmentApplyFog':False,'prefabBranchApplyFogCallRva':'0x1c70725','prefabFogProfile':'environment-authored','snapshotRva':'0xcb76e0','applySnapshotRva':'0xcb7900',
            'copiedFields':['fog','fogColor','fogMode','fogDensity','fogStartDistance','fogEndDistance','ambientLight'],'restoreApi':'SceneUtil.RestoreOriginalMainGlobalSettings','restoreRva':'0xcb7230','homeReleaseRestoreOrdering':'HomeBaseView.OnRelease restores cached prefab EnvironmentComponent/ShadowComponent when present; no direct SceneUtil restore call found in that method. Broader view/scene cleanup ordering remains unproved.',
            'profiles':globals['fogProfiles'],'ambientLightSceneAuthored':spec['settings']['RenderSettings']['m_AmbientSkyColor']},
        'timeline':{'id':'sharedassets2.assets:739','name':header['m_Name'],'serializedSha256':sha(raw),'size':len(raw),'decodedPrefixBytes':200,'remainingPayloadBytes':36,'rootTracks':tracks,'director':director,'cameraSeek':'No camera track in root tracks or camera binding in this director; this is holotable_scavenger_timeline. No camera seek is derived from its initial time.'},
        'outputCameraAuthored':main['data'],'sourceEase':arc['data']['_autoRotateEase'],'nativeNumericalChecks':numeric,
        'unknowns':['GameConstants.ApplyOverrides/current values, returning-home retained scroll, user drag/focus/unlock/popup state','External/solo/timeline/brain override cameras and equal-priority activation IDs outside this pinned rig','AutoRotate/zoom coroutine execution and complete cinematic override graph; no source-selected seek invented','Runtime UI mount transforms beyond the authored identity chains','Caller ordering for restoring original main settings after home scene exit; original-main snapshot is runtime data','Final render-target/output transfer remains unproved; source camera HDR flag is false, not a swapchain capture']}
    save('catalogue.json',output)
    print(json.dumps({'homeDefault':defaults['HomeBaseEnvironment']['literal']['value'],'rigDefault':defaults['HomeBaseTableLayout']['literal']['value'],'coldScroll':.5,'sceneFogProfile':'scene-authored','timeline':header['m_Name'],'catalogueSha256':sha((OUT/'catalogue.json').read_bytes())}))

if __name__=='__main__':main()
