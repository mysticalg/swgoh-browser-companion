import * as THREE from 'three';

/** Master Lit fragment equations recovered from resources.assets:712.
 * See assets/cantina-modern-matcap/programs/{458,490,522,554,586,602,650,666}-17.asm.
 * This adapter keeps the existing original skin/placement. Its default vertex
 * SH/forward baseline is an explicit APP review input. Rim lighting uses the
 * original 34-15 vertex equations only with explicit source material values;
 * live SH/forward globals and the final native output target remain unobserved.
 */
export const CHARACTER_MATCAP_PROGRAMS=Object.freeze({
 '0:0:0:0':'458-17','0:0:1:0':'490-17','0:1:0:0':'522-17','0:1:1:0':'554-17',
 '1:0:0:0':'586-17','1:0:0:1':'602-17','1:1:0:0':'650-17','1:1:0:1':'666-17',
});
export const CHARACTER_MATCAP_LIGHT_POLICY='APP neutral SH/forward baseline plus explicit source-authored native rim when present; native live SH/forward inputs unobserved';
const MASTER='Custom/MatCap/Master Lit',owners=new WeakMap(),white=[1,1,1,1],black=[0,0,0,1];
const finite=a=>Array.isArray(a)&&a.every(n=>Number.isFinite(n)&&Number.isFinite(Math.fround(n)));
const tint=(native,name)=>{const a=native.colors?.[name]??[.5,.5,.5,0];if(!finite(a)||a.length<3)throw Error('Invalid original native tint');return a.slice(0,3);};

export function nativeCharacterParameters(native){
 if(native?.shader!==MASTER)return {reason:'other-native-program'};
 const f=native.floats||{};
 if(['_Cloth','_Hologram','_Ghost','_Stealth'].some(k=>(f[k]??0)!==0))return {reason:'native-dynamic-variant-not-admitted'};
 const flags=['_MatCapMode','_GreenChannel','_GreenChannel2','_BlueChannel'].map(k=>f[k]??0);
 if(flags.some(v=>v!==0&&v!==1))return {reason:'unknown-native-enum'};
 const key=flags.join(':'),program=CHARACTER_MATCAP_PROGRAMS[key];if(!program)return {reason:'native-fragment-variant-not-recovered'};
 const scalars=['_Brightness','_BrightnessB','_IllumAmt'].map((k,i)=>f[k]??(i===2?0:1));if(!finite(scalars))return {reason:'invalid-native-scalar'};
 try{return {mode:flags[0],green:flags[1],green2:flags[2],blueTint:flags[3],brightness:scalars[0],brightnessB:scalars[1],illumination:scalars[2],tint:tint(native,'_Tint'),tint2:tint(native,'_Tint2'),tintB:tint(native,'_TintB'),program};}
 catch{return {reason:'invalid-native-tint'};}
}

export function nativeCharacterRimParameters(native){
 if(native?.shader!==MASTER)return {enabled:false,reason:'other-native-program'};
 const color=native.colors?._RimColor,power=native.floats?._RimPower,sign=native.floats?._RimSign;
 if(color===undefined||power===undefined||sign===undefined)return {enabled:false,reason:'native-rim-properties-missing'};
 if(!finite(color)||color.length!==4||!finite([power,sign]))return {enabled:false,reason:'native-rim-properties-invalid'};
 return {enabled:true,color:[...color],power,sign};
}

/** CPU review of the original unclamped 34-15 rim register sequence. Normal
 * and view direction are already in the same space; both are normalized here.
 */
export function nativeCharacterRim(native,{normal,viewDirection}={}){
 const p=nativeCharacterRimParameters(native);if(!p.enabled)return [0,0,0];
 if(![normal,viewDirection].every(v=>finite(v)&&v.length===3&&Math.hypot(...v)>0))throw TypeError('Finite nonzero native rim directions required');
 const n=Math.hypot(...normal),v=Math.hypot(...viewDirection),edge=1-Math.abs(normal.reduce((sum,x,i)=>sum+x/n*viewDirection[i]/v,0));
 // Preserve the separate edge factor and exp2(log2(edge)*power). The native
 // slice has no saturation/max on this branch, including signed RimSign.
 const raised=2**(Math.log2(edge)*p.power);
 return p.color.slice(0,3).map(color=>2*(raised*(edge*color*p.color[3])*p.sign));
}

/** Independent CPU form, compared against the recovered D3D register program
 * in tests. Texture samples are RGBA in the original Gamma arithmetic domain.
 */
export function nativeCharacterFragment(native,{base=black,mask=white,capA=black,capB=black,vertexLight=[1,1,1]}={}){
 const p=nativeCharacterParameters(native);if(p.reason)throw Error(p.reason);
 if(![base,mask,capA,capB].every(a=>finite(a)&&a.length===4)||!finite(vertexLight)||vertexLight.length!==3)throw TypeError('Finite raw native fragment samples required');
 const sat=x=>Math.max(0,Math.min(1,x)),g=p.green?sat(mask[1]*2-1):0,g2=p.green2?sat(1-mask[1]*2):0;
 const factor=capA.map(a=>(1-mask[0])+2*p.brightness*a*mask[0]);
 if(p.mode)for(let c=0;c<4;c++)factor[c]*=mask[0]+2*p.brightnessB*capB[c]*(1-mask[0]);
 const out=base.map((v,c)=>v*factor[c]);
 for(let c=0;c<3;c++){
  out[c]*=vertexLight[c]*(1-g+2*p.tint[c]*g)*(1-g2+2*p.tint2[c]*g2);
  out[c]*=p.blueTint?(1-mask[2]+2*p.tintB[c]*mask[2]):(1+mask[2]*p.illumination);
 }
 return out;
}

/** The captured owning Master Lit pass is fixed Cull Back, ZWrite On,
 * ZTest LEqual, SrcAlpha/OneMinusSrcAlpha. Older GLBs did not retain `pass`;
 * use that recovered source state, not their generic doubleSided=true export.
 */
export function applyNativeCharacterPass(material,native){
 if(native?.shader!==MASTER)return false;
 const p=native.pass||{culling:2,depthWrite:true,srcBlend:5,dstBlend:10};
 const factors=[THREE.ZeroFactor,THREE.OneFactor,THREE.DstColorFactor,THREE.SrcColorFactor,THREE.OneMinusDstColorFactor,THREE.SrcAlphaFactor,THREE.OneMinusSrcColorFactor,THREE.DstAlphaFactor,THREE.OneMinusDstAlphaFactor,THREE.SrcAlphaSaturateFactor,THREE.OneMinusSrcAlphaFactor];
 if(![0,1,2].includes(p.culling)||typeof p.depthWrite!=='boolean'||!Number.isInteger(p.srcBlend)||!Number.isInteger(p.dstBlend)||!factors[p.srcBlend]||!factors[p.dstBlend])throw Error('Invalid recovered native character pass');
 material.side=[THREE.DoubleSide,THREE.BackSide,THREE.FrontSide][p.culling];material.depthWrite=p.depthWrite;material.depthTest=true;material.depthFunc=THREE.LessEqualDepth;
 material.blending=THREE.CustomBlending;material.blendSrc=factors[p.srcBlend];material.blendDst=factors[p.dstBlend];material.blendSrcAlpha=material.blendSrc;material.blendDstAlpha=material.blendDst;material.blendEquation=material.blendEquationAlpha=THREE.AddEquation;
 material.transparent=p.srcBlend!==1||p.dstBlend!==0;material.forceSinglePass=true;return true;
}

const FRAGMENT=/* glsl */`
uniform sampler2D nativeCharacterMask;
uniform sampler2D nativeCharacterCapB;
uniform vec3 nativeCharacterTint,nativeCharacterTint2,nativeCharacterTintB;
uniform float nativeCharacterBrightness,nativeCharacterBrightnessB,nativeCharacterIllumination;
varying vec2 nativeCharacterCapUv;
varying vec3 nativeCharacterLighting;
vec4 originalCharacterResponse(vec4 base,vec4 mask,vec4 capA,vec4 capB){
 vec4 response=vec4(1.0-mask.r)+2.0*nativeCharacterBrightness*capA*mask.r;
 #if NATIVE_CHARACTER_DUAL == 1
  response*=vec4(mask.r)+2.0*nativeCharacterBrightnessB*capB*(1.0-mask.r);
 #endif
 vec4 result=base*response;vec3 tint=vec3(1.0);
 #if NATIVE_CHARACTER_GREEN == 1
  float green=clamp(mask.g*2.0-1.0,0.0,1.0);tint*=vec3(1.0-green)+2.0*nativeCharacterTint*green;
 #endif
 #if NATIVE_CHARACTER_GREEN2 == 1
  float green2=clamp(1.0-mask.g*2.0,0.0,1.0);tint*=vec3(1.0-green2)+2.0*nativeCharacterTint2*green2;
 #endif
 result.rgb*=tint*nativeCharacterLighting;
 #if NATIVE_CHARACTER_BLUE_TINT == 1
  result.rgb*=vec3(1.0-mask.b)+2.0*nativeCharacterTintB*mask.b;
 #else
  result.rgb*=1.0+mask.b*nativeCharacterIllumination;
 #endif
 return result;
}
`;

const VERTEX=/* glsl */`
varying vec2 nativeCharacterCapUv;
varying vec3 nativeCharacterLighting;
uniform vec3 nativeCharacterVertexLight;
#if NATIVE_CHARACTER_RIM == 1
 uniform vec4 nativeCharacterRimColor;
 uniform float nativeCharacterRimPower,nativeCharacterRimSign;
#endif
`;
const VERTEX_LIGHT=/* glsl */`
nativeCharacterLighting=nativeCharacterVertexLight;
#if NATIVE_CHARACTER_RIM == 1
 // 34-15 uses ObjectToWorld for the lighting normal, unlike its inverse-
 // transpose MatCap normal. Rigid view rotation preserves their world dot.
 // objectNormal is the existing current skinned normal; defaultnormal_vertex
 // writes a different transformedNormal variable and leaves it intact.
 vec3 nativeCharacterRimNormal=normalize(mat3(modelViewMatrix)*objectNormal);
 vec3 nativeCharacterRimView=normalize(-mvPosition.xyz);
 float nativeCharacterRimEdge=1.0-abs(dot(nativeCharacterRimView,nativeCharacterRimNormal));
 vec3 nativeCharacterRimValue=nativeCharacterRimEdge*nativeCharacterRimColor.rgb;
 float nativeCharacterRimRaised=exp2(log2(nativeCharacterRimEdge)*nativeCharacterRimPower);
 nativeCharacterRimValue*=nativeCharacterRimColor.a;
 nativeCharacterRimValue=nativeCharacterRimRaised*nativeCharacterRimValue;
 nativeCharacterRimValue*=nativeCharacterRimSign;
 nativeCharacterLighting=2.0*nativeCharacterRimValue+nativeCharacterVertexLight;
#endif
`;

export async function prepareNativeCharacterMaterials(gltf,{vertexLight=[1,1,1],vertexLightProvenance=CHARACTER_MATCAP_LIGHT_POLICY}={}){
 if(!gltf?.scene?.isObject3D||!finite(vertexLight)||vertexLight.length!==3||vertexLight.some(v=>v<0)||typeof vertexLightProvenance!=='string'||!vertexLightProvenance)throw TypeError('Original GLB and explicit finite character light policy required');
 if(owners.has(gltf.scene))throw Error('Native character materials already prepared');
 const token={},made=new Set(),textures=new Set(),rawBySource=new Map(),sourceMaterials=new Set(),converted=new Map(),records=[],fallbackReasons={},zeroRimReasons={};let single=0,dual=0,passFallback=0,rimMaterials=0,zeroRimMaterials=0,disposed=false,transferred=false,transfer=null;
 owners.set(gltf.scene,token);gltf.scene.traverse(node=>{if(node.isMesh)for(const m of [node.material].flat())sourceMaterials.add(m);});
 function raw(source){if(rawBySource.has(source))return rawBySource.get(source);const t=source.clone();t.colorSpace=THREE.NoColorSpace;t.flipY=false;t.matrixAutoUpdate=false;t.matrix.identity();t.needsUpdate=true;rawBySource.set(source,t);textures.add(t);return t;}
 const builtin=new Map();function constant(color){const key=color.join(',');if(builtin.has(key))return builtin.get(key);const t=new THREE.DataTexture(new Uint8Array(color.map(v=>v*255)),1,1);t.colorSpace=THREE.NoColorSpace;t.flipY=false;t.needsUpdate=true;builtin.set(key,t);textures.add(t);return t;}
 async function slot(native,name,color){const index=native.textures?.[name]?.index;if(index===undefined)return constant(color);if(!Number.isSafeInteger(index)||index<0||!gltf.parser?.getDependency)throw Error('Original native character texture dependency unavailable');const texture=await gltf.parser.getDependency('texture',index);if(!texture?.isTexture)throw Error('Original native character texture unavailable');return raw(texture);}
 function fallback(source,native,reason){const copy=source.clone();copy.onBeforeCompile=source.onBeforeCompile;copy.customProgramCacheKey=source.customProgramCacheKey;applyNativeCharacterPass(copy,native);made.add(copy);converted.set(source,copy);passFallback++;fallbackReasons[reason]=(fallbackReasons[reason]||0)+1;}
 try{
  for(const source of sourceMaterials){
   const native=source?.userData.nativeMaterial;if(native?.shader!==MASTER)continue;
   const p=nativeCharacterParameters(native);if(p.reason){fallback(source,native,p.reason);continue;}const rim=nativeCharacterRimParameters(native);
   const loaded=await Promise.allSettled([slot(native,'_Mask',white),slot(native,'_MatCap',black),p.mode?slot(native,'_MatCapB',black):Promise.resolve(constant(black))]);
   // Wait for every decoder even on a failed slot. A late successful decoder
   // must not allocate another texture after this material owner is released.
   if(loaded.some(row=>row.status==='rejected')){fallback(source,native,'native-texture-unavailable');continue;}
   const [mask,capA,capB]=loaded.map(row=>row.value);
   const material=new THREE.MeshMatcapMaterial({name:source.name,map:source.map?raw(source.map):constant(black),matcap:capA,color:0xffffff,opacity:1,fog:false,toneMapped:false});
   material.userData={...source.userData,nativeCharacterMaterial:{program:p.program,mode:p.mode,source:'resources.assets:712 original recovered fragment',vertexLightProvenance,nativeLiveLightingVerified:false,rim:{...rim,source:'resources.assets:712 programs/34-15.asm source-authored material inputs'}}};
   // Direct properties keep auxiliary texture ownership visible to the existing
   // source provider's texture/resource accounting and disposal traversal.
   material.nativeCharacterMask=mask;material.nativeCharacterCapB=capB;
   material.defines={NATIVE_CHARACTER_DUAL:p.mode,NATIVE_CHARACTER_GREEN:p.green,NATIVE_CHARACTER_GREEN2:p.green2,NATIVE_CHARACTER_BLUE_TINT:p.blueTint,NATIVE_CHARACTER_RIM:Number(rim.enabled)};applyNativeCharacterPass(material,native);
   material.onBeforeCompile=shader=>{
    Object.assign(shader.uniforms,{nativeCharacterMask:{value:mask},nativeCharacterCapB:{value:capB},nativeCharacterTint:{value:new THREE.Vector3(...p.tint)},nativeCharacterTint2:{value:new THREE.Vector3(...p.tint2)},nativeCharacterTintB:{value:new THREE.Vector3(...p.tintB)},nativeCharacterVertexLight:{value:new THREE.Vector3(...vertexLight)},nativeCharacterBrightness:{value:p.brightness},nativeCharacterBrightnessB:{value:p.brightnessB},nativeCharacterIllumination:{value:p.illumination}});
    if(rim.enabled)Object.assign(shader.uniforms,{nativeCharacterRimColor:{value:new THREE.Vector4(...rim.color)},nativeCharacterRimPower:{value:rim.power},nativeCharacterRimSign:{value:rim.sign}});
    shader.vertexShader=VERTEX+'\n'+shader.vertexShader;
    // Unlike Three's default view-dependent MatCap basis, the native vertex
    // program uses normalized view-space inverse-transpose normal XY. GLB PNG
    // texture convention requires the one V reflection already used for UVs.
    shader.vertexShader=shader.vertexShader.replace('#include <skinnormal_vertex>','#include <skinnormal_vertex>\nvec3 nativeCharacterViewNormal=normalize(normalMatrix*objectNormal);nativeCharacterCapUv=vec2(nativeCharacterViewNormal.x*.5+.5,.5-nativeCharacterViewNormal.y*.5);');
    shader.vertexShader=shader.vertexShader.replace('#include <project_vertex>','#include <project_vertex>\n'+VERTEX_LIGHT);
    shader.fragmentShader=FRAGMENT+'\n'+shader.fragmentShader;
    shader.fragmentShader=shader.fragmentShader.replace('vec3 outgoingLight = diffuseColor.rgb * matcapColor.rgb;',`vec4 nativeCharacterResult=originalCharacterResponse(diffuseColor,texture2D(nativeCharacterMask,vMapUv),texture2D(matcap,nativeCharacterCapUv),texture2D(nativeCharacterCapB,nativeCharacterCapUv));diffuseColor.a=nativeCharacterResult.a;vec3 outgoingLight=nativeCharacterResult.rgb;`);
    shader.fragmentShader=shader.fragmentShader.replace('#include <colorspace_fragment>','// Original character program writes Gamma-domain RGB.');
   };
   material.customProgramCacheKey=()=>`native-character-master-lit-${p.program}-glb-uv-rim${Number(rim.enabled)}-v2`;made.add(material);converted.set(source,material);if(p.mode)dual++;else single++;if(rim.enabled)rimMaterials++;else{zeroRimMaterials++;zeroRimReasons[rim.reason]=(zeroRimReasons[rim.reason]||0)+1;}
  }
  gltf.scene.traverse(node=>{if(!node.isMesh)return;const original=node.material,installed=Array.isArray(original)?original.map(m=>converted.get(m)||m):converted.get(original)||original;if(installed!==original){records.push({node,original,installed});node.material=installed;}});
 }catch(error){dispose();throw error;}
 function adoptForProvider(){
  if(disposed)throw Error('Native character material owner already disposed');if(transfer)return transfer;
  // The provider unions this complete resource roster with the final render
  // root, disposes each resource once and closes each unique image once. This
  // includes retired GLTF materials and lazy texture dependencies that are no
  // longer reachable through the replacement materials after a failed slot.
  transferred=true;transfer={materials:[...new Set([...sourceMaterials,...made])],textures:[...new Set([...rawBySource.keys(),...textures])]};return transfer;
 }
 function dispose(){if(disposed)return;disposed=true;if(!transferred){for(const r of records)if(r.node.material===r.installed)r.node.material=r.original;for(const m of made)m.dispose();for(const t of textures)t.dispose();}if(owners.get(gltf.scene)===token)owners.delete(gltf.scene);}
 return {dispose,adoptForProvider,diagnostics:()=>({disposed,transferred,single,dual,passFallback,fallbackReasons,converted:single+dual,newMaterials:made.size,rawTextures:textures.size,sourceGeometryPreserved:true,sourceSkinPreserved:true,nativeFragmentEquations:true,nativeLiveLightingVerified:false,rimMaterials,zeroRimMaterials,zeroRimReasons,rimSource:'resources.assets:712 programs/34-15.asm source-authored material inputs; no inferred defaults',vertexLight:[...vertexLight],vertexLightProvenance,texturePolicy:'Original images; raw Gamma; GLB main/mask UVs and one MatCap V reflection',passSource:'resources.assets:712 recovered CullBack/ZWriteOn/LEqual/SrcAlpha OneMinusSrcAlpha or explicit native pass'})};
}
