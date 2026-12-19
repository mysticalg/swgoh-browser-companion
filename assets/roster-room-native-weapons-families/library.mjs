// Original blade effects remain separate from character anatomy and native skin.
export const SOURCE_SHA256='fa605d8a5fe31127f0284fdea89df59ee201f8a107b23c2ae88d616f58e864ff';
export const AUDIT_SHA256='5c889c857054933493cb031a5a0cfab65eadf0b9d46c34972e5481af07feec86';
export const vertexShader=`attribute vec4 color;varying vec4 vColor;varying vec2 vUV;uniform vec4 uST;void main(){vColor=color;vUV=uv*uST.xy+uST.zw;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`;
export const fragmentShader=`uniform sampler2D uMain;uniform vec4 uTint;varying vec4 vColor;varying vec2 vUV;void main(){vec4 c=(vColor+vColor)*uTint*texture2D(uMain,vUV);gl_FragColor=vec4(c.rgb,clamp(c.a,0.,1.));}`;
const fail=(reason,detail={})=>({ready:false,reason,...detail});
const finite=(a,n)=>Array.isArray(a)&&a.length===n&&a.every(Number.isFinite);
const component=(n,type)=>n.components.find(c=>c.type===type);
export function nativeFragment(vertexColor,tint,texel){const c=vertexColor.map((v,i)=>Math.fround(Math.fround(Math.fround(v+v)*tint[i])*texel[i]));c[3]=Math.min(1,Math.max(0,c[3]));return c;}
export function nativeCurve(curve,time){
 const keys=curve.m_Curve;if(!keys.length)return null;if(time<=keys[0].time)return keys[0].value;if(time>=keys.at(-1).time)return keys.at(-1).value;
 const b=keys.findIndex(k=>k.time>time),a=keys[b-1],z=keys[b];if(a.weightedMode||z.weightedMode)throw Error('Weighted source curve needs native weighted evaluator');
 const dt=z.time-a.time,t=(time-a.time)/dt,t2=t*t,t3=t2*t;return (2*t3-3*t2+1)*a.value+(t3-2*t2+t)*dt*a.outSlope+(-2*t3+3*t2)*z.value+(t3-t2)*dt*z.inSlope;
}
export function describeWeaponModel({source,audit},modelKey,modelSha256){
 const audited=audit.models.find(m=>m.modelKey===modelKey);if(!audited)return fail('model-not-in-pinned-native-audit');
 if(audited.modelSha256!==modelSha256)return fail('model-sha256-mismatch');
 const original=source.models.find(m=>m.modelKey===modelKey);return {ready:!!original,modelKey,modelSha256,effects:original?.effects||audited.effects,reason:original?'native-assets-recovered-particle-vertices-unavailable':audited.effects.length?'family-not-yet-recovered':'no-native-saber-effect-in-this-prefab',originalVertexStreamReady:false,sourceDerivedConstantPlayer:!!original};
}
export function attachmentFor({source,audit},request){
 const row=describeWeaponModel({source,audit},request.modelKey,request.modelSha256);if(!row.ready)return row;
 const fx=row.effects.find(e=>e.rootTransformPathId===request.rootTransformPathId);if(!fx)return fail('effect-source-transform-mismatch');
 // The owner chooses the first actual exported source-ID ancestor. Names are never keys.
 const ids=new Set(request.exportedSourceTransformIds||[]),ancestor=fx.attachmentAncestors.find(a=>ids.has(a.transformPathId));if(!ancestor)return fail('no-exact-exported-source-transform-ancestor');
 const chain=fx.attachmentAncestors.slice(0,fx.attachmentAncestors.indexOf(ancestor)).reverse().map(n=>({transformPathId:n.transformPathId,matrix:n.matrix}));chain.push({transformPathId:fx.rootTransformPathId,matrix:fx.nodes[0].matrix});
 return {ready:true,modelKey:request.modelKey,modelSha256:request.modelSha256,sourceBundleSha256:row.effects[0].sourceBundleSha256||source.models.find(m=>m.modelKey===request.modelKey).sourceBundleSha256,ancestorTransformPathId:ancestor.transformPathId,rootTransformPathId:fx.rootTransformPathId,sourceLocalChain:chain,coordinateContract:'ORIGINAL Unity local TRS; owner applies its N*inverse(M), ONE handedness conversion and native pose; no normalization by FX extent',originalVertexStreamReady:false,sourceDerivedConstantPlayer:true,reason:'source-derived-constant-player-available-original-CPU-vertex-parity-unproved',fullFxBounds:null,anatomicalBoundsModified:false};
}
export function createNativeWeaponLibrary({THREE,source,audit,textureProvider,verifyNativeFrame}){
 if(source.schema!=='native-roster-weapons/v1'||audit.schema!==source.schema)throw Error('Unexpected native weapons schema');
 let dead=false;const live=new Set();
 return {
  describe:(key,sha)=>describeWeaponModel({source,audit},key,sha),attachment:r=>attachmentFor({source,audit},r),
  async createLayer(request){
   if(dead)return fail('library-disposed');const row=describeWeaponModel({source,audit},request.modelKey,request.modelSha256);if(!row.ready)return row;
   const fx=row.effects.find(e=>e.rootTransformPathId===request.rootTransformPathId),node=fx?.nodes.find(n=>component(n,'ParticleSystemRenderer')?.pathId===request.rendererPathId);if(!node)return fail('renderer-source-identity-mismatch');
   const renderer=component(node,'ParticleSystemRenderer'),particle=component(node,'ParticleSystem'),frame=request.nativeFrame;
   if(!frame)return fail('original-stretched-billboard-vertices-not-yet-replayed',{particleSystemPathId:particle?.pathId,rendererPathId:renderer.pathId});
   if(frame.schema!=='original-particle-vertices/v1'||frame.source!=='source-replayed-native-vertex-output'||frame.coordinateSpace!=='native-renderer-local'||frame.rendererSha256!==renderer.sha256||frame.particleSystemSha256!==particle?.sha256||!finite(frame.bounds?.min,3)||!finite(frame.bounds?.max,3)||!Array.isArray(frame.sourceCodeSha256)||!frame.sourceCodeSha256.length||!frame.sourceCodeSha256.every(s=>/^[a-f0-9]{64}$/.test(s)))return fail('unverified-native-particle-vertex-frame');
   if(request.keywordBranch!=='original-no-fog-no-soft')return fail('native-fog-or-soft-particle-inputs-required');
   const positions=frame.positions,colors=frame.colors,uvs=frame.uvs,indices=frame.indices,n=positions?.length/3;
   if(!Number.isInteger(n)||n<3||n>4096||!finite(positions,n*3)||!finite(colors,n*4)||!finite(uvs,n*2)||!Array.isArray(indices)||indices.length>24576||indices.length%3||indices.some(i=>!Number.isInteger(i)||i<0||i>=n)||positions.some((v,i)=>v<frame.bounds.min[i%3]-1e-5||v>frame.bounds.max[i%3]+1e-5))return fail('malformed-native-particle-vertex-frame');
   // A self-declared JSON schema/hash is not native geometry evidence. The owner
   // must independently replay/check the source producer; no producer is bundled.
   if(typeof verifyNativeFrame!=='function'||verifyNativeFrame(frame,{model:row,effect:fx,node,renderer,particle})!==true)return fail('native-particle-source-replay-verifier-required');
   const materialPtr=renderer.tree.m_Materials.find(p=>String(p.m_PathID)!=='0'),mat=fx.references[Object.keys(fx.references).find(k=>k.endsWith(':'+materialPtr.m_PathID))];
   if(mat?.shader?.name!=='Legacy Shaders/Particles/Additive')return fail('source-shader-not-supported');
   const p=mat.tree.m_SavedProperties,te=p.m_TexEnvs.find(([k])=>k==='_MainTex')[1],texture=Object.values(fx.references).find(r=>r.type==='Texture2D'&&r.pathId===String(te.m_Texture.m_PathID)),tint=p.m_Colors.find(([k])=>k==='_TintColor')[1];
   const lease=await textureProvider(texture);if(dead||request.signal?.aborted){lease?.release?.();return fail('cancelled');}
   if(!lease?.texture?.isTexture||lease.pngSha256!==texture.image.sha256||lease.texture.colorSpace!==THREE.NoColorSpace){lease?.release?.();return fail('original-raw-texture-contract-mismatch');}
   const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));geometry.setAttribute('color',new THREE.Float32BufferAttribute(colors,4));geometry.setAttribute('uv',new THREE.Float32BufferAttribute(uvs,2));geometry.setIndex(indices);geometry.computeBoundingBox();geometry.computeBoundingSphere();
   const material=new THREE.ShaderMaterial({vertexShader,fragmentShader,uniforms:{uMain:{value:lease.texture},uTint:{value:new THREE.Vector4(tint.r,tint.g,tint.b,tint.a)},uST:{value:new THREE.Vector4(te.m_Scale.x,te.m_Scale.y,te.m_Offset.x,te.m_Offset.y)}},transparent:true,blending:THREE.CustomBlending,blendSrc:THREE.SrcAlphaFactor,blendDst:THREE.OneFactor,blendSrcAlpha:THREE.SrcAlphaFactor,blendDstAlpha:THREE.OneFactor,blendEquation:THREE.AddEquation,side:THREE.DoubleSide,depthWrite:false,depthTest:true,depthFunc:THREE.LessEqualDepth,toneMapped:false});
   const mesh=new THREE.Mesh(geometry,material);mesh.name='original-native-saber-particle-output';mesh.userData={nativeWeaponRendererPathId:renderer.pathId,sourceCodeSha256:frame.sourceCodeSha256,fullFxBounds:frame.bounds,anatomy:false};
   let mask;const before=mesh.onBeforeRender;mesh.onBeforeRender=function(r,...args){before.call(this,r,...args);const gl=r.getContext();mask=gl.getParameter(gl.COLOR_WRITEMASK);r.state.buffers.color.setLocked(true);gl.colorMask(true,true,true,false);};
   const after=mesh.onAfterRender;mesh.onAfterRender=function(r,...args){try{after.call(this,r,...args);}finally{r.state.buffers.color.setLocked(false);r.state.buffers.color.reset();if(mask)r.getContext().colorMask(...mask);mask=null;}};
   let released=false;const handle={ready:true,mesh,fullFxBounds:frame.bounds,dispose(){if(released)return;released=true;live.delete(handle);mesh.removeFromParent();geometry.dispose();material.dispose();lease.release?.();}};live.add(handle);return handle;
  },
  diagnostics:()=>({disposed:dead,layers:live.size,nativeCpuVertexParityReady:false,reason:'Native CPU particle birth/stretch/inherited-velocity preparation still needs independent replay; no fabricated blade geometry'}),
  dispose(){if(dead)return;dead=true;for(const h of [...live])h.dispose();}
 };
}
