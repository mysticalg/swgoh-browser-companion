// Original resources.assets:712 only. No scene, clock, skin player or renderer owner.
export const sha256=async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),n=>n.toString(16).padStart(2,'0')).join('');
const claims=new WeakMap(),buffers={'$Globals':0,UnityPerCamera:1,UnityLighting:2,UnityPerDraw:3,UnityPerFrame:4};
const finite=a=>Array.isArray(a)&&a.every(n=>Number.isFinite(n)&&Number.isFinite(Math.fround(n))),aborted=()=>new DOMException('MatCap attachment aborted','AbortError');
export function materialValues(source,m){const v=Object.fromEntries(source.shader.properties.m_Props.map(p=>[p.m_Name,[0,1,2,3].map(i=>p[`m_DefValue[${i}]`])]));for(const [k,n]of m.native.m_SavedProperties.m_Floats)v[k]=[n];for(const[k,c]of m.native.m_SavedProperties.m_Colors)v[k]=[c.r,c.g,c.b,c.a];return v;}
/** Native column-major buffers. Material values come only from saved/default source
 * properties. Every external used global must be supplied by the parent by name. */
export function packNativeConstants(source,m,program,named){
 const rows=Array.from({length:5},()=>Array.from({length:64},()=>[0,0,0,0])),values=materialValues(source,m),names=new Map(source.shader.nameIndices.map(([n,i])=>[i,n]));
 const write=(buffer,offset,count,name)=>{const a=buffer===0&&values[name]?values[name]:named[name];if(!finite(a)||a.length<count)throw Error('Required native input '+name+'['+count+']');for(let i=0;i<count;i++)rows[buffer][Math.floor((offset/4+i)/4)][(offset/4+i)%4]=Math.fround(a[i]);};
 for(const active of [program].flat()){
 const common=source.shader.commonParameters[active.stage===15?'progVertex':'progFragment'];
 for(const b of common.m_ConstantBuffers){const bi=buffers[names.get(b.m_NameIndex)];for(const p of b.m_VectorParams)write(bi,p.m_Index,p.m_Dim*(p.m_ArraySize||1),names.get(p.m_NameIndex));for(const p of b.m_MatrixParams)write(bi,p.m_Index,16,names.get(p.m_NameIndex));}
 for(const p of active.parameters.records){const a=p.followingInt32;if(a[0]===0&&a[1]===1&&a[3]===0&&a[4]===0)write(buffers[p.buffer],a[5],a[2],p.name);else if(a.slice(0,5).join(',')==='0,4,4,1,0')write(buffers[p.buffer],a[5],16,p.name);}}
 return rows;
}
export function selectedPrograms(source,m){const kw=m.native.m_ValidKeywords;return [15,17].map(stage=>{const p=source.programs.filter(p=>p.stage===stage&&p.matches.some(k=>JSON.stringify([...k].sort())===JSON.stringify([...kw].sort())));const unique=[...new Map(p.map(p=>[p.file,p])).values()];if(unique.length!==1)throw Error('Unresolved original keyword selection '+m.id);return unique[0];});}
export async function createModernMatcapSupport({THREE:T,sourceBytes,programBytes,expectedSourceSha256,expectedProgramSha256,acquireTexture,drawContext}){
 if(!T||!expectedSourceSha256||!expectedProgramSha256||typeof acquireTexture!=='function'||typeof drawContext!=='function')throw Error('Pinned receipts, THREE, texture leases and source drawContext required');
 if(await sha256(sourceBytes)!==expectedSourceSha256||await sha256(programBytes)!==expectedProgramSha256)throw Error('MatCap receipt hash mismatch');
 const source=JSON.parse(new TextDecoder().decode(sourceBytes)),programs=JSON.parse(new TextDecoder().decode(programBytes));
 if(source.schema!=='cantina-modern-matcap-source/1'||source.shader.id!=='resources.assets:712'||programs.sourceSha256!==expectedSourceSha256)throw Error('Native shader/source substitution');
 for(const p of source.programs)if(programs.programs[p.file]?.dxbcSha256!==p.dxbcSha256)throw Error('Native program substitution');
 const handles=new Set(),pending=new Set(),tokens=new WeakMap();let disposed=false;
 const alive=signal=>{if(signal?.aborted)throw aborted();if(disposed)throw Error('MatCap support disposed');};
 async function verifyGeometry({meshId,bytes}){alive();const mesh=source.meshes.find(m=>m.id===meshId);if(!mesh||await sha256(bytes)!==mesh.sha256)throw Error('Original mesh payload mismatch');alive();const token=Object.freeze({meshId,sha256:mesh.sha256});tokens.set(token,{mesh,bytes:new Uint8Array(bytes)});return token;}
 function checkGeometry(object,r,token,mode){const proof=tokens.get(token);if(!proof||proof.mesh.id!==r.mesh)throw Error('Verified original geometry token required');const {mesh,bytes}=proof;
  if(object.userData.nativeRendererId!==r.id||object.userData.nativeNodeId!==r.nodeId)throw Error('Renderer/node substitution');
  if(r.type==='SkinnedMeshRenderer'&&!['owner-deformed','three-native-skin'].includes(mode))throw Error('Explicit exclusive original skin owner required');
  if(mode==='owner-deformed'&&object.isSkinnedMesh||mode==='three-native-skin'&&!object.isSkinnedMesh)throw Error('Double/missing skin path');
  for(const name of ['position','normal','uv']){const a=object.geometry.getAttribute(name),d=mesh.attributes[name];if(!a||a.itemSize!==d.itemSize||a.count!==d.count||a.isInterleavedBufferAttribute||a.array.constructor!==Float32Array)throw Error('Geometry attribute substitution '+name);if(mode!=='owner-deformed'||name==='uv'){const actual=new Uint8Array(a.array.buffer,a.array.byteOffset,a.array.byteLength),expected=bytes.subarray(d.offset,d.offset+d.bytes);if(actual.length!==expected.length||actual.some((b,i)=>b!==expected[i]))throw Error('Original attribute mismatch '+name);}}
  const indices=[],groups=[];for(let i=0;i<r.groups.count;i++){const g=mesh.groups[r.groups.first+i];const d=mesh.attributes.index,a=new Uint32Array(bytes.buffer,bytes.byteOffset+d.offset,d.count);groups.push({start:indices.length,count:g.count,materialIndex:Math.min(i,r.materials.length-1)});indices.push(...a.subarray(g.start,g.start+g.count));}
  const a=object.geometry.index?.array;if(!a||a.length!==indices.length||a.some((v,i)=>v!==indices[i]))throw Error('Original topology substitution');
  if(JSON.stringify(object.geometry.groups)!==JSON.stringify(groups))throw Error('Original draw group substitution');
  if(mode==='owner-deformed'&&typeof object.userData.nativeMatcapPoseLease?.assertOriginalSource!=='function')throw Error('Parent verified immutable source/weighted-skin pose lease required');
  if(mode==='owner-deformed')object.userData.nativeMatcapPoseLease.assertOriginalSource({meshSha256:mesh.sha256,rendererId:r.id,meshId:r.mesh});
  if(mode==='three-native-skin'){const lease=object.userData.nativeMatcapPoseLease;if(typeof lease?.assertOriginalSource!=='function')throw Error('Verified native skin/bindpose lease required');lease.assertOriginalSource({meshSha256:mesh.sha256,rendererId:r.id,meshId:r.mesh});}
 }
 async function attach({object,rendererId,geometryToken,poseMode='rigid',signal}){
  alive(signal);const r=source.renderers.find(r=>r.id===rendererId);if(!r)throw Error('Non-target renderer');checkGeometry(object,r,geometryToken,poseMode);if(claims.has(object))throw Error('MatCap material lease already active');const claim={};claims.set(object,claim);const leases=[],made=[];let handle;
  try{
   const nativeMaterials=r.materials.map(id=>source.materials.find(m=>m.id===id)),selected=nativeMaterials.map(m=>selectedPrograms(source,m));
   for(let i=0;i<nativeMaterials.length;i++){const m=nativeMaterials[i],[vs,ps]=selected[i],uniforms={sourceColor:{value:new T.Vector4(0,0,0,0)}};
    // Both source totems have identically zero SineSize. COLOR0 is algebraically
    // dead; zero here is a specialization, NOT an engine fallback-stream claim.
    if(vs.index===150&&materialValues(source,m)._SineSize.slice(0,3).some(v=>v!==0))throw Error('Source cloth COLOR0 input unavailable');
    for(let c=0;c<5;c++)uniforms['c'+c]={value:Array.from({length:64},()=>new T.Vector4())};
    const textures=[...programs.programs[ps.file].glsl.matchAll(/uniform sampler2D tex(\d+)/g)].map(x=>Number(x[1]));
    for(const slot of textures){const property=['_MainTex','_Mask','_MatCap','_MatCapB','_ScanTex'][slot],binding=m.textures.find(t=>t.property===property),meta=source.textures.find(t=>t.id===binding?.texture),def=source.shader.properties.m_Props.find(p=>p.m_Name===property)?.m_DefTexture?.m_DefaultName;
     const l=await acquireTexture(meta??{id:null,property,sourceBuiltinDefault:def},{signal,role:property==='_Mask'?'raw-data':'raw-Gamma',materialId:m.id});if(!l||typeof l.release!=='function')throw Error('Texture lease required');leases.push(l);alive(signal);
     if(meta?l.pngSha256!==meta.pngSha256:l.sourceBuiltinDefault!==def)throw Error('Original texture/default substitution');
     if(!l.texture||l.texture.colorSpace!==T.NoColorSpace||l.texture.flipY!==false||l.coordinateContract!=='Unity-UV/image-flipped-once')throw Error('Raw texture/UV contract');
     if(meta){const settings=meta.metadata.m_TextureSettings,wrap=n=>[T.RepeatWrapping,T.ClampToEdgeWrapping,T.MirroredRepeatWrapping][n];if(l.texture.wrapS!==wrap(settings.m_WrapU)||l.texture.wrapT!==wrap(settings.m_WrapV)||l.texture.magFilter!==(settings.m_FilterMode===0?T.NearestFilter:T.LinearFilter))throw Error('Native texture sampler substitution');}
     uniforms['tex'+slot]={value:l.texture};
    }
    const material=new T.ShaderMaterial({uniforms,vertexShader:programs.programs[vs.file].glsl,fragmentShader:programs.programs[ps.file].glsl,transparent:true,blending:T.CustomBlending,blendSrc:T.SrcAlphaFactor,blendDst:T.OneMinusSrcAlphaFactor,blendSrcAlpha:T.SrcAlphaFactor,blendDstAlpha:T.OneMinusSrcAlphaFactor,depthWrite:true,depthTest:true,depthFunc:T.LessEqualDepth,side:T.FrontSide,toneMapped:false});
    material.userData={nativeShader:source.shader.id,shaderSha256:source.shader.serializedSha256,materialSha256:m.nativeSerializedSha256,rendererId:r.id,programs:[vs.index,ps.index],output:'raw-Gamma-no-encoding',poseMode};made.push(material);
   }
   alive(signal);const prior=object.material,before=object.onBeforeRender,installed=Array.isArray(prior)?prior.map((m,i)=>made[i]??m):made[0];object.material=installed;
   function update(frame){if(closed)return false;alive(signal);if(frame?.output!=='raw-Gamma-no-encoding'||frame?.coordinates!=='Unity-local-LH/column-major/D3D-clip01'||!frame?.named||!frame.provenance)throw Error('Explicit source/App review frame provenance required');for(let i=0;i<made.length;i++){const a=packNativeConstants(source,nativeMaterials[i],selected[i],frame.named);for(let c=0;c<5;c++)for(let row=0;row<64;row++)made[i].uniforms['c'+c].value[row].fromArray(a[c][row]);}return true;}
   const callback=function(renderer,scene,camera,...rest){before?.call(this,renderer,scene,camera,...rest);update(drawContext({object,renderer: r,camera}));};object.onBeforeRender=callback;
   let closed=false;const release=()=>{if(closed)return;closed=true;signal?.removeEventListener('abort',release);if(object.material===installed)object.material=prior;if(object.onBeforeRender===callback)object.onBeforeRender=before;if(claims.get(object)===claim)claims.delete(object);made.forEach(m=>m.dispose());leases.forEach(l=>l.release());handles.delete(handle);};
   handle={rendererId:r.id,materials:made,update,release,dispose:release,restore:release,cancel:release};handles.add(handle);signal?.addEventListener('abort',release,{once:true});return handle;
  }catch(e){made.forEach(m=>m.dispose());leases.forEach(l=>l.release());if(claims.get(object)===claim)claims.delete(object);throw e;}
 }
 return {source,verifyGeometry,capability(rendererId){const r=source.renderers.find(r=>r.id===rendererId);if(!r)return {supported:false,reason:'non-target'};try{r.materials.forEach(id=>selectedPrograms(source,source.materials.find(m=>m.id===id)));return {supported:true,rendererId,authoredVisible:r.authoredVisible,required:'Original geometry token; exclusive verified skin lease for skinned; explicit native/App-review named globals; borrowed raw textures',nativeFullOutputParity:false};}catch(e){return {supported:false,rendererId,reason:e.message};}},attach(options){const p=attach(options);pending.add(p);p.then(()=>pending.delete(p),()=>pending.delete(p));return p;},dispose(){if(disposed)return;disposed=true;for(const h of [...handles])h.release();},async settled(){await Promise.allSettled([...pending]);},diagnostics(){return {active:handles.size,pending:pending.size,disposed};}};
}
