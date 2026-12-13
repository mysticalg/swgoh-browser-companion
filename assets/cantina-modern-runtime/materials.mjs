// Main equations are translated from recorded 796/808 D3D vertex/pixel programs.
// Engine-populated globals and nontranslated shader paths remain diagnostics.
export function createRoomMaterial({THREE,native,shader,renderer,texture,lightmap,nativeGlobals,fog,diagnostics}){
 const T=THREE,params=native?.native.m_SavedProperties;
 const floats=Object.fromEntries(params?.m_Floats||[]),colors=Object.fromEntries(params?.m_Colors||[]);
 const defaults=new Map((shader?.parsedForm.m_PropInfo.m_Props||[]).map(p=>[p.m_Name,p]));
 const defaultVector=name=>{const p=defaults.get(name);return p?Array.from({length:4},(_,i)=>p[`m_DefValue[${i}]`]):undefined;};
 const scalar=(name,fallback)=>floats[name]??defaults.get(name)?.['m_DefValue[0]']??fallback;
 const defaultTexture=name=>({white:[1,1,1,1],black:[0,0,0,1],gray:[.5,.5,.5,1],grey:[.5,.5,.5,1]})[defaults.get(name)?.m_DefTexture.m_DefaultName]??[1,1,1,1];
 const vector=(c,fallback=[1,1,1,1])=>new T.Vector4(...(c?[c.r,c.g,c.b,c.a]:fallback));
 const slot=name=>native?.textures.find(t=>t.property===name);
 const map=name=>{const s=slot(name);return s?.texture?texture(s.texture):null;};
 const st=slot('_MainTex')?.native;
 const mainST=new T.Vector4(st?.m_Scale.x??1,st?.m_Scale.y??1,st?.m_Offset.x??0,st?.m_Offset.y??0);
 const state=shader?.parsedForm.m_SubShaders[0]?.m_Passes[0]?.m_State;
 const val=(field,fallback)=>{const p=state?.[field];return p?.name&&p.name!=='<noninit>'?(floats[p.name]??fallback):(p?.val??fallback);};
 const nativeMain=['resources.assets:796','resources.assets:808'].includes(shader?.id);
 let material;
 if(nativeMain){
  const withMatcap=shader.id==='resources.assets:796';
  const hasLightmap=renderer.native.m_LightmapIndex!==65535&&lightmap;
  const lmST=renderer.native.m_LightmapTilingOffset;
  material=new T.ShaderMaterial({
   defines:{ROOM_MATCAP:withMatcap?1:0,ROOM_LIGHTMAP:hasLightmap?1:0},
   uniforms:{uMain:{value:map('_MainTex')},uMask:{value:map('_MaskTex')},uMatcap:{value:map('_MatCap')},uLightmap:{value:lightmap},
    uHasMain:{value:!!map('_MainTex')},uHasMask:{value:!!map('_MaskTex')},uHasMatcap:{value:!!map('_MatCap')},
    uMainDefault:{value:new T.Vector4(...defaultTexture('_MainTex'))},uMaskDefault:{value:new T.Vector4(...defaultTexture('_MaskTex'))},uMatcapDefault:{value:new T.Vector4(...defaultTexture('_MatCap'))},
    uMainST:{value:mainST},uLMST:{value:new T.Vector4(lmST.x,lmST.y,lmST.z,lmST.w)},
    uTint:{value:vector(colors._Tint,defaultVector('_Tint'))},uEmission:{value:vector(colors._EmisTint,defaultVector('_EmisTint'))},
    uBrightness:{value:scalar('_Brightness',1)},uMaskGreen:{value:scalar('_MaskAmountGreen',1)},
    uLMDecode:{value:nativeGlobals.lightmapDecodeMultiplier??1},
    uNearFar:{value:new T.Vector2(.1,5000)},
    uFogMode:{value:fog?.enabled?fog.mode:0},uFogStart:{value:fog?.start??0},uFogEnd:{value:fog?.end??1},uFogDensity:{value:fog?.density??0},
    uFogColor:{value:new T.Vector3(...(fog?.color??[0,0,0]))}},
   vertexShader:`
    attribute vec2 uv1;
    uniform vec4 uMainST,uLMST;
    uniform float uFogMode,uFogStart,uFogEnd,uFogDensity;
    uniform vec2 uNearFar;
    varying vec2 vMainUV,vLMUV,vMatcapUV;
    varying float vFog;
    #include <common>
    #include <skinning_pars_vertex>
    void main(){
     #include <skinbase_vertex>
     #include <beginnormal_vertex>
     #include <skinnormal_vertex>
     #include <begin_vertex>
     #include <skinning_vertex>
     vec4 viewPosition=modelViewMatrix*vec4(transformed,1.);
     gl_Position=projectionMatrix*viewPosition;
     vMainUV=uv*uMainST.xy+uMainST.zw;
     vLMUV=uv1*uLMST.xy+uLMST.zw;
     vMatcapUV=normalize(normalMatrix*objectNormal).xy*.5+.5;
     // VS 5/9: max((1-reversedD3DClipZ/near)*far,0). This equivalent
     // perspective form avoids subtracting nearly equal OpenGL clip values.
     float d=max((-viewPosition.z-uNearFar.x)*uNearFar.y/(uNearFar.y-uNearFar.x),0.);
     vFog=1.;
     if(uFogMode==1.)vFog=(uFogEnd-d)/(uFogEnd-uFogStart);
     if(uFogMode==2.)vFog=exp2(-1.44269504089*uFogDensity*d);
     if(uFogMode==3.)vFog=exp2(-1.44269504089*uFogDensity*uFogDensity*d*d);
    }`,
   fragmentShader:`
    uniform sampler2D uMain,uMask,uMatcap,uLightmap;
    uniform bool uHasMain,uHasMask,uHasMatcap;
    uniform vec4 uTint,uEmission,uMainDefault,uMaskDefault,uMatcapDefault;
    uniform vec3 uFogColor;
    uniform float uBrightness,uMaskGreen,uLMDecode;
    varying vec2 vMainUV,vLMUV,vMatcapUV;
    varying float vFog;
    void main(){
     vec4 base=uHasMain?texture2D(uMain,vMainUV):uMainDefault;
     vec4 mask=uHasMask?texture2D(uMask,vMainUV):uMaskDefault;
     vec4 color=base*(1.+mask.r*(uTint-1.));
     #if ROOM_MATCAP == 1
      vec4 cap=uHasMatcap?texture2D(uMatcap,vMatcapUV):uMatcapDefault;
      color*=mix(vec4(1.),2.*uBrightness*cap,mask.g*uMaskGreen);
     #endif
     #if ROOM_LIGHTMAP == 1
      vec4 lm=texture2D(uLightmap,vLMUV);
      color.rgb*=lm.rgb*(lm.a*uLMDecode);
     #endif
     color+=mask.b*uEmission;
     color.rgb=mix(uFogColor,color.rgb,clamp(vFog,0.,1.));
     gl_FragColor=color;
     #include <colorspace_fragment>
    }`});
  material.defaultAttributeValues.uv1=[0,0];
  material.userData.coverage='native-equations-engine-globals-unverified';
 }else{
  const name=shader?.name||'null';
  diagnostics.fallbackShaders.set(name,(diagnostics.fallbackShaders.get(name)||0)+1);
  const holo=/Holo|Additive|Particle|VFX/.test(name),tint=holo?(colors._TintColor||colors._Color):colors._Color;
  material=new T.MeshBasicMaterial({map:map('_MainTex'),alphaMap:map('_AlphaTex'),
   color:tint?new T.Color(tint.r,tint.g,tint.b):0xffffff,opacity:native?(tint?.a??1):0,
   transparent:holo||!native,depthWrite:!holo&&!!native,
   blending:/Additive|Holo/.test(name)?T.AdditiveBlending:T.NormalBlending});
  // Sampler ST is material-local; shared Texture objects are never mutated.
  const alpha=slot('_AlphaTex')?.native;
  const alphaST=new T.Vector4(alpha?.m_Scale.x??1,alpha?.m_Scale.y??1,alpha?.m_Offset.x??0,alpha?.m_Offset.y??0);
  material.onBeforeCompile=program=>{
   program.uniforms.roomFallbackST={value:mainST};
   program.uniforms.roomAlphaST={value:alphaST};
   program.vertexShader='uniform vec4 roomFallbackST,roomAlphaST;\n'+program.vertexShader.replace('#include <uv_vertex>',
    '#include <uv_vertex>\n#ifdef USE_MAP\nvMapUv=uv*roomFallbackST.xy+roomFallbackST.zw;\n#endif\n#ifdef USE_ALPHAMAP\nvAlphaMapUv=uv*roomAlphaST.xy+roomAlphaST.zw;\n#endif');
  };
  material.customProgramCacheKey=()=> 'modern-source-fallback-v1';
  material.userData.coverage='source-texture-fallback-not-native-program';
 }
 if(state){
  material.side=({0:T.DoubleSide,1:T.BackSide,2:T.FrontSide})[val('culling',2)]??T.FrontSide;
  material.depthWrite=!!val('zWrite',1);material.depthTest=val('zTest',4)!==0;
  material.depthFunc=({1:T.NeverDepth,2:T.LessDepth,3:T.EqualDepth,4:T.LessEqualDepth,5:T.GreaterDepth,6:T.NotEqualDepth,7:T.GreaterEqualDepth,8:T.AlwaysDepth})[val('zTest',4)]??T.LessEqualDepth;
  const blend=state.rtBlend0,read=p=>p?.name&&p.name!=='<noninit>'?(floats[p.name]??p.val):p?.val;
  const factors={0:T.ZeroFactor,1:T.OneFactor,2:T.DstColorFactor,3:T.SrcColorFactor,4:T.OneMinusDstColorFactor,5:T.SrcAlphaFactor,6:T.OneMinusSrcColorFactor,7:T.DstAlphaFactor,8:T.OneMinusDstAlphaFactor,9:T.SrcAlphaSaturateFactor,10:T.OneMinusSrcAlphaFactor};
  const src=read(blend.srcBlend),dst=read(blend.destBlend);
  if(src!==1||dst!==0){
   material.transparent=true;material.blending=T.CustomBlending;material.blendSrc=factors[src];material.blendDst=factors[dst];
   material.blendSrcAlpha=factors[read(blend.srcBlendAlpha)];material.blendDstAlpha=factors[read(blend.destBlendAlpha)];
   material.blendEquation=({0:T.AddEquation,1:T.SubtractEquation,2:T.ReverseSubtractEquation,3:T.MinEquation,4:T.MaxEquation})[read(blend.blendOp)];
  }
 }
 material.toneMapped=false;
 material.userData.nativeMaterialId=native?.id??null;material.userData.nativeShader=shader?.name??null;
 return material;
}
