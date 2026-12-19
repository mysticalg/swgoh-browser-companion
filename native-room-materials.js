import * as THREE from 'three';

export function decodeNativeLightmap(sample,multiplier=5){return sample.slice(0,3).map(value=>value*sample[3]*multiplier);}

export function applyNativePassState(material,native){
 const state=native?.pass;if(!state)return;
 material.side=[THREE.DoubleSide,THREE.BackSide,THREE.FrontSide][state.culling]??material.side;
 material.depthWrite=state.depthWrite;
 const blend=[THREE.ZeroFactor,THREE.OneFactor,THREE.DstColorFactor,THREE.SrcColorFactor,THREE.OneMinusDstColorFactor,THREE.SrcAlphaFactor,THREE.OneMinusSrcColorFactor,THREE.DstAlphaFactor,THREE.OneMinusDstAlphaFactor,THREE.SrcAlphaSaturateFactor,THREE.OneMinusSrcAlphaFactor];
 if(blend[state.srcBlend]!==undefined&&blend[state.dstBlend]!==undefined){
  material.transparent=state.srcBlend!==1||state.dstBlend!==0;
  material.blending=material.transparent?THREE.CustomBlending:THREE.NoBlending;material.blendSrc=blend[state.srcBlend];material.blendDst=blend[state.dstBlend];
 }
}

// These recovered room programs operate in Unity's gamma-space pipeline.
// Keep texture/colour arithmetic in that space and write display-gamma RGB
// directly. Avoid decoding then re-encoding every fragment just to cancel it.
// A future linear post-processing target would need an explicit conversion.
export function enableNativeGammaOutput(material){
 if(material.map){material.map.colorSpace=THREE.NoColorSpace;material.map.needsUpdate=true;}
 material.toneMapped=false;
 const previous=material.onBeforeCompile,key=material.customProgramCacheKey();
 material.onBeforeCompile=shader=>{
  previous.call(material,shader);
  shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>','// NATIVE_ROOM_GAMMA_OUTPUT\n#include <opaque_fragment>');
  shader.fragmentShader=shader.fragmentShader.replace('#include <colorspace_fragment>','// Native program already writes display-gamma RGB.');
 };
 material.customProgramCacheKey=()=>key+'-native-gamma-v2';
}

export function installNativeEmissiveMask(material,mask,amount){
 if(!mask||!material.map)return;
 const previous=material.onBeforeCompile,key=material.customProgramCacheKey();
 material.onBeforeCompile=shader=>{
  previous.call(material,shader);shader.uniforms.nativeRoomEmissiveMask={value:mask};shader.uniforms.nativeRoomIllum={value:amount};
  shader.fragmentShader='uniform sampler2D nativeRoomEmissiveMask;uniform float nativeRoomIllum;\n'+shader.fragmentShader;
  // Native pixel program samples _Mask with _MainTex's UV, not _Mask_ST.
  shader.fragmentShader=shader.fragmentShader.replace('#include <opaque_fragment>','outgoingLight*=1.0+texture2D(nativeRoomEmissiveMask,vMapUv).b*nativeRoomIllum;\n#include <opaque_fragment>');
 };
 material.customProgramCacheKey=()=>key+'-native-illum-v1';
}

export async function applyNativeRoomLightmaps(gltf){
 const variants=new Map(),pending=[];
 gltf.scene.traverse(mesh=>{
  if(!mesh.isMesh||!mesh.geometry.hasAttribute('uv1'))return;
  let record=null;for(let node=mesh;node&&!record;node=node.parent)record=node.userData.nativeLightmap;
  if(!record||!Number.isInteger(record.index)||record.index<0)return;
  pending.push({mesh,record});
 });
 let count=0;
 for(const {mesh,record} of pending){
  const texture=await gltf.parser.getDependency('texture',record.index);texture.colorSpace=THREE.NoColorSpace;
  const convert=base=>{
   if(base.userData.nativeMaterial?.shader?.includes('/Holo/'))return base;
   const key=base.uuid+':'+record.index;if(variants.has(key))return variants.get(key);
   const material=base.clone(),previous=base.onBeforeCompile,programKey=base.customProgramCacheKey();
   material.userData.nativeLightmap=record;
   material.onBeforeCompile=shader=>{
    previous.call(base,shader);shader.uniforms.nativeRoomLightmap={value:texture};shader.uniforms.nativeRoomLightmapDecode={value:record.decodeMultiplier};
    shader.vertexShader='#ifndef USE_UV1\nattribute vec2 uv1;\n#endif\nvarying vec2 nativeRoomLightUv;\n'+shader.vertexShader;
    shader.vertexShader=shader.vertexShader.replace('#include <uv_vertex>','#include <uv_vertex>\nnativeRoomLightUv=uv1;');
    shader.fragmentShader='uniform sampler2D nativeRoomLightmap;uniform float nativeRoomLightmapDecode;varying vec2 nativeRoomLightUv;\n'+shader.fragmentShader;
    shader.fragmentShader=shader.fragmentShader.replace('// NATIVE_ROOM_GAMMA_OUTPUT','vec4 nativeRoomBaked=texture2D(nativeRoomLightmap,nativeRoomLightUv);\noutgoingLight*=nativeRoomBaked.rgb*nativeRoomBaked.a*nativeRoomLightmapDecode;\n// NATIVE_ROOM_GAMMA_OUTPUT');
   };
   material.customProgramCacheKey=()=>programKey+'-native-rgbm-v1';variants.set(key,material);return material;
  };
  mesh.material=Array.isArray(mesh.material)?mesh.material.map(convert):convert(mesh.material);count++;
 }
 return count;
}
