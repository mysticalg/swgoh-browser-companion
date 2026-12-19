"""Audit original own clips and actual presented boundary frames, without edits."""
from roster_room_loop_playback_probe import *
import gzip,gc
from roster_room_animated_idles_export import skin_fixture
from roster_room_loop_playback_native import LoopTimeCPU

BASE_COMMIT='19fbd4acc591f69c065cbcb9d4afd893f279e081'
PRIOR=ROOT/'assets/roster-room-animated-idles'
TARGETS='BADBATCHWRECKER CHIRRUTIMWE FULCRUMAHSOKA KYLEKATARN MISSIONVAO PAO SMUGGLERHAN BOSSK GEONOSIANSOLDIER GEONOSIANSPY JANGOFETT POGGLETHELESSER SHORETROOPER URORRURRR'.split()
def pin(p):
 raw=p.read_bytes();relative=p.relative_to(ROOT).as_posix();original=subprocess.check_output(['git','show',BASE_COMMIT+':'+relative],cwd=ROOT)
 if raw!=original and raw.replace(b'\r\n',b'\n')!=original:raise ValueError('Immutable input changed '+relative)
 return dict(file=relative,sha256=sha(original),workingSha256=sha(raw),commit=BASE_COMMIT)
def locals_for(m,data,frame):
 flat=np.array(m['matrices']['constantValues'],dtype='<f4');flat[m['matrices']['variableColumns']]=data[frame];return {**{int(k):np.array(v).reshape(4,4,order='F') for k,v in m['restLocalMatrices'].items()},**{int(t):flat.reshape(-1,16)[i].reshape(4,4,order='F') for i,t in enumerate(m['sourceTransformIds'])}}
def finite(v):
 if isinstance(v,float) and not math.isfinite(v):return str(v)
 if isinstance(v,dict):return {k:finite(x) for k,x in v.items()}
 if isinstance(v,(list,tuple)):return [finite(x) for x in v]
 return v
def main():
 original_cat=read(PRIOR/'catalogue.json');models=[]
 for key,r in original_cat['models'].items():
  m=read(PRIOR/r['file'])
  if m.get('proof',{}).get('wrapSeamMaxVertexDisplacement',0)>.01:models.append((PRIOR,r,m,'old22-endpoint-diagnostic'))
 if len(models)!=22:raise ValueError('Exact prior22 scope changed')
 # Jango is explicitly requested but belongs to the later original skin overlay,
 # not the old22. Audit it separately rather than silently changing that count.
 recovered=ROOT/'assets/roster-room-skin-recovery';rcat=read(recovered/'catalogue.json');r=rcat['models']['jangofett'];models.append((recovered,r,read(recovered/r['file']),'requested14-supplement'))
 basis=read(ACTOR/'assets/roster-room-source-evidence/catalogue.json')['models'];cpu=LoopTimeCPU();cases={};native_cases=[]
 for package,record,m,scope in models:
  key=m['modelKey'];s=source.source(m);ptr,states=source.select_clip(s,m);clip=ptr.read_typetree();mc=clip['m_MuscleClip'];raw=ptr.read().object_reader.get_raw_data()
  if tree_sha(clip)!=m['clipTreeSha256'] or tree_sha(s['avatar'])!=m['avatarTreeSha256'] or tree_sha(s['actor'].m_Controller.read_typetree())!=m['controllerTreeSha256']:raise ValueError('Original own clip/Avatar/controller changed '+key)
  packed=(package/m['matrices']['file']).read_bytes();decoded=gzip.decompress(packed)
  if sha(packed)!=m['matrices']['sha256'] or sha(decoded)!=m['matrices']['rawSha256']:raise ValueError('Pinned old matrix changed')
  data=np.frombuffer(decoded,dtype='<f4').reshape(m['sourceTime']['frames'],-1);t=m['sourceTime'];d=t['duration'];rate=t['rate'];last=min(t['frames']-1,math.floor(np.nextafter(d,0)*rate+1e-7));near=max(0,last-1)
  _,doc,access=glb(ACTOR/'assets/cantina/avatars'/f'{key}.glb')
  if key=='jangofett':
   from roster_room_skin_recovery_export import fixture
   evaluate,_=fixture(s,basis[key],doc,access,m['exportNodeBindings'],m['originalSkinInputs'],m['rigidAttachments'])
  else:evaluate,_=skin_fixture(s,basis[key],doc,access,m['exportNodeBindings'],m['originalSkinInputs'],m['rigidAttachments'])
  vertices={};errs=[]
  for frame in sorted({0,near,last,t['frames']-1}):
   v,error=evaluate(locals_for(m,data,frame));vertices[frame]=v;errs.append(error)
  start=vertices[0];endpoint=vertices[t['frames']-1];lastv=vertices[last];delta=np.linalg.norm(lastv-start,axis=1);enddelta=np.linalg.norm(endpoint-start,axis=1);per_renderer=[];at=0;browser_probes=[]
  if key!='jangofett':
   for node in doc['nodes']:
    if 'mesh' not in node:continue
    n=len(access(doc['meshes'][node['mesh']]['primitives'][0]['attributes']['POSITION']));slice_=slice(at,at+n);per_renderer.append(dict(name=node['name'],vertices=n,maxLastPlayedToStart=float(delta[slice_].max()),maxEndpointToStart=float(enddelta[slice_].max()),meaning='Exact source renderer identity, not guessed body/prop categorization'))
    if key in ['bossk','geonosian_soldier']:
     probes=np.unique(np.linspace(0,n-1,32,dtype=int));browser_probes.append(dict(name=node['name'],indices=probes.tolist(),frames={str(frame):v[at+probes].tolist() for frame,v in vertices.items()}))
    at+=n
  if browser_probes:write(WORK/'probes'/f'{key}.json',dict(modelKey=key,clipTreeSha256=m['clipTreeSha256'],renderers=browser_probes,domain='Original Unity world from original weighted source positions/inverse binds and original source-local sampled matrices; no stage/reflection.'))
  dense=mc['m_Clip']['data']['m_DenseClip'];streams=stream_channels(clip);first=scalar_sample(clip,streams,t['start']);end=scalar_sample(clip,streams,t['stop']);a=np.array(first);b=np.array(end)
  selected=[];controller=s['controller'].object_reader.read_typetree();labels=dict(controller['m_TOS']);defaults=controller['m_Controller']['m_DefaultValues']['data'];parameter_rows=[]
  for param in controller['m_Controller']['m_Values']['data']['m_ValueArray']:
   if param['m_Type']!=1:continue
   parameter_rows.append(dict(id=param['m_ID'],name=labels.get(param['m_ID']),type='float',valueIndex=param['m_Index'],serializedDefault=defaults['m_FloatValues'][param['m_Index']]))
  for st in states:selected.append({k:st[k] for k in ['machine','index','default','name','speed','feetIK','cycleOffset','clipIndices','raw']})
  state=selected[0];duration=f(t['stop']-t['start']);samples=[]
  for elapsed in [0,1/rate,d-1/rate,d,2*d,d*3.137]:
   normalized=f(f(elapsed*state['speed'])/duration);offset=f(mc.get('m_CycleOffset',0)+state['cycleOffset']);native=cpu.sample_time(normalized,t['start'],t['stop'],offset,True)
   row=dict(modelKey=key,elapsed=elapsed,inputs=dict(normalized=normalized,start=t['start'],stop=t['stop'],offset=offset,loop=True,speed=1,quantization_rate=0),native=native);native_cases.append(row);samples.append(row)
  source_flags={k:v for k,v in clip.items() if not isinstance(v,(dict,list))};animator=s['actor'].object_reader.read_typetree();animator={k:v for k,v in animator.items() if k not in ['m_Avatar','m_Controller','m_GameObject'] and not isinstance(v,(dict,list))}
  receipt=dict(modelKey=key,definitions=m['definitions'],scope=scope,requested14=bool(set(m['definitions'])&set(TARGETS)),dependencies=dict(metadata=pin(package/record['file']),matrices=pin(package/m['matrices']['file']),catalogue=pin(package/'catalogue.json')),identities={k:m[k] for k in ['modelSha256','sourceBundleSha256','sourceAssetsFile','avatarPathId','avatarTreeSha256','controllerPathId','controllerTreeSha256','clipPathId','clipTreeSha256','clipName']},clipSerializedSha256=sha(raw),clipAssetsFile=ptr.read().object_reader.assets_file.name,humanoid=m['humanoid'],states=selected,allStateNames=[dict(name=st['name'],default=st['default'],clipIndices=st['clipIndices']) for st in s['states']],animator=animator,sourceTime=t,clipSettings=m['clipSettings'],serializedClipFlags=source_flags,dense=dict(frames=dense['m_FrameCount'],rate=dense['m_SampleRate'],begin=dense['m_BeginTime'],curveCount=dense['m_CurveCount']),stream=dict(curves=len(streams),minimumFiniteKey=min([k[0] for c in streams for k in c if math.isfinite(k[0])] or [0]),maximumFiniteKey=max([k[0] for c in streams for k in c if math.isfinite(k[0])] or [0])),deltaArray=dict(count=len(mc['m_ValueArrayDelta']),sha256=tree_sha(mc['m_ValueArrayDelta']),description='Original serialized first/last value pairs; native 13f1eb0 also computes them by sampling start/stop'),metrics=dict(priorEndpointMax=m['proof'].get('wrapSeamMaxVertexDisplacement'),recomputedEndpointMax=float(enddelta.max()),lastPlayedFrame=last,terminalFrame=t['frames']-1,lastPlayedSourceTime=f(min(t['stop'],t['start']+last/rate)),terminalSourceTime=t['stop'],lastPlayedToStartMax=float(delta.max()),nearToLastMax=float(np.max(np.linalg.norm(vertices[near]-lastv,axis=1))),endpointExtraFrameMax=float(np.max(np.linalg.norm(endpoint-lastv,axis=1))),duplicateTerminalMatrices=bool(np.array_equal(data[last],data[-1])),maxWeightedReplayError=float(max(errs)),scalarEndpointMax=float(np.max(np.abs(a-b))),scalarEndpointDifferentCount=int(np.count_nonzero(a!=b)),rendererImpacts=per_renderer),classification=dict(rawSourceRepeatAvailable=True,authoredLoop=True,nativeTimeLeaf='verified',nativePoseClosure='authored-on-not-reproduced' if mc['m_LoopBlend'] else 'authored-off',thresholdIsNativeValidityRule=False,fullAnimatorParity=False,defaultPresentationSelection='parent',remaining='LoopBlend/IK/full state composition not implemented; raw source repetition is explicit faithful-to-samples display mode, not corrected native Animator pose.'),nativeTimeCases=samples)
  receipt['controllerFloatParameters']=parameter_rows
  receipt['classification']['requiredStateInputs']=[dict(field=field,id=st['raw'][field],parameter=next((p for p in parameter_rows if p['id']==st['raw'][field]),None),meaning='Current runtime override not captured. Explicit serialized-controller-defaults replay is an authored state choice, not live state.') for st in selected for field in ['m_SpeedParamID','m_CycleOffsetParamID','m_TimeParamID','m_MirrorParamID'] if st['raw'][field]]
  pairs=mc['m_ValueArrayDelta'];pairs_start=np.array([p['m_Start'] for p in pairs]);pairs_stop=np.array([p['m_Stop'] for p in pairs]);receipt['deltaArray'].update(sampledScalarCount=len(a),serializedPairCount=len(pairs),maxStartPairError=float(np.max(np.abs(pairs_start-a))),maxStopPairError=float(np.max(np.abs(pairs_stop-b))),nonIdenticalPairs=int(np.count_nonzero(pairs_start!=pairs_stop)))
  cases[key]=receipt;print(key,receipt['metrics']['lastPlayedToStartMax'],receipt['deltaArray']['maxStopPairError'],flush=True);del s,vertices;gc.collect()
 write(OUT/'catalogue.json',dict(schema='roster-loop-playback-policy/1',baseCommit=BASE_COMMIT,oldFlaggedCount=22,requestedDefinitionLabels=TARGETS,supplementalKeys=['jangofett'],cases=finite(cases),threshold=dict(value=.01,units='original source units',origin='Assistant endpoint diagnostic; no cutoff in old player. Not native invalidity.'),policy='Source matrices remain immutable. Parent selects raw-source-repeat or withholds; no native-corrected output claimed.'))
 write(OUT/'source/native-time-cases.json',native_cases)
if __name__=='__main__':main()
