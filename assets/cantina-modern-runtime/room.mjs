import {applyNativeTracks,sampleLegacyCurve} from './animation.mjs';
import {createRoomMaterial} from './materials.mjs';

const BASE='assets/cantina-modern/';
const SUPPORT='assets/cantina-modern-runtime/support.json';
export const MODERN_BASE_COMMIT='1e21851b8f3f6ac8711b7c41db4c126d496114c5';
const clone=value=>structuredClone(value);
const abortError=()=>new DOMException('Modern room loading aborted','AbortError');
async function sha(bytes){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(v=>v.toString(16).padStart(2,'0')).join('');}

/** See docs/cantina-modern-runtime.md for the exact caller-owned lifecycle. */
export async function createModernCantinaRoom({THREE:T,resolveAsset,fetcher=globalThis.fetch,signal,nativeGlobals={}}={}){
 if(!T?.SkinnedMesh||typeof resolveAsset!=='function'||typeof fetcher!=='function')throw new TypeError('Inject THREE, resolveAsset and a fetch-compatible fetcher');
 if(!nativeGlobals||typeof nativeGlobals!=='object')throw new TypeError('nativeGlobals must be an object');
 if(nativeGlobals.lightmapDecodeMultiplier!=null&&(!Number.isFinite(nativeGlobals.lightmapDecodeMultiplier)||nativeGlobals.lightmapDecodeMultiplier<=0))throw new TypeError('Explicit native lightmap multiplier must be finite and positive');
 if(nativeGlobals.fog!=null){const f=nativeGlobals.fog;if(![1,2,3].includes(f.mode)||![f.start,f.end,f.density,...(f.color||[])].every(Number.isFinite)||f.color?.length!==3||f.end<=f.start||f.density<0)throw new TypeError('Explicit fog must be a finite native fog record');}
 const controller=new AbortController(),root=new T.Group(),unity=new T.Group();
 root.name='modern-cantina-runtime';unity.name='unity-native-space';unity.scale.z=-1;root.add(unity);
 root.userData={nativeRoomVariant:'modern',sourceRoot:'env_home_pre',baseCommit:MODERN_BASE_COMMIT};
 const owned={geometries:new Set(),materials:new Set(),textures:new Set(),skeletons:new Set(),images:new Set()};
 const created=Object.fromEntries(Object.keys(owned).map(k=>[k,0])),released={...created};
 const cleanup=[],diag={fallbackShaders:new Map(),paths:[],disposed:false,time:0,tracksApplied:0,materialCoverage:new Map(),loading:true};
 let disposed=false,spec,support,nodes,draws=[],cameras=[],nodeSource,abortListener;
 const track=(kind,value)=>{if(disposed){value.dispose?.();value.close?.();throw abortError();}owned[kind].add(value);created[kind]++;return value;};
 function dispose(){
  if(disposed)return;disposed=true;diag.disposed=true;controller.abort();signal?.removeEventListener('abort',abortListener);
  root.removeFromParent();root.remove(unity);for(const c of cameras)root.remove(c.camera);
  for(const kind of ['skeletons','materials','geometries','textures','images']){
   for(const resource of owned[kind]){try{kind==='images'?resource.close():resource.dispose();}catch(error){(diag.disposalErrors??=[]).push(String(error));}finally{released[kind]++;}}
   owned[kind].clear();
  }
  for(const fn of cleanup)fn();cleanup.length=0;
 }
 abortListener=()=>dispose();signal?.addEventListener('abort',abortListener,{once:true});
 function check(){if(signal?.aborted||controller.signal.aborted||disposed)throw abortError();}
 async function bytes(path,expected){
  check();if(path.includes('..')||!(path===SUPPORT||path.startsWith(BASE)))throw new Error('Unpinned package path');
  const target=resolveAsset(path);if(!(typeof target==='string'||target instanceof URL))throw new TypeError('resolveAsset must return string or URL');
  diag.paths.push(path);
  const response=await fetcher(target,{signal:controller.signal,credentials:'same-origin'});check();
  if(!response.ok)throw new Error(`Modern asset ${response.status}: ${path}`);
  const raw=await response.arrayBuffer();check();
  if(expected&&await sha(raw)!==expected)throw new Error('Pinned asset SHA-256 differs: '+path);check();return raw;
 }
 const json=async(path,expected)=>JSON.parse(new TextDecoder().decode(await bytes(path,expected)));
 try{
  check();support=await json(SUPPORT);
  if(support.baseCommit!==MODERN_BASE_COMMIT)throw new Error('Modern runtime/base version mismatch');
  spec=await json(BASE+'scene-spec.json',support.sceneSpecSha256);
  const animation=await json(BASE+'native-animation.json',support.animationSourceSha256);
  const animationById=new Map(animation.map(a=>[a.id,a]));
  nodeSource=new Map(spec.nodes.map(n=>[n.id,n]));
  const byTransform=new Map(spec.nodes.map(n=>[n.transformId,n.id]));
  const boneIds=new Set(spec.renderers.flatMap(r=>(r.native.m_Bones||[]).map(p=>byTransform.get(p.m_PathID))));
  nodes=new Map();
  for(const n of spec.nodes){
   const o=boneIds.has(n.id)?new T.Bone():new T.Object3D(),tr=n.transform;
   o.name=n.name;o.position.set(tr.m_LocalPosition.x,tr.m_LocalPosition.y,tr.m_LocalPosition.z);
   o.quaternion.set(tr.m_LocalRotation.x,tr.m_LocalRotation.y,tr.m_LocalRotation.z,tr.m_LocalRotation.w);
   o.scale.set(tr.m_LocalScale.x,tr.m_LocalScale.y,tr.m_LocalScale.z);o.visible=!!n.activeSelf;
   o.layers.set(n.layer);o.userData={nativeNodeId:n.id,nativeTransformId:n.transformId};nodes.set(n.id,o);
  }
  for(const n of spec.nodes)(n.parentId?nodes.get(n.parentId):unity).add(nodes.get(n.id));
  root.updateMatrixWorld(true);
  const meshData=new Map(),geometryCache=new Map(),materialCache=new Map(),textureCache=new Map();
  cleanup.push(()=>{meshData.clear();geometryCache.clear();materialCache.clear();textureCache.clear();animationById.clear();unity.clear();nodes.clear();draws.length=0;cameras.length=0;for(const actor of support.actors)for(const clip of actor.clips)clip.tracks.length=0;});
  const texturesById=new Map(spec.textures.map(t=>[t.id,t])),materialsById=new Map(spec.materials.map(m=>[m.id,m]));
  const shaderById=new Map(spec.shaders.map(s=>[s.id,s]));
  const neededMaterials=new Set(spec.renderers.flatMap(r=>r.materials).filter(Boolean));
  const neededTextures=new Set([...neededMaterials].flatMap(id=>materialsById.get(id).textures.map(t=>t.texture).filter(Boolean)));
  for(const id of spec.lightmaps)if(id)neededTextures.add(id);
  for(const id of neededTextures){
   const meta=texturesById.get(id),raw=await bytes(BASE+meta.path,meta.pngSha256);
   const image=await createImageBitmap(new Blob([raw],{type:'image/png'}),{imageOrientation:'flipY',premultiplyAlpha:'none',colorSpaceConversion:'none'});
   if(disposed||signal?.aborted){image.close();throw abortError();}
   track('images',image);const tex=track('textures',new T.Texture(image));
   const settings=meta.metadata.m_TextureSettings;
   const wrap={0:T.RepeatWrapping,1:T.ClampToEdgeWrapping,2:T.MirroredRepeatWrapping};
   if(!(settings.m_WrapU in wrap)||!(settings.m_WrapV in wrap))throw new Error('Unsupported native texture wrap');
   tex.wrapS=wrap[settings.m_WrapU];tex.wrapT=wrap[settings.m_WrapV];
   tex.magFilter=settings.m_FilterMode===0?T.NearestFilter:T.LinearFilter;
   tex.generateMipmaps=meta.metadata.m_MipCount>1;
   tex.minFilter=!tex.generateMipmaps?tex.magFilter:settings.m_FilterMode===0?T.NearestMipmapNearestFilter:settings.m_FilterMode===2?T.LinearMipmapLinearFilter:T.LinearMipmapNearestFilter;
   tex.anisotropy=settings.m_Aniso;tex.flipY=false;tex.colorSpace=T.NoColorSpace;tex.needsUpdate=true;
   tex.name=meta.name;tex.userData={nativeTextureId:id,metadata:meta.metadata};textureCache.set(id,tex);
  }
  for(const m of spec.meshes){
   const raw=await bytes(BASE+m.path,m.sha256),attributes={};
   for(const [name,a] of Object.entries(m.attributes)){
    const Type=a.type==='<u4'?Uint32Array:a.type==='<u2'?Uint16Array:Float32Array;
    let array=new Type(raw,a.offset,a.bytes/Type.BYTES_PER_ELEMENT),size=a.itemSize;
    if(name==='normal'&&size===4){const xyz=new Float32Array(a.count*3);for(let i=0;i<a.count;i++)xyz.set(array.subarray(i*4,i*4+3),i*3);array=xyz;size=3;}
    if(name==='skinIndex'&&size===1){const expanded=new Uint16Array(a.count*4);for(let i=0;i<a.count;i++)expanded[i*4]=array[i];array=expanded;size=4;}
    attributes[name]=new T.BufferAttribute(array,size);
   }
   if(attributes.skinIndex&&!attributes.skinWeight){
    if(!support.skin.some(r=>r.rigidSingleIndex&&spec.renderers.find(x=>x.id===r.rendererId).mesh===m.id))throw new Error('Unproven implicit skin weight');
    const weights=new Float32Array(m.vertexCount*4);for(let i=0;i<m.vertexCount;i++)weights[i*4]=1;
    attributes.skinWeight=new T.BufferAttribute(weights,4);
   }
   meshData.set(m.id,{spec:m,attributes});
  }
  function geometry(r){
   const key=`${r.mesh}:${r.groups.first}:${r.groups.count}:${r.materials.length}`;
   if(geometryCache.has(key))return geometryCache.get(key);
   const {spec:m,attributes}=meshData.get(r.mesh),g=track('geometries',new T.BufferGeometry());
   for(const [name,a] of Object.entries(attributes))if(name!=='index')g.setAttribute(name,a);
   const selected=[];let start=0;
   for(let i=0;i<r.groups.count;i++){
    const group=m.groups[r.groups.first+i];
    for(let j=group.start;j<group.start+group.count;j++)selected.push(attributes.index.array[j]);
    g.addGroup(start,group.count,Math.min(i,r.materials.length-1));start+=group.count;
   }
   g.setIndex(selected);geometryCache.set(key,g);return g;
  }
  const rs=spec.settings.RenderSettings;
  const fog=nativeGlobals.fog===null?null:nativeGlobals.fog??{enabled:rs.m_Fog,mode:rs.m_FogMode,start:rs.m_LinearFogStart,end:rs.m_LinearFogEnd,density:rs.m_FogDensity,color:[rs.m_FogColor.r,rs.m_FogColor.g,rs.m_FogColor.b]};
  const lm=spec.lightmaps[0]?textureCache.get(spec.lightmaps[0]):null;
  function material(id,r){
   const key=JSON.stringify([id,r.native.m_LightmapIndex,r.native.m_LightmapTilingOffset]);
   if(materialCache.has(key))return materialCache.get(key);
   const native=materialsById.get(id),shader=shaderById.get(native?.shader);
   const mat=track('materials',createRoomMaterial({THREE:T,native,shader,renderer:r,texture:id=>textureCache.get(id),lightmap:lm,nativeGlobals,fog,diagnostics:diag}));
   diag.materialCoverage.set(mat.userData.coverage,(diag.materialCoverage.get(mat.userData.coverage)||0)+1);
   materialCache.set(key,mat);return mat;
  }
  function queue(mat){
   if(!mat)return 2000;if(mat.native.m_CustomRenderQueue>=0)return mat.native.m_CustomRenderQueue;
   const shader=shaderById.get(mat.shader),tags=shader?.parsedForm.m_SubShaders[0]?.m_Tags.tags||[];
   const value=tags.find(([name])=>name==='Queue')?.[1]||'Geometry';
   const match=/^(Background|Geometry|AlphaTest|Transparent|Overlay)([+-]\d+)?$/.exec(value);
   return match?({Background:1000,Geometry:2000,AlphaTest:2450,Transparent:3000,Overlay:4000}[match[1]]+Number(match[2]||0)):2000;
  }
  for(const r of spec.renderers){
   check();const source=nodes.get(r.nodeId),g=geometry(r),mats=r.materials.map(id=>material(id,r));
   const object=r.type==='SkinnedMeshRenderer'?new T.SkinnedMesh(g,mats):new T.Mesh(g,mats);
   object.name=`renderer-${r.id}:${source.name}`;object.layers.mask=source.layers.mask;
   object.userData={nativeRendererId:r.id,nativeNodeId:r.nodeId,staticBatched:r.staticBatched};
   object.onBeforeRender=(_renderer,_scene,camera,_geometry,material)=>{material.uniforms?.uNearFar?.value.set(camera.near,camera.far);};
   object.renderOrder=queue(materialsById.get(r.materials[0]))+(r.native.m_SortingOrder??0);
   if(r.staticBatched){object.matrixAutoUpdate=false;object.matrix.fromArray(r.geometryWorldMatrix);unity.add(object);}
   else source.add(object);
   object.visible=!!r.native.m_Enabled;
   if(object.isSkinnedMesh){
    const m=meshData.get(r.mesh).spec;
    const bones=r.native.m_Bones.map(p=>nodes.get(byTransform.get(p.m_PathID)));
    const inverse=m.bindPoses.map(bp=>new T.Matrix4().set(...Array.from({length:16},(_,i)=>bp[`e${Math.floor(i/4)}${i%4}`])));
    const skeleton=track('skeletons',new T.Skeleton(bones,inverse));
    object.bind(skeleton,new T.Matrix4());object.frustumCulled=false;
   }
   draws.push({object,record:r});
  }
  // A stable source hierarchy remains available even when static draws are baked.
  function authoredReset(id){
   const n=nodeSource.get(id),o=nodes.get(id),t=n.transform;
   o.position.set(t.m_LocalPosition.x,t.m_LocalPosition.y,t.m_LocalPosition.z);
   o.quaternion.set(t.m_LocalRotation.x,t.m_LocalRotation.y,t.m_LocalRotation.z,t.m_LocalRotation.w);
   o.scale.set(t.m_LocalScale.x,t.m_LocalScale.y,t.m_LocalScale.z);o.visible=!!n.activeSelf;
  }
  const touched=new Set(support.actors.flatMap(a=>a.clips.flatMap(c=>c.tracks.map(t=>t.nodeId))));
  const legacy=spec.extras.filter(e=>e.type==='Animation').map(e=>{
   const clip=animationById.get('sharedassets2.assets:'+e.data.m_Animation.m_PathID)?.native;
   if(!clip)return null;const targets=new Map([['',e.data.m_GameObject.m_PathID]]);
   for(const n of spec.nodes){let parts=[],p=n;while(p&&p.id!==e.data.m_GameObject.m_PathID){parts.unshift(p.name);p=nodeSource.get(p.parentId);}if(p)targets.set(parts.join('/'),n.id);}
   const curves=[...clip.m_PositionCurves,...clip.m_RotationCurves,...clip.m_ScaleCurves,...clip.m_FloatCurves];
   for(const c of curves){if(!targets.has(c.path))throw new Error('Legacy path unresolved: '+c.path);touched.add(targets.get(c.path));}
   return {component:e,clip,targets,stop:Math.max(...curves.flatMap(c=>c.curve.m_Curve.map(k=>k.time)))};
  }).filter(Boolean);
  function update(elapsedSeconds,{clipSelections={},legacyTimes={}}={}){
   if(disposed)return false;if(!Number.isFinite(elapsedSeconds))throw new TypeError('Finite absolute elapsed seconds required');
   for(const [actorId,id] of Object.entries(clipSelections)){
    const actor=support.actors.find(a=>a.nodeId===actorId),clip=actor?.clips.find(c=>c.id===id);
    if(!clip?.supported)throw new RangeError('Unproven actor/clip selection '+actorId+':'+id);
   }
   for(const [id,time] of Object.entries(legacyTimes))if(!legacy.some(l=>l.component.id===id)||!Number.isFinite(time))throw new RangeError('Unproven legacy selection '+id);
   for(const id of touched)authoredReset(id);
   let applied=0;
   for(const actor of support.actors){
    const id=clipSelections[actor.nodeId]??actor.defaultClip;
    const clip=actor.clips.find(c=>c.id===id);if(!clip)throw new RangeError('Clip does not belong to native actor '+actor.nodeId);
    if(!clip.supported){if(actor.nodeId in clipSelections)throw new RangeError('Unsupported native clip '+id);continue;}
    applied+=applyNativeTracks(clip,elapsedSeconds*actor.speed,nodes);
   }
   for(const l of legacy){
    let time=legacyTimes[l.component.id];
    if(time===undefined){if(!l.component.data.m_PlayAutomatically)continue;time=elapsedSeconds;}
    if(!Number.isFinite(time))throw new TypeError('Finite native legacy time required');
    time=l.clip.m_WrapMode===2?((time%l.stop)+l.stop)%l.stop:Math.max(0,Math.min(l.stop,time));
    for(const [key,attribute] of [['m_PositionCurves','position'],['m_ScaleCurves','scale']])for(const c of l.clip[key]){
     nodes.get(l.targets.get(c.path))[attribute].set(...'xyz'.split('').map(axis=>sampleLegacyCurve(c.curve,time,axis)));
    }
    for(const c of l.clip.m_FloatCurves){if(c.attribute!=='m_IsActive')throw new Error('Unsupported legacy property');nodes.get(l.targets.get(c.path)).visible=sampleLegacyCurve(c.curve,time)>=.5;}
   }
   function visible(id){let p=nodeSource.get(id);while(p){if(!nodes.get(p.id).visible)return false;p=nodeSource.get(p.parentId);}return true;}
   for(const {object,record} of draws)if(record.staticBatched)object.visible=!!record.native.m_Enabled&&visible(record.nodeId);
   root.updateMatrixWorld(true);for(const skeleton of owned.skeletons)skeleton.update();
   diag.time=elapsedSeconds;diag.tracksApplied=applied;return true;
  }
  const cameraRecords=new Map(spec.cameraRig.map(c=>[c.id,c])),arc=spec.cameraRig.find(c=>c.script==='EnvironmentArcCameraController').data;
  const cam=spec.cameraRig.find(c=>c.type==='Camera'),tr=spec.cameraRig.find(c=>c.type==='Transform'&&c.data.m_GameObject.m_PathID===cam.data.m_GameObject.m_PathID);
  const C=new T.Matrix4().makeScale(1,1,-1);
  function cameraWorld(t,offset){
   const d=t.data,p=d.m_LocalPosition,q=d.m_LocalRotation,s=d.m_LocalScale,rotation=new T.Quaternion(q.x,q.y,q.z,q.w);
   if(t.id===arc._rotationRoot.m_PathID)rotation.multiply(new T.Quaternion().setFromAxisAngle(new T.Vector3(0,1,0),offset*Math.PI/180));
   const m=new T.Matrix4().compose(new T.Vector3(p.x,p.y,p.z),rotation,new T.Vector3(s.x,s.y,s.z));
   const parent=cameraRecords.get(d.m_Father.m_PathID);return parent?cameraWorld(parent,offset).multiply(m):m;
  }
  for(const [id,offset] of [['authored',0],['review-arc10',10]]){
   const camera=new T.PerspectiveCamera(cam.data['field of view'],1,cam.data['near clip plane'],cam.data['far clip plane']);
   const pose=C.clone().multiply(cameraWorld(tr,offset)).multiply(C);pose.decompose(camera.position,camera.quaternion,camera.scale);
   camera.layers.mask=cam.data.m_CullingMask.m_Bits;root.add(camera);
   cameras.push({id,camera,source:clone(spec.cameraSource),controller:clone(arc),nativeCamera:clone(cam.data),arcYawOffset:offset,presentation:offset?'Local review choice within native clamp':'Exact authored embedded rig pose',livePoseVerified:false});
  }
  function getMarkers(){
   if(disposed)throw new Error('Modern room disposed');
   return {coordinateSpace:'Unity native units before one Z reflection; root is the parent mounting frame',nativeToRoomMatrix:C.toArray(),
    markers:clone(spec.markers),centralBoardNodeId:'244',doorNodeId:'1423',floorNodeId:'912',
    entry:{status:'physical-door-candidate-only',nodeId:'1423',verifiedArrivalMarker:null},
    colliders:clone(spec.extras.filter(e=>e.type.endsWith('Collider'))),bodyMeasurements:clone(support.bodyMeasurements),
    headAnchors:support.bodyMeasurements.flatMap(b=>b.headBones.map(h=>({...h,actorNodeId:b.actorNodeId,object:nodes.get(h.nodeId)})))};
  }
  function getDiagnostics(){
   return {baseCommit:MODERN_BASE_COMMIT,disposed,loading:diag.loading,time:diag.time,tracksApplied:diag.tracksApplied,
    records:{nodes:spec.nodes.length,renderers:spec.renderers.length,skinned:spec.renderers.filter(d=>d.type==='SkinnedMeshRenderer').length},
    resources:{created:{...created},released:{...released},live:Object.fromEntries(Object.entries(owned).map(([k,v])=>[k,v.size]))},
    materialCoverage:Object.fromEntries(diag.materialCoverage),fallbackShaders:Object.fromEntries(diag.fallbackShaders),
    actorPlayback:support.actors.map(a=>({nodeId:a.nodeId,defaultClip:a.defaultClip,supported:a.clips.find(c=>c.id===a.defaultClip).supported,
      unsupported:a.clips.filter(c=>!c.supported).map(c=>({id:c.id,unresolvedTransformBindings:c.unresolvedTransformBindings,omittedBindings:c.omittedBindings.length}))})),
    nativeGlobals:{lightmapDecodeMultiplier:nativeGlobals.lightmapDecodeMultiplier??null,rawEncodedLightmapFallback:nativeGlobals.lightmapDecodeMultiplier==null,
      fogSelection:nativeGlobals.fog===undefined?'authored RenderSettings; runtime override unverified':'explicit parent input'},
    stateBindings:{authoredOnly:true,layout:clone(nodeSource.get(spec.nativeRoot).components.find(c=>c.script==='HomeBaseCantinaLayout').data),
     props:clone(spec.nodes.flatMap(n=>n.components.filter(c=>['SelectableCantinaV2Prop','EventsCantinaProp','HolographicUnitCantinaProp','MarqueeCantinaProp'].includes(c.script)).map(c=>({nodeId:n.id,nodeName:n.name,...c}))))},
    disposalErrors:diag.disposalErrors??[],limitations:[...support.unresolved,'Original mip chains were not included in the immutable base PNGs; two mipmapped textures use generated mip levels.',
      'Raw texture color flags are retained; parent output color pipeline and native live globals are not verified.',
      'Unity particle simulation, script-driven UV motion, Animator transitions and native audio are not executed.'],
    requestedPaths:[...diag.paths]};
  }
  update(0);check();diag.loading=false;
  return {root,update,getMarkers,getCameras:()=>cameras.map(c=>({...c,source:clone(c.source),controller:clone(c.controller),nativeCamera:clone(c.nativeCamera)})),getDiagnostics,dispose};
 }catch(error){dispose();if(signal?.aborted||error.name==='AbortError')throw abortError();throw error;}
}
