// Original authored-off ship variants + static Imperial architecture programs.
// Raw/Gamma source arithmetic. SH/key/point inputs are explicitly APP display lights.
export const APP_DISPLAY_LIGHTING={ambientLinear:[.24,.24,.24],keyColor:[.65,.65,.68],keyDirection:[.4,.8,.3]};
export async function createNativeMaterial({THREE:T,native,glb,texture,lightmap,lighting=APP_DISPLAY_LIGHTING,hasVertexColor=false}){
 const ship=native.shader==='Custom/MatCap/Master Lit Ship',floor=native.shader==='Legacy Shaders/Particles/Additive',spaceAdditive=native.shader==='Custom/Env/Additive Cull'||native.shader==='Custom/Env/Planet Shader Unlit 2022 (Additive)',additive=native.shader==='Custom/Unlit/Texture (Additive)'||floor||spaceAdditive,lm=native.shader.includes('(Lightmap'),haze=native.shader==='Custom/Unlit/Haze Skybox',tint=native.shader==='Unlit/Transparent Tint',plain=native.shader==='Custom/Unlit/Texture (No Fog)';
 if(![ship,additive,lm,haze,tint,plain].some(Boolean))return null;
 if(additive&&!floor&&!spaceAdditive&&!hasVertexColor)return null; // ship effects require proven source input
 if(lm&&!lightmap)return null;
 const k=native.keywords,f=native.floats,c=native.colors;
 if(ship&&(!k.includes('_HOLOGRAM_OFF')||!k.includes('_STEALTH_OFF')))return null;
 const scalar=(n,v)=>f[n]??v,vector=(n,v)=>new T.Vector4(...(c[n]||v)),tex=async n=>native.textures[n]?texture(glb.textures[native.textures[n].index].extras):null;
 const maps={};for(const name of ['_MainTex','_Mask','_MatCap','_MatCapB'])maps[name]=await tex(name);
 const main=native.textures._MainTex?.scale||[1,1],offset=native.textures._MainTex?.offset||[0,0];const lmTex=lightmap?await texture(glb.textures[lightmap.index].extras):null;
 const material=new T.ShaderMaterial({defines:{SHIP:ship?1:0,DUAL:k.includes('_MATCAPMODE_DUAL')?1:0,GREEN_TINT:k.includes('_GREENCHANNEL_TINT')?1:0,BLUE_TINT:k.includes('_BLUECHANNEL_TINT')?1:0,LIGHTMAP:lm&&lmTex?1:0,EMISSIVE:lm&&native.shader.includes('Emissive')?1:0,HAZE:haze?1:0,ADDITIVE:additive?1:0,TINT:tint?1:0},uniforms:{
  uMain:{value:maps._MainTex},uMask:{value:maps._Mask},uCap:{value:maps._MatCap},uCapB:{value:maps._MatCapB},uLM:{value:lmTex},uHasMain:{value:!!maps._MainTex},uHasMask:{value:!!maps._Mask},uHasCap:{value:!!maps._MatCap},uHasCapB:{value:!!maps._MatCapB},uST:{value:new T.Vector4(...main,...offset)},uTint:{value:vector('_Tint',[.5,.5,.5,1])},uTintB:{value:vector('_TintB',[.5,.5,.5,1])},uColor:{value:vector(tint?'_Color':'_TintColor',[1,1,1,1])},uRim:{value:vector('_RimColor',[.219,.309,.461,1])},uRimPower:{value:scalar('_RimPower',2)},uRimSign:{value:scalar('_RimSign',1)},uBright:{value:scalar('_Brightness',1)},uBrightB:{value:scalar('_BrightnessB',1)},uIllum:{value:scalar('_IllumAmt',0)},uTransparency:{value:scalar('_GlobalTransparency',1)},uAmbient:{value:new T.Vector3(...lighting.ambientLinear)},uKeyColor:{value:new T.Vector3(...lighting.keyColor)},uKeyDir:{value:new T.Vector3(...lighting.keyDirection).normalize()},uHaze1:{value:vector('_HazeColor1',[.6,.6,.6,1])},uHaze2:{value:vector('_HazeColor2',[.6,.6,.6,1])},uHazeOffset:{value:scalar('_HazeOffset',0)},uHazeRange:{value:scalar('_HazeRange',10)},
 },vertexShader:`attribute vec2 uv1;attribute vec4 sourceColor;varying vec4 vColor;varying vec2 vUV,vLM,vCap;varying vec3 vLight;varying float vY;uniform vec4 uST,uRim;uniform vec3 uAmbient,uKeyColor,uKeyDir;uniform float uRimPower,uRimSign;void main(){vColor=sourceColor;vec4 world=modelMatrix*vec4(position,1.);vec4 view=modelViewMatrix*vec4(position,1.);gl_Position=projectionMatrix*view;vUV=uv;
 #if SHIP == 0
 vUV=uv*uST.xy+uST.zw;
 #endif
 vLM=uv1;vY=world.y;vec3 n=normalize(mat3(modelMatrix)*normal);vCap=normalize(normalMatrix*normal).xy*.5+.5;float edge=1.-abs(dot(normalize(cameraPosition-world.xyz),n));vec3 sh=max(1.055*pow(max(uAmbient,vec3(0.)),vec3(.416666667))-.055,vec3(0.));vLight=sh+uKeyColor*max(dot(n,uKeyDir),0.)+2.*uRim.rgb*uRim.a*uRimSign*edge*pow(edge,uRimPower);}`,
 fragmentShader:`uniform sampler2D uMain,uMask,uCap,uCapB,uLM;uniform bool uHasMain,uHasMask,uHasCap,uHasCapB;uniform vec4 uTint,uTintB,uColor,uHaze1,uHaze2;uniform float uBright,uBrightB,uIllum,uTransparency,uHazeOffset,uHazeRange;varying vec4 vColor;varying vec2 vUV,vLM,vCap;varying vec3 vLight;varying float vY;void main(){vec4 base=uHasMain?texture2D(uMain,vUV):vec4(1.);vec4 mask=uHasMask?texture2D(uMask,vUV):vec4(1.);vec4 result=base;
 #if SHIP == 1
 #if GREEN_TINT == 1
 result.rgb*=mix(vec3(1.),2.*uTint.rgb,mask.g);
 #endif
 #if BLUE_TINT == 1
 result.rgb*=mix(vec3(1.),2.*uTintB.rgb,mask.b);
 #endif
 result.rgb*=vLight;vec4 cap=uHasCap?texture2D(uCap,vCap):vec4(0.,0.,0.,1.);result*=mix(vec4(1.),2.*uBright*cap,mask.r);
 #if DUAL == 1
 vec4 capB=uHasCapB?texture2D(uCapB,vCap):vec4(0.,0.,0.,1.);result*=mix(vec4(1.),2.*uBrightB*capB,1.-mask.r);
 #endif
 #if BLUE_TINT == 0
 result.rgb*=1.+mask.b*uIllum;
 #endif
 result.a*=uTransparency;
 #else
 #if LIGHTMAP == 1
 vec4 lm=texture2D(uLM,vLM);result*=2.*uTint;result.rgb*=lm.rgb*(lm.a*5.);
 #if EMISSIVE == 1
 result*=1.+mask.b*uIllum;
 #endif
 #endif
 #if HAZE == 1
 float h=clamp((-vY+uHazeOffset+uHazeRange)/uHazeRange,0.,1.);result=mix(base,mix(uHaze2,uHaze1,h),h);
 #endif
 #if ADDITIVE == 1
 result*=2.*uColor*vColor;
 #endif
 #if TINT == 1
 result*=uColor;
 #endif
 #endif
 #ifdef FLOOR_ALPHA_SAT
 result.a=clamp(result.a,0.,1.);
 #endif
 gl_FragColor=result;}`});
 if(floor)material.defines.FLOOR_ALPHA_SAT=1;
 material.defaultAttributeValues.uv1=[0,0];material.defaultAttributeValues.sourceColor=(floor||spaceAdditive)?[1,1,1,1]:[0,0,0,0];const state=native.state,resolve=v=>v.name&&v.name!=='<noninit>'?(f[v.name]??v.val):v.val;
 material.side=({0:T.DoubleSide,1:T.BackSide,2:T.FrontSide})[resolve(state.culling)];material.depthWrite=!!resolve(state.zWrite);material.depthTest=resolve(state.zTest)!==0;material.depthFunc=T.LessEqualDepth;material.toneMapped=false;material.forceSinglePass=true;
 const factors={0:T.ZeroFactor,1:T.OneFactor,2:T.DstColorFactor,3:T.SrcColorFactor,4:T.OneMinusDstColorFactor,5:T.SrcAlphaFactor,6:T.OneMinusSrcColorFactor,7:T.DstAlphaFactor,8:T.OneMinusDstAlphaFactor,9:T.SrcAlphaSaturateFactor,10:T.OneMinusSrcAlphaFactor},blend=state.rtBlend0;
 if(resolve(blend.srcBlend)!==1||resolve(blend.destBlend)!==0){material.transparent=true;material.blending=T.CustomBlending;material.blendSrc=factors[resolve(blend.srcBlend)];material.blendDst=factors[resolve(blend.destBlend)];material.blendSrcAlpha=factors[resolve(blend.srcBlendAlpha)];material.blendDstAlpha=factors[resolve(blend.destBlendAlpha)];material.blendEquation=material.blendEquationAlpha=T.AddEquation;}
 material.userData={nativeShader:native.shader,shaderSha256:native.shaderSha256,coverage:ship?'source-ship-fragment-and-source-formula-with-APP-display-ambient/key; native point lights zero':'source-static-architecture-equations',lightingOrigin:ship?'APP display SH ambient/key; not captured native globals':'original lightmaps/materials'};return material;
}
