import * as THREE from 'three';

// Recovered from the native D3D11 vertex/pixel programs for
// Custom/Holo/Holo Unlit(No Lightmap), including _RIM_ON and _RIM_OFF.
export function nativeHologramOutput({base,holo,fast,slow,rim=[0,0,0],blend,opacity,pixelY}){
 return {rgb:base.map((value,i)=>value+(1.5*(value*holo[i]+fast[i]*.25+slow[i]*holo[i]+rim[i])-value)*blend),alpha:(1-blend+Math.floor(2*((pixelY*.25)%1)))*opacity};
}

export function installNativeHologram(material,native,scan,time){
 const values=native.floats||{},holo=native.colors?._HoloColor||[.25,.5,1,1];
 const tint=native.colors?._Tint||[.5,.5,.5,1];material.color.setRGB(tint[0]*2,tint[1]*2,tint[2]*2);
 material.side=THREE.FrontSide;material.depthWrite=true;material.transparent=true;
 material.onBeforeCompile=shader=>{
  Object.assign(shader.uniforms,{nativeHoloTime:time,nativeHoloColor:{value:new THREE.Vector4(...holo)},nativeHoloBlend:{value:values._EffectBlend??0},nativeHoloOpacity:{value:values._TransparencyAmt??1},nativeHoloRim:{value:values._Rim??1},nativeHoloRimPower:{value:values._RimPower??2},nativeHoloMorph:{value:values._MorphAmt??1},nativeHoloMorphFPS:{value:values._MorphFPS??14}});
  if(scan)shader.uniforms.nativeHoloScan={value:scan};
  const common='uniform float nativeHoloTime;uniform vec4 nativeHoloColor;uniform float nativeHoloBlend;varying vec4 nativeHoloScreen;varying vec3 nativeHoloVertexRim;';
  shader.vertexShader=common+'uniform float nativeHoloRim;uniform float nativeHoloRimPower;uniform float nativeHoloMorph;uniform float nativeHoloMorphFPS;\n'+shader.vertexShader;
  shader.vertexShader=shader.vertexShader.replace('#include <project_vertex>',`#include <project_vertex>
vec3 nativeViewNormal=normalize(mat3(modelViewMatrix)*normal);
float nativeEdge=1.0-abs(dot(normalize(-mvPosition.xyz),nativeViewNormal));
nativeHoloVertexRim=2.0*nativeHoloColor.a*nativeHoloColor.rgb*pow(max(0.0,nativeEdge),nativeHoloRimPower+1.0)*nativeHoloRim;
mvPosition.x+=sin(mvPosition.y*nativeHoloMorphFPS*nativeHoloTime)*0.03125*nativeHoloMorph*nativeHoloBlend;
gl_Position=projectionMatrix*mvPosition;
nativeHoloScreen=vec4(gl_Position.xy*.5+gl_Position.ww*.5,gl_Position.zw);`);
  shader.fragmentShader=common+`uniform float nativeHoloOpacity;${scan?'uniform sampler2D nativeHoloScan;':''}\n`+shader.fragmentShader;
  shader.fragmentShader=shader.fragmentShader.replace('#include <map_fragment>',`#include <map_fragment>
vec2 nativeScreen=nativeHoloScreen.xy/nativeHoloScreen.w;
${scan?`vec3 nativeFast=texture2D(nativeHoloScan,vec2(nativeScreen.x,1.0-(nativeScreen.y*.2+nativeHoloTime*5.0))).rgb;
vec3 nativeSlow=texture2D(nativeHoloScan,vec2(nativeScreen.x,1.0-(nativeScreen.y*2.0+nativeHoloTime*.15))).rgb;`:'vec3 nativeFast=vec3(1.0);vec3 nativeSlow=vec3(1.0);'}
vec3 nativeBase=diffuseColor.rgb;
diffuseColor.rgb=mix(nativeBase,1.5*(nativeBase*nativeHoloColor.rgb+nativeFast*.25+nativeSlow*nativeHoloColor.rgb+nativeHoloVertexRim),nativeHoloBlend);
diffuseColor.a=(1.0-nativeHoloBlend+floor(2.0*fract(gl_FragCoord.y*.25)))*nativeHoloOpacity;`);
 };
 material.customProgramCacheKey=()=>`cantina-native-dxbc-holo-v1-${Boolean(scan)}`;
}
