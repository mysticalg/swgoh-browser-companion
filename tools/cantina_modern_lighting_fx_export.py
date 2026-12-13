"""Read-only original Home effect/attachment evidence. One serial exporter.
uv run --with UnityPy==1.25.4 python -B tools/cantina_modern_lighting_fx_export.py
"""
import json,hashlib,struct
from pathlib import Path
from extract_modern_cantina_assets import clean
from cantina_modern_runtime_support import disassemble
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'assets/cantina-modern-lighting-fx';WORK=ROOT/'work/cantina-modern-lighting-fx';GAME=Path('C:/Program Files/EA Games/SWGoH/SWGoH_Data')
BASE='62c7be0242de0be364b8dd7014bdfa59949ff4d2'
def sha(data):return hashlib.sha256(data).hexdigest()
def save(path,value):
    if not any(path.resolve().is_relative_to(p.resolve()) for p in [OUT,WORK]):raise ValueError('Outside owned FX paths')
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((json.dumps(clean(value),indent=2,allow_nan=False)+'\n').encode())
def main():
    import UnityPy
    from UnityPy.helpers import CompressionHelper
    specPath=ROOT/'assets/cantina-modern/scene-spec.json';spec=json.loads(specPath.read_bytes());home=json.loads((ROOT/'assets/cantina-modern-home-state/catalogue.json').read_bytes());proof=json.loads((ROOT/'assets/cantina-modern/source-proof.json').read_bytes());sources=[]
    for s in proof['sourceFiles']:
        if Path(s['path']).name in ['level2','sharedassets2.assets','resources.assets','globalgamemanagers.assets','globalgamemanagers']:
            if sha(Path(s['path']).read_bytes())!=s['sha256']:raise ValueError('Immutable original source changed')
            sources.append(s)
    gm=UnityPy.load(str(GAME/'globalgamemanagers.assets'));scripts={o.path_id:o.read_typetree() for o in gm.objects if o.type.name=='MonoScript'}
    inventory=[]
    for filename in ['level0','level2']:
        path=GAME/filename;env=UnityPy.load(str(path));objects={o.path_id:o for o in env.objects if o.assets_file.name==filename};gos={i:o.read_typetree() for i,o in objects.items() if o.type.name=='GameObject'};rows=[];cameras=[];renderTextures=[]
        for i,o in objects.items():
            if o.type.name=='MonoBehaviour':
                h=o.read_typetree(check_read=False);ms=scripts[h['m_Script']['m_PathID']];go=gos[h['m_GameObject']['m_PathID']]
                rows.append({'id':str(i),'nodeId':str(h['m_GameObject']['m_PathID']),'nodeName':go['m_Name'],'script':ms['m_ClassName'],'namespace':ms['m_Namespace'],'enabled':h['m_Enabled'],'activeSelf':go['m_IsActive'],'serializedSha256':sha(o.get_raw_data())})
            elif o.type.name=='Camera':
                t=o.read_typetree();cameras.append({'id':str(i),'nodeName':gos[t['m_GameObject']['m_PathID']]['m_Name'],'data':t,'serializedSha256':sha(o.get_raw_data())})
            elif o.type.name=='RenderTexture':renderTextures.append({'id':str(i),'data':o.read_typetree()})
        inventory.append({'path':str(path),'sha256':sha(path.read_bytes()),'objects':len(objects),'cameras':cameras,'renderTextures':renderTextures,'scripts':rows})
    # Complete referenced cache-rig component inventory, not just name matching.
    cache=Path(home['rig']['cachePath'])
    if sha(cache.read_bytes())!=home['rig']['cacheSha256']:raise ValueError('Home-selected rig changed')
    env=UnityPy.load(str(cache));objects={o.path_id:o for o in env.objects};localScripts={i:o.read_typetree() for i,o in objects.items() if o.type.name=='MonoScript'};gos={i:o.read_typetree() for i,o in objects.items() if o.type.name=='GameObject'};rig=[]
    for i,o in objects.items():
        if o.type.name not in ['MonoBehaviour','Camera','AudioListener']:continue
        t=o.read_typetree();ms=localScripts.get(t.get('m_Script',{}).get('m_PathID'));rig.append({'id':str(i),'type':o.type.name,'script':ms['m_ClassName'] if ms else None,'nodeName':gos[t['m_GameObject']['m_PathID']]['m_Name'],'enabled':t.get('m_Enabled'),'data':t,'serializedSha256':sha(o.get_raw_data())})
    ggm=UnityPy.load(str(GAME/'globalgamemanagers'));q=next(o for o in ggm.objects if o.type.name=='QualitySettings');qt=q.read_typetree();quality={'id':str(q.path_id),'byteOffset':q.byte_start,'serializedSha256':sha(q.get_raw_data()),'currentQualityAuthored':qt['m_CurrentQuality'],'profiles':[{'name':r['name'],'softParticles':r['softParticles']} for r in qt['m_QualitySettings']]}
    if quality['profiles']!=[{'name':'Fastest','softParticles':False}] or qt['m_CurrentQuality']!=0:raise ValueError('Original authored soft-particle branch changed')
    resources=UnityPy.load(str(GAME/'resources.assets'));o=next(o for o in resources.objects if o.assets_file.name=='resources.assets' and o.path_id==824);shader=o.read();raw=CompressionHelper.decompress_lz4(bytes(shader.compressedBlob),shader.decompressedLengths[0][0]);count=struct.unpack_from('<I',raw)[0];entries=[struct.unpack_from('<III',raw,4+i*12) for i in range(count)];cursor=0;programs=[]
    while True:
        at=raw.find(b'DXBC',cursor)
        if at<0:break
        size=struct.unpack_from('<I',raw,at+24)[0]
        if not 32<=size<=len(raw)-at:raise ValueError('Native bytecode bounds')
        code=raw[at:at+size];ix=next(i for i,(a,b,_) in enumerate(entries) if a<=at<a+b);text=b'\n'.join(s.rstrip() for s in disassemble(code).splitlines())+b'\n';path=WORK/'shaders'/f'824-{ix}.d3dasm.txt';path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(text);programs.append({'blobIndex':ix,'offset':at,'bytes':size,'dxbcSha256':sha(code),'assembly':path.relative_to(ROOT).as_posix(),'assemblySha256':sha(text)});cursor=at+size
    shaderSpec=next(s for s in spec['shaders'] if s['id']=='resources.assets:824');passData=shaderSpec['parsedForm']['m_SubShaders'][0]['m_Passes'][0]
    draws=[d for d in spec['renderers'] if d['id'] in ['3695','3723']];mats=[m for m in spec['materials'] if m['id'] in ['sharedassets2.assets:53','sharedassets2.assets:54']];nodes={n['id']:n for n in spec['nodes']};chains=[]
    for d in draws:
        if not d['authoredVisible'] or d['staticBatched'] or not d['native']['m_Enabled']:raise ValueError('Unproved effect visibility/space')
        chain=[];node=nodes[d['nodeId']]
        while node:chain.append(node);node=nodes.get(node['parentId'])
        chains.append({'rendererId':d['id'],'nodes':chain})
    texture=next(t for t in spec['textures'] if t['id']=='sharedassets2.assets:278');texture={**texture,'packagePath':'assets/cantina-modern/'+texture['path']}
    if sha((ROOT/texture['packagePath']).read_bytes())!=texture['pngSha256'] or texture['metadata']['m_MipCount']!=1:raise ValueError('Source texture changed')
    sceneScripts=[r for i in inventory for r in i['scripts']];suspicious=[r for r in sceneScripts+rig if any(k in (r.get('script') or '').lower() for k in ['bloom','blur','tonemap','colorgrad','postprocess','imageeffect'])]
    if suspicious:raise ValueError('Unexpected attached postprocessing needs separate source trace')
    result={'schema':1,'baseCommit':BASE,'sceneBaseCommit':'1e21851b8f3f6ac8711b7c41db4c126d496114c5','runtimeCommit':'b9040af366bb75357cfdc731f08c863859b8fe28','sceneSpecSha256':sha(specPath.read_bytes()),'sourceFiles':sources,'sceneInventory':inventory,'homeRig':{'path':str(cache),'sha256':sha(cache.read_bytes()),'components':rig,'selection':'Original source-selected constructor-default rig, conditional scope from 262; not current live state'},'postprocessingFinding':{'attachedBloomBlurToneMapGrade':[],'renderTexturesInInspectedScenes':sum(len(i['renderTextures']) for i in inventory),'claim':'No authored attachment in inspected Main/Home scenes or selected Home rig. No native bloom pipeline is established by these originals. Runtime-added components/command buffers or later compositor operations remain unobserved; this is not a universal negative.'},'qualitySettings':quality,'shader':{'id':shaderSpec['id'],'name':shaderSpec['name'],'serializedSha256':sha(o.get_raw_data()),'decompressedBlobSha256':sha(raw),'pass':passData,'programs':programs,'supportedVariant':{'vertexBlob':2,'fragmentBlob':6,'keywords':[],'softParticles':False},'unsupportedVariant':{'vertexBlob':3,'fragmentBlob':7,'keyword':'SOFTPARTICLES_ON','requiredMissingInput':'Original active scene depth texture/projection-Z params/depth-fade state; no synthetic depth fade supplied'}},'materials':mats,'renderers':draws,'meshes':[m for m in spec['meshes'] if m['id'] in [d['mesh'] for d in draws]],'texture':texture,'hierarchies':chains,'equations':{'uv':'uv0 * _MainTex_ST.xy + _MainTex_ST.zw','sourceRGBA':'2 * vertexCOLOR0 * _TintColor * sample(_MainTex,uv)','rgbBlend':'source.rgb * source.a + destination.rgb','alphaMask':'ColorMask14=RGB only, retain destination alpha; equivalent separate blend alpha source0/destination1','animation':'No time uniform, controller or animation component attached along these authored effect-node chains; update is deliberately a no-op. Parent retains node/hologram/content motion ownership.'},'inputBoundary':{'softParticles':'Require explicit false, backed by authored only-quality default or parent-confirmed keyword state. Unknown/true rejects.','missingColor':'The two compressed original meshes have no exported COLOR0 stream. Require explicit parent missing-COLOR0 RGBA input. Native engine filler value is not recovered here; white is a labelled fixture input, not an observed native runtime value.','textureDomain':'Original PNG decoded without color conversion/premultiplication; NoColorSpace sampler; shader output before parent transfer remains source-domain.','output':'Parent output policy preserved. No tone mapping, light boost, global exposure or fog override.'},'limitations':['No bloom/blur/tonemap/color-grade implementation is invented from visual glow','SOFTPARTICLES_ON and native depth fade are unsupported','Native missing vertex COLOR0 engine filler/current keyword values are not observed','Campaign/Era content and node animation are untouched','This shader/presentation comparison is not full native final-output parity']}
    from cantina_modern_home_state_probe import Metadata
    from cantina_modern_content_probe import fields
    from cantina_modern_home_state_output import enum_value
    metadata=Metadata();enums=[]
    for i in range(metadata.s[19][2]):
        t=metadata.type(i)
        if t['name'] not in ['ColorWriteMask','BlendMode','CullMode'] or t['namespace']!='UnityEngine.Rendering':continue
        rows=[]
        for f in fields(metadata,i):
            if f['name'] in ['value__']:continue
            rows.append({'name':f['name'],**enum_value(metadata,f['index'])})
        enums.append({'type':t,'values':rows})
    result['renderStateEnums']={'sourcePath':str(metadata.path),'sourceSha256':sha(metadata.raw),'enums':enums}
    save(OUT/'catalogue.json',result);print(json.dumps({'targets':[d['id'] for d in draws],'shader':shaderSpec['name'],'postprocessAttachments':len(suspicious),'catalogueSha256':sha((OUT/'catalogue.json').read_bytes())}))
if __name__=='__main__':main()
