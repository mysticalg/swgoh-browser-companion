import * as THREE from 'three';
import {installNativeHologram} from './cantina-hologram.js';
import {DISPLAY_MODES,displayMode} from './cantina-display.js';
import {enableNativeGammaOutput,installNativeEmissiveMask,applyNativeRoomLightmaps,applyNativePassState} from './native-room-materials.js';

export function nativeMaterialKind(data={}){
 if(data.shader==='Custom/Env/3Tex Masked Mixer')return 'terrain';
 if(data.shader?.includes('/Holo/'))return 'hologram';
 if(data.shader?.includes('/Unlit/')||data.shader?.includes('Lightmap, Emission and Fog'))return 'unlit';
 return 'lit';
}
export function menuInterval(interacting,quality='high'){return 1000/DISPLAY_MODES[displayMode(quality)].fps;}
export function advanceMenuClock(now,previous,interval){
 if(!previous)return now;
 const elapsed=now-previous;
 if(elapsed<interval-.01)return null;
 // Preserve fractional display frames (75/144 Hz, or uneven browser frames)
 // instead of rounding every requested frame up to a whole vsync interval.
 return previous+Math.max(1,Math.floor((elapsed+.01)/interval))*interval;
}

// Values change frequently during jobs; only a model/portrait change needs
// new skeletons, GPU bone textures and stand geometry.
export function cantinaModelKey(accounts,modelForAccount){
 return JSON.stringify(accounts.map(account=>[account.allyCode,modelForAccount(account),account.portraitId,account.fallbackPortrait]));
}

function nativeUv(texture){
 const scale=texture?.scale||[1,1],offset=texture?.offset||[0,0];
 return new THREE.Vector4(scale[0],scale[1],offset[0],1-scale[1]-offset[1]);
}

export async function prepareNativeAvatarRender(gltf){
 const materials=new Set();gltf.scene.traverse(node=>{if(node.isMesh)for(const material of [node.material].flat())materials.add(material);});
 const converted=new Map();
 for(const source of materials){
  const native=source.userData.nativeMaterial;
  if(nativeMaterialKind(native)==='unlit'){
   const color=source.color.clone(),tint=native?.colors?._Tint;
   if(tint)color.multiply(new THREE.Color(...tint.slice(0,3)).multiplyScalar(2));
   const material=new THREE.MeshBasicMaterial({name:source.name,map:source.map,color,side:source.side,transparent:source.transparent,opacity:source.opacity,alphaTest:source.alphaTest,depthWrite:source.depthWrite});
   material.userData=source.userData;material.forceSinglePass=true;
   applyNativePassState(material,native);enableNativeGammaOutput(material);
   converted.set(source,material);continue;
  }
  if(!native?.shader?.includes('/MatCap/')||!native.textures?._MatCap)continue;
  // Dual matcap shaders need both layers; retain the existing material until
  // that variant is reconstructed instead of dropping its second layer.
  if(native.floats?._MatCapMode===1)continue;
  const cap=await gltf.parser.getDependency('texture',native.textures._MatCap.index);cap.colorSpace=THREE.SRGBColorSpace;
  const mask=native.textures._Mask?await gltf.parser.getDependency('texture',native.textures._Mask.index):null;
  const material=new THREE.MeshMatcapMaterial({name:source.name,map:source.map,matcap:cap,color:source.color,side:source.side,transparent:source.transparent,opacity:source.opacity,alphaTest:source.alphaTest,depthWrite:source.depthWrite});
  material.forceSinglePass=true;material.userData=source.userData;
  material.onBeforeCompile=shader=>{
   shader.uniforms.nativeCapBrightness={value:native.floats?._Brightness??1};
   shader.fragmentShader='uniform float nativeCapBrightness;\n'+shader.fragmentShader;
   if(mask&&source.map){
    shader.uniforms.nativeCapMask={value:mask};shader.uniforms.nativeCapTint={value:new THREE.Color(...(native.colors?._Tint||[.5,.5,.5]).slice(0,3)).multiplyScalar(2)};
    shader.uniforms.nativeCapEmission={value:native.floats?._IllumAmt??0};
    shader.uniforms.nativeCapGreenTint={value:native.floats?._GreenChannel===1?1:0};
    shader.uniforms.nativeCapBlueTint={value:native.floats?._BlueChannel===1?1:0};
    shader.uniforms.nativeCapTintB={value:new THREE.Color(...(native.colors?._TintB||[.5,.5,.5]).slice(0,3)).multiplyScalar(2)};
    shader.fragmentShader='uniform sampler2D nativeCapMask;uniform vec3 nativeCapTint;uniform vec3 nativeCapTintB;uniform float nativeCapEmission;uniform float nativeCapGreenTint;uniform float nativeCapBlueTint;\n'+shader.fragmentShader;
    shader.fragmentShader=shader.fragmentShader.replace('vec3 outgoingLight = diffuseColor.rgb * matcapColor.rgb;',`vec3 channels=texture2D(nativeCapMask,vMapUv).rgb;
vec3 capLight=mix(vec3(1.0),matcapColor.rgb*nativeCapBrightness,channels.r);
vec3 tint=mix(vec3(1.0),nativeCapTint,channels.g*nativeCapGreenTint)*mix(vec3(1.0),nativeCapTintB,channels.b*nativeCapBlueTint);
vec3 outgoingLight=diffuseColor.rgb*tint*(capLight+channels.b*nativeCapEmission*(1.0-nativeCapBlueTint));`);
   }else shader.fragmentShader=shader.fragmentShader.replace('vec3 outgoingLight = diffuseColor.rgb * matcapColor.rgb;','vec3 outgoingLight = diffuseColor.rgb * matcapColor.rgb * nativeCapBrightness;');
  };
  material.customProgramCacheKey=()=>`native-avatar-cap-${Boolean(mask)}`;
  converted.set(source,material);
 }
 gltf.scene.traverse(node=>{if(node.isMesh)node.material=Array.isArray(node.material)?node.material.map(material=>converted.get(material)||material):converted.get(node.material)||node.material;});
 gltf.scene.userData.nativeLightmappedMeshes=await applyNativeRoomLightmaps(gltf);
 return converted.size;
}

export async function prepareCantinaRender(gltf,scene){
 const converted=new Map(),uniforms=[],originals=[];
 gltf.scene.traverse(node=>{if(node.isMesh&&!node.isSkinnedMesh)originals.push(node);});
 for(const mesh of originals){
  const source=mesh.material;if(Array.isArray(source)||converted.has(source))continue;
  const native=source.userData.nativeMaterial,kind=nativeMaterialKind(native);if(!native||kind==='lit'){converted.set(source,source);continue;}
  const colors=native.colors||{},values=native.floats||{},tint=colors._Tint||[.5,.5,.5,1],base=source.color.clone();
  if(kind==='unlit'||kind==='hologram')base.multiply(new THREE.Color(tint[0]*2,tint[1]*2,tint[2]*2));
  const material=new THREE.MeshBasicMaterial({name:source.name,map:source.map,color:base,side:source.side,transparent:kind==='hologram'||source.transparent,opacity:kind==='hologram' ? THREE.MathUtils.clamp(values._TransparencyAmt??source.opacity,0,1) : source.opacity,alphaTest:source.alphaTest,depthWrite:kind==='hologram'?false:source.depthWrite,fog:true});
  // Native holograms use one material pass; Three otherwise draws both
  // back and front faces separately for transparent double-sided meshes.
  material.forceSinglePass=true;
  material.userData=source.userData;
  if(kind==='terrain')material.color.setRGB(1,1,1);
  if(['Custom/Unlit/Texture (Lightmap)','Custom/Unlit/Texture (Lightmap, Tile, Tint, Emissive)'].includes(native.shader))material.color.setRGB(tint[0]*2,tint[1]*2,tint[2]*2);
  if(native.shader==='Custom/Holo/Holo Unlit(No Lightmap)'){
   const entry=native.textures?._ScanTex,scan=entry?await gltf.parser.getDependency('texture',entry.index):null,time={value:0};uniforms.push(time);
   installNativeHologram(material,native,scan,time);converted.set(source,material);continue;
  }
  // ShaderLab's recovered property labels explicitly identify R as layer 2
  // and G as layer 3. Keep all four native UV transforms independent.
  if(kind==='terrain'&&native.textures?._MaskTex&&native.textures?._Layer2Tex&&native.textures?._Layer3Tex){
   const inputs=await Promise.all(['_MaskTex','_Layer2Tex','_Layer3Tex'].map(name=>gltf.parser.getDependency('texture',native.textures[name].index)));
   inputs[1].colorSpace=THREE.NoColorSpace;inputs[2].colorSpace=THREE.NoColorSpace;
   material.onBeforeCompile=shader=>{
    shader.vertexShader='varying vec2 cantinaTerrainUv;\n'+shader.vertexShader;
    shader.vertexShader=shader.vertexShader.replace('#include <uv_vertex>','#include <uv_vertex>\ncantinaTerrainUv=uv;');
    let declarations='varying vec2 cantinaTerrainUv;';
    ['MaskTex','Layer2Tex','Layer3Tex'].forEach((name,i)=>{
     shader.uniforms['cantina'+name]={value:inputs[i]};shader.uniforms['cantina'+name+'ST']={value:nativeUv(native.textures['_'+name])};
     declarations+=`uniform sampler2D cantina${name};uniform vec4 cantina${name}ST;`;
    });
    for(let i=1;i<=3;i++){shader.uniforms['cantinaLayer'+i+'Tint']={value:new THREE.Color(...(colors['_Layer'+i+'Tint']||[.5,.5,.5]).slice(0,3)).multiplyScalar(2)};declarations+=`uniform vec3 cantinaLayer${i}Tint;`;}
    shader.fragmentShader=declarations+'\n'+shader.fragmentShader;
    shader.fragmentShader=shader.fragmentShader.replace('#include <map_fragment>',`#include <map_fragment>
vec2 layerMask=texture2D(cantinaMaskTex,cantinaTerrainUv*cantinaMaskTexST.xy+cantinaMaskTexST.zw).rg;
vec3 layer2=texture2D(cantinaLayer2Tex,cantinaTerrainUv*cantinaLayer2TexST.xy+cantinaLayer2TexST.zw).rgb;
vec3 layer3=texture2D(cantinaLayer3Tex,cantinaTerrainUv*cantinaLayer3TexST.xy+cantinaLayer3TexST.zw).rgb;
diffuseColor.rgb=mix(diffuseColor.rgb*cantinaLayer1Tint,layer2*cantinaLayer2Tint,layerMask.r);
diffuseColor.rgb=mix(diffuseColor.rgb,layer3*cantinaLayer3Tint,layerMask.g);`);
   };
   material.customProgramCacheKey=()=> 'cantina-native-terrain-rg-v1';
  }
  const mask=native.textures?._Mask,scan=native.textures?._ScanTex;
  const maskTexture=mask?await gltf.parser.getDependency('texture',mask.index):null,scanTexture=scan?await gltf.parser.getDependency('texture',scan.index):null;
  const emission=colors._EmissionColor||[0,0,0],holo=colors._HoloColor||[.25,.65,1],rim=colors._RimColor||holo;
  const time={value:0};if(kind==='hologram')uniforms.push(time);
  const hasMask=Boolean(maskTexture&&emission.slice(0,3).some(value=>value>0)),hasScan=Boolean(scanTexture&&kind==='hologram');
  if(hasMask||kind==='hologram'){
   material.onBeforeCompile=shader=>{
    Object.assign(shader.uniforms,{cantinaTime:time,cantinaHolo:{value:new THREE.Color(...holo.slice(0,3))},cantinaRim:{value:new THREE.Color(...rim.slice(0,3))},cantinaEmission:{value:new THREE.Color(...emission.slice(0,3))},cantinaBlend:{value:values._EffectBlend??.5},cantinaSpeed:{value:values._SineSpeed??3},cantinaRimPower:{value:values._RimPower??1.5},cantinaRimAmount:{value:values._Rim??1},cantinaMaskST:{value:nativeUv(mask)},cantinaScanST:{value:nativeUv(scan)}});
    if(maskTexture)shader.uniforms.cantinaMask={value:maskTexture};if(scanTexture)shader.uniforms.cantinaScan={value:scanTexture};
    shader.vertexShader='varying vec3 cantinaNormal; varying vec3 cantinaView;varying vec2 cantinaFxUv;\n'+shader.vertexShader;
    shader.vertexShader=shader.vertexShader.replace('#include <uv_vertex>','#include <uv_vertex>\ncantinaFxUv=uv;');
    shader.vertexShader=shader.vertexShader.replace('#include <project_vertex>','#include <project_vertex>\ncantinaNormal=normalize(normalMatrix*normal);cantinaView=normalize(-mvPosition.xyz);');
    shader.fragmentShader=`varying vec3 cantinaNormal; varying vec3 cantinaView;varying vec2 cantinaFxUv;uniform vec4 cantinaMaskST;uniform vec4 cantinaScanST;uniform float cantinaTime;uniform float cantinaBlend;uniform float cantinaSpeed;uniform float cantinaRimPower;uniform float cantinaRimAmount;uniform vec3 cantinaHolo;uniform vec3 cantinaRim;uniform vec3 cantinaEmission;${hasMask?'uniform sampler2D cantinaMask;':''}${hasScan?'uniform sampler2D cantinaScan;':''}\n`+shader.fragmentShader;
    let effect='';
    if(hasMask&&material.map)effect+='diffuseColor.rgb+=diffuseColor.rgb*texture2D(cantinaMask,cantinaFxUv*cantinaMaskST.xy+cantinaMaskST.zw).rgb*cantinaEmission;';
    if(kind==='hologram'){
     effect+='float rim=pow(max(0.0,1.0-abs(dot(normalize(cantinaNormal),normalize(cantinaView)))),cantinaRimPower);diffuseColor.rgb=mix(diffuseColor.rgb,diffuseColor.rgb*cantinaHolo*1.5,cantinaBlend)+cantinaRim*rim*.55*cantinaRimAmount;';
     if(hasScan&&material.map)effect+='vec2 scanUv=cantinaFxUv*cantinaScanST.xy+cantinaScanST.zw;float scan=texture2D(cantinaScan,vec2(scanUv.x,fract(scanUv.y+cantinaTime*cantinaSpeed*.03))).g;diffuseColor.rgb*=.75+.4*scan;diffuseColor.a*=.72+.28*scan;';
    }
    shader.fragmentShader=shader.fragmentShader.replace('#include <color_fragment>','#include <color_fragment>\n'+effect);
   };
   material.customProgramCacheKey=()=>`cantina-native-${kind}-${hasMask}-${hasScan}`;
  }
  if(native.shader==='Custom/Unlit/Texture (Lightmap, Tile, Tint, Emissive)')installNativeEmissiveMask(material,maskTexture,values._IllumAmt??0);
  converted.set(source,material);
 }
 for(const material of new Set(converted.values()))if(nativeMaterialKind(material.userData.nativeMaterial)!=='lit'){enableNativeGammaOutput(material);applyNativePassState(material,material.userData.nativeMaterial);}
 for(const mesh of originals)if(converted.has(mesh.material))mesh.material=converted.get(mesh.material);
 const lightmappedMeshes=await applyNativeRoomLightmaps(gltf);
 // Keep native mesh boundaries: room-wide merges defeat frustum culling and
 // increased visible triangle work in both measured batching candidates.
 gltf.scene.traverse(node=>{node.updateMatrix();node.matrixAutoUpdate=false;});
 // This room contains no animated transforms. Stop the otherwise recursive
 // world-matrix walk too; avatars live in a separate, animated root.
 gltf.scene.updateMatrixWorld(true);gltf.scene.matrixWorldAutoUpdate=false;
 return {sample(seconds){for(const time of uniforms)time.value=seconds;},batches:0,lightmappedMeshes,nativeLights:gltf.asset?.extras?.nativeLights||[]};
}

// Bound fragment work independently of the window's CSS size. The HTML UI
// remains at native resolution; only the 3D drawing buffer is scaled.
export function menuPixelRatio(width,height,deviceRatio=1,quality='high'){
 const pixels=Math.max(1,width)*Math.max(1,height);
 const mode=DISPLAY_MODES[displayMode(quality)];return Math.min(Math.max(.1,deviceRatio||1),mode.ratio,Math.sqrt(mode.pixels/pixels));
}

export function nextPixelRatio(current,maximum,frameMean,target,quality='balanced'){
 if(!Number.isFinite(frameMean)||frameMean<=0)return current;
 if(quality==='high')return maximum;
 if(frameMean>target*1.2)return Math.min(maximum,Math.max(Math.min(.5,maximum),Math.round((current-.1)*100)/100));
 if(frameMean<target*1.04)return Math.min(maximum,Math.round((current+.05)*100)/100);
 return current;
}

export function applyCantinaTextureFiltering(root,renderer,quality='high'){
 const amount=Math.min(renderer.capabilities.getMaxAnisotropy(),DISPLAY_MODES[displayMode(quality)].anisotropy),seen=new Set();
 root?.traverse(node=>{if(!node.isMesh)return;for(const material of [node.material].flat())for(const value of [...Object.values(material),...Object.values(material.uniforms||{}).map(u=>u.value)])if(value?.isTexture&&!seen.has(value)){
  seen.add(value);let changed=false;if(value.anisotropy!==amount){value.anisotropy=amount;changed=true;}
  // The recovered Modern images contain only a base level. Generate display
  // mipmaps for linear image textures; preserve point samplers and data buffers.
  if(!value.isDataTexture&&!value.isRenderTargetTexture&&value.image?.width>=128&&value.image?.height>=128&&value.minFilter===THREE.LinearFilter){value.generateMipmaps=true;value.minFilter=THREE.LinearMipmapLinearFilter;changed=true;}
  if(changed)value.needsUpdate=true;
 }});return seen.size;
}
