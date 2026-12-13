"""Own-NPC source curves -> bounded original Unity Animator CPU -> pose table.
uv run --with pefile --with unicorn --with capstone python -B tools/cantina_modern_npc_playback_export.py
All output is confined to this milestone; the other checkout is git-read only.
"""
import hashlib,json,math,os,struct,subprocess
from pathlib import Path
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
from cantina_modern_npc_playback_oracle import AnimatorCPU,SOURCE_HELPERS,ENGINE_HASH
from cantina_modern_runtime_support import clip_channels

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'assets/cantina-modern-npc-playback'
WORK=ROOT/'work/cantina-modern-npc-playback'
PATRONS=Path('C:/Users/drhoo/Documents/Codex/2026-12-12/swgoh-cantina-patrons')
HELPER_COMMIT='4958ec83079fcf0995979e5b15b799c4ec595301'
BASE='f712b478f0224f2c82f9ec70c3ec403cc4e549c7'
sha=lambda raw:hashlib.sha256(raw).hexdigest()
f=lambda v:struct.unpack('<f',struct.pack('<f',v))[0]

def write(path,raw):
    if not any(path.resolve().is_relative_to(p.resolve()) for p in (OUT,WORK)):raise ValueError('Outside owned output')
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)

def dump(path,value):write(path,(json.dumps(value,separators=(',',':'),allow_nan=False)+'\n').encode())

def sample(c,t):
    if c['kind']=='constant':return c['value']
    if c['kind']=='dense':
        x=f(f(t-c['begin'])*c['rate']);i=math.trunc(x);alpha=f(x-i);v=c['values'];lo=max(0,min(len(v)-1,i));hi=max(0,min(len(v)-1,i+1))
        return f(v[lo]+f(f(v[hi]-v[lo])*alpha))
    keys=c['keys'];k=keys[0]
    for row in keys:
        if row[0]>t:break
        k=row
    dt=f(max(0,t-k[0]));return f(f(f(f(f(k[1]*dt)+k[2])*dt)+k[3])*dt+k[4])

def source_input(clip,names,t):
    values=[sample(c,t) for c in clip_channels(clip)];scalars={};muscles=[0.]*95;offset=0
    for b in clip['m_ClipBindingConstant']['genericBindings']:
        width={1:3,2:4,3:3,4:3}.get(b['attribute'],1) if b['typeID']==4 else 1
        if b['typeID']==95 and b['customType']==8:
            info=names[str(b['attribute'])];scalars[info['name']]=values[offset]
            if info['muscleIndex']>=0:muscles[info['muscleIndex']]=values[offset]
        offset+=width
    if offset!=len(values):raise ValueError('Native scalar/binding layout mismatch')
    vector=lambda n,w=3:{k:scalars.get(n+'.'+k,1 if k=='w' else 0) for k in 'xyzw'[:w]}
    root_q=vector('RootQ',4);length=math.sqrt(sum(v*v for v in root_q.values()))
    if not math.isfinite(length) or length<1e-8:raise ValueError('Invalid source root orientation')
    root_q={k:f(v/length) for k,v in root_q.items()}
    return {'time':t,'body':{'t':vector('RootT'),'q':root_q,'s':dict(x=1,y=1,z=1)},'muscles':muscles,
            'goals':[dict(t=vector(n+'T'),q=vector(n+'Q',4),s=dict(x=1,y=1,z=1)) for n in ('LeftFoot','RightFoot','LeftHand','RightHand')]}

def main():
    spec=json.loads((ROOT/'assets/cantina-modern/scene-spec.json').read_bytes())
    records=json.loads((ROOT/'assets/cantina-modern/native-animation.json').read_bytes());by={r['id']:r for r in records}
    support=json.loads((ROOT/'assets/cantina-modern-runtime/support.json').read_bytes())
    proof=json.loads((ROOT/'assets/cantina-modern/source-proof.json').read_bytes())
    for source in proof['sourceFiles']:
        if Path(source['path']).name in ('level2','sharedassets2.assets'):
            if sha(Path(source['path']).read_bytes())!=source['sha256']:raise ValueError('Original installed source changed')
    for i in (424,434,437,441,442,446):
        r=by['sharedassets2.assets:'+str(i)]
        if sha((ROOT/'assets/cantina-modern'/r['originalSerializedPath']).read_bytes())!=r['sha256']:raise ValueError('Immutable native input changed')
    names_raw=subprocess.check_output(['git','-C',str(PATRONS),'show',HELPER_COMMIT+':work/roster-room-source-evidence/binding-names.json'])
    names=json.loads(names_raw);nodes={n['id']:n for n in spec['nodes']}
    # Exact path suffix lookup within each own actor; never global bone-name retargeting.
    def resolve(actor,path):
        matches=[]
        for n in spec['nodes']:
            route=[];p=n
            while p and p['id']!=actor:route.append(p['name']);p=nodes.get(p['parentId'])
            if p:
                joined='/'.join(reversed(route))
                if joined==path or joined.endswith('/'+path):matches.append(n['id'])
        if len(matches)!=1:raise ValueError('Own Avatar path missing/ambiguous: '+path)
        return matches[0]
    b7=by['sharedassets2.assets:424']['native'];avatar=by['sharedassets2.assets:437']['native'];a=avatar['m_Avatar']
    ctrl=by['sharedassets2.assets:442']['native'];sm=ctrl['m_Controller']['m_StateMachineArray'][0]['data'];state=sm['m_StateConstantArray'][sm['m_DefaultState']]['data']
    if state['m_IKOnFeet'] or state['m_Speed']!=1 or state['m_TransitionConstantArray']:raise ValueError('B7N5 source state changed')
    tos=dict(avatar['m_TOS']);ids=a['m_AvatarSkeleton']['data']['m_ID'];bone_rows=[]
    # Avatar row zero is the imported root; original actor/Scaler placement is retained.
    for i,path_hash in enumerate(ids):
        if not i or tos[path_hash]=='protocoldroid_mesh':continue
        bone_rows.append({'avatarIndex':i,'nodeId':resolve('1680',tos[path_hash]),'pathHash':path_hash,'path':tos[path_hash]})
    duration=b7['m_MuscleClip']['m_StopTime']-b7['m_MuscleClip']['m_StartTime'];count=round(duration*120)
    root_evidence=[]
    for t,key in ((0,'m_StartX'),(duration,'m_StopX')):
        observed=source_input(b7,names,t)['body'];authored=b7['m_MuscleClip'][key]
        error=max(abs(observed['q'][k]-authored['q'][k]) for k in 'xyzw')
        if error>2e-7:raise ValueError('Root orientation no longer matches original normalized endpoint metadata')
        root_evidence.append({'time':t,'originalField':key,'authored':authored,'normalizedSourceInput':observed,'maxQuaternionError':error})
    times=[duration*i/count for i in range(count+1)];cpu=AnimatorCPU();cpu.context(a)
    packed=[];goldens=[];native_frames=[]
    for i,time in enumerate(times):
        inp=source_input(b7,names,time);out=cpu.frame(inp,feet_ik=state['m_IKOnFeet'])
        selected=[]
        for bone in bone_rows:
            p=out['avatar'][bone['avatarIndex']];values=[p[k][c] for k,axes in [('t','xyz'),('q','xyzw'),('s','xyz')] for c in axes]
            packed.extend(values);selected.append(values)
        native_frames.append(selected)
        if i in (0,count//4,count//2,count*3//4,count):goldens.append({'input':inp,'output':out,'selected':selected})
    # Independent off-grid native evaluations bound the baked-table interpolation error.
    midpoints=[]
    for i in (3,41,101,179,247,333):
        time=(times[i]+times[i+1])/2;inp=source_input(b7,names,time);out=cpu.frame(inp,feet_ik=False)
        midpoints.append({'leftFrame':i,'input':inp,'avatar':out['avatar']})
    binary=struct.pack('<'+'f'*len(packed),*packed);write(OUT/'b7n5-idle-poses.f32',binary)
    gonk=next(x for x in support['actors'] if x['nodeId']=='880');gc=gonk['clips'][0]
    # Native source tree contains neither missing hash. The retained tracks cover
    # every original visible Gonk skin bone. Unbound source records stay explicit.
    gonk_tracks=gc['tracks'];gonk_bones=sorted(set(t['nodeId'] for t in gonk_tracks))
    used=set(b['m_PathID'] for r in spec['renderers'] if r['id']=='4478' for b in r['native']['m_Bones'])
    transform_go={n['transformId']:n['id'] for n in spec['nodes']}
    if not {transform_go[x] for x in used}.issubset(set(gonk_bones)):raise ValueError('Uncovered original Gonk skin bone')
    all_targets=sorted(set(gonk_bones+[b['nodeId'] for b in bone_rows]))
    rest={key:nodes[key]['transform'] for key in all_targets}
    src=[]
    for i in (424,434,437,441,442,446):
        r=by['sharedassets2.assets:'+str(i)];src.append({k:r[k] for k in ('id','type','originalSerializedPath','sha256')})
    manifest={'schema':1,'baseCommit':BASE,'runtimeCommit':'b9040af366bb75357cfdc731f08c863859b8fe28','sceneCommit':support['baseCommit'],
        'sceneSpecSha256':sha((ROOT/'assets/cantina-modern/scene-spec.json').read_bytes()),'nativeAnimationSha256':sha((ROOT/'assets/cantina-modern/native-animation.json').read_bytes()),
        'engineSha256':ENGINE_HASH,'sourceHelpers':SOURCE_HELPERS,'bindingNames':{'commit':HELPER_COMMIT,'path':'work/roster-room-source-evidence/binding-names.json','sha256':sha(names_raw)},
        'sources':src,'rest':rest,'ownedNodeIds':all_targets,'actorNodeIds':['1680','880'],'rendererIds':['4479','4478'],
        'b7n5':{'actorNodeId':'1680','rendererId':'4479','clipId':'sharedassets2.assets:424','avatarId':'sharedassets2.assets:437','controllerId':'sharedassets2.assets:442',
            'stateName':'Idle','speed':1,'feetIK':False,'applyRootMotion':False,'duration':duration,'loop':True,'bones':bone_rows,'times':times,
            'poseFile':'b7n5-idle-poses.f32','poseSha256':sha(binary),'floatsPerBone':10,'frameCount':len(times),'nominalSampleRate':120,
            'evaluation':'Original UnityPlayer default single-state human preparation/IK dispatch/twist/full own Avatar remap. Feet IK false from own state; no donor rig or root correction.',
            'loopBoundary':'Source phase wrap. Native m_LoopBlend root/pose correction is not separately replayed; endpoint delta measured, not hidden.',
            'unboundDirectHashes':[1589009365]},
        'gonk':{'actorNodeId':'880','rendererId':'4478','clipId':gc['id'],'avatarId':gonk['avatar'],'controllerId':gonk['controller'],'stateName':'Walk','speed':1,'feetIK':True,
            'humanoid':False,'applyRootMotion':False,'duration':gc['stop']-gc['start'],'loop':gc['loop'],'start':gc['start'],'stop':gc['stop'],'tracks':gonk_tracks,
            'unboundTransformRecords':gc['unresolvedTransformBindings'],'unboundHashes':[3978723492,4091673000],
            'unboundPolicy':'No matching target exists in own Avatar/hierarchy/skin; do not invent nodes or map to another bone. Only the 18 proven bindings execute.',
            'genericHumanIK':'Own Avatar human skeleton is empty; no Humanoid solve is applied. Serialized feet-IK flag is retained as evidence, not invented foot targets.'},
        'limitations':['Single default state per exact own controller; no new script scheduling or room navigation',
            'B7N5 offline native pose table uses interpolation between original CPU outputs; finite sampling error is measured',
            'Native loop-blend root/pose correction stage not replayed; source phase wrap and measured endpoint delta only',
            'Unbound direct hashes have no scene/Avatar/skin target; ignored explicitly, not invented',
            'Culling/history/script/audio behavior and full Animator engine are not claimed']}
    dump(OUT/'manifest.json',manifest)
    dump(OUT/'source-curves.json',{'b7n5':{'clipId':'sharedassets2.assets:424','channels':clip_channels(b7),'bindings':b7['m_ClipBindingConstant']['genericBindings']},
        'gonk':{'clipId':'sharedassets2.assets:434','channels':clip_channels(by['sharedassets2.assets:434']['native']),'bindings':by['sharedassets2.assets:434']['native']['m_ClipBindingConstant']['genericBindings']}})
    dump(WORK/'native-goldens.json',{'engineSha256':ENGINE_HASH,'defaultSettings':cpu.default_settings,'nativeEntryFragments':cpu.methods,'blocks':[hex(x) for x in sorted(cpu.blocks)],'samples':goldens,'offGrid':midpoints})
    import capstone
    dis=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);excerpts=[]
    for label,rva,size in [('settings constructor',0xb5f810,0x23),('single-state preparation',0xbb33c0,0x1db),('IK/hints dispatch',0xbb35a0,0x341),('post Avatar/twist',0xbb38f0,0x91),('full own Avatar remap',0xbb9130,0x1c7)]:
        raw=bytes(cpu.uc.mem_read(cpu.base+rva,size));excerpts.append({'label':label,'rva':hex(rva),'bytes':size,'sha256':sha(raw),'bytesHex':raw.hex(),'disassembly':[f'{i.address-cpu.base:#x} {i.mnemonic} {i.op_str}' for i in dis.disasm(raw,cpu.base+rva)]})
    dump(WORK/'native-entry-evidence.json',{'sourcePath':str(__import__('cantina_modern_npc_playback_oracle').ENGINE),'sourceSha256':ENGINE_HASH,'qualification':'Exact contiguous original spans, not claims that each excerpt is a whole function; no OS native code executed','excerpts':excerpts})
    dump(WORK/'controller-evidence.json',{i:by['sharedassets2.assets:'+i]['native'] for i in ('442','446')})
    dump(WORK/'binding-names.json',names)
    dump(OUT/'source-events.json',{'b7n5':{'clipId':'sharedassets2.assets:424','events':b7['m_Events']},'gonk':{'clipId':'sharedassets2.assets:434','events':by['sharedassets2.assets:434']['native']['m_Events']},'policy':'Metadata only. Extension does not dispatch audio or animation events.'})
    dump(WORK/'actor-script-evidence.json',{actor:{'nodeId':actor,'name':nodes[actor]['name'],'components':nodes[actor]['components']} for actor in ('1680','880')})
    dump(WORK/'root-quaternion-evidence.json',{'method':'Normalized RootQ scalar bank agrees with original serialized m_StartX/m_StopX orientation; no root offset or floor adjustment','endpoints':root_evidence,'boundary':'Unit-quaternion convention and endpoint agreement verified; full original clip sampler/loop-blend stage is not executed'})
    print(json.dumps({'B7N5':{'frames':len(times),'bones':len(bone_rows),'bytes':len(binary)},'Gonk':{'matchedTracks':len(gonk_tracks),'skinBones':len(used),'unboundHashes':manifest['gonk']['unboundHashes']}}))

if __name__=='__main__':main()
