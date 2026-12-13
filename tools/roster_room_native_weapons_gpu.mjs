import * as T from 'three';import {vertexShader,fragmentShader} from '../assets/roster-room-native-weapons/library.mjs';
const f=Math.fround;
// Executes the ORIGINAL non-soft/no-fog pixel instruction text, not the GLSL translation.
export function executeOriginalParticlePixel(assembly,input,tint,sample){
 const r={},reg=name=>name==='v1'?input:name==='cb0[2]'?tint:r[name],read=t=>{const m=t.trim().match(/^([a-z0-9]+(?:\[\d+\])?)(?:\.([xyzw]+))?$/);if(!m)throw Error('Unproved particle operand '+t);const a=reg(m[1]);return Array.from({length:4},(_,i)=>a['xyzw'.indexOf((m[2]||'xyzw')[i%(m[2]||'xyzw').length])]);};
 let out;
 for(const text of assembly.split(/\r?\n/).map(s=>s.trim())){
  if(!/^(add|mul|sample|mov_sat|mov) /.test(text))continue;
  const[op,...rest]=text.split(' '),args=rest.join(' ').split(',').map(s=>s.trim()),dest=args[0],m=dest.match(/^(\w+)\.([xyzw]+)$/);let value;
  if(op==='sample')value=sample;else if(op==='add'||op==='mul'){const a=read(args[1]),b=read(args[2]);value=a.map((v,i)=>f(op==='add'?f(v)+f(b[i]):f(v)*f(b[i])));}else {value=read(args[1]);if(op==='mov_sat')value=value.map(v=>Math.min(1,Math.max(0,v)));}
  const a=r[m[1]]||[0,0,0,0];for(let i=0;i<m[2].length;i++)a['xyzw'.indexOf(m[2][i])]=value[i];r[m[1]]=a;if(m[1]==='o0')out=a;
 }
 if(!out)throw Error('No original shader output');return out;
}
export async function verifyWeaponGPU(renderer){
 const assembly=await(await fetch('/source/assets/roster-room-native-weapons/shaders/ee9f1bfc630fdca5-8.asm')).text(),texels=new Uint8Array([30,55,99,20,200,140,50,180,20,190,90,255,90,44,240,250]),texture=new T.DataTexture(texels,2,2);texture.colorSpace=T.NoColorSpace;texture.flipY=false;texture.magFilter=texture.minFilter=T.NearestFilter;texture.generateMipmaps=false;texture.needsUpdate=true;
 const scene=new T.Scene(),camera=new T.Camera(),geometry=new T.PlaneGeometry(2,2),color=[.7,.45,.35,.8],tint=[.5,.5,.5,.5];geometry.setAttribute('color',new T.Float32BufferAttribute(Array(4).fill(color).flat(),4));const material=new T.ShaderMaterial({vertexShader,fragmentShader,uniforms:{uMain:{value:texture},uTint:{value:new T.Vector4(...tint)},uST:{value:new T.Vector4(1,1,0,0)}},blending:T.NoBlending,depthTest:false,depthWrite:false,toneMapped:false}),mesh=new T.Mesh(geometry,material);scene.add(mesh);const target=new T.WebGLRenderTarget(16,16,{type:T.FloatType,depthBuffer:false});renderer.setSize(16,16);renderer.setRenderTarget(target);renderer.setClearColor(0,0);renderer.render(scene,camera);const pixels=new Float32Array(16*16*4);renderer.readRenderTargetPixels(target,0,0,16,16,pixels);let maxError=0;const samples=[];
 for(const[x,y]of[[3,3],[12,3],[3,12],[12,12]]){const texel=Array.from(texels.slice((Math.floor(y/8)*2+Math.floor(x/8))*4,(Math.floor(y/8)*2+Math.floor(x/8))*4+4),v=>f(v/255)),expected=executeOriginalParticlePixel(assembly,color.map(f),tint.map(f),texel),actual=Array.from(pixels.slice((y*16+x)*4,(y*16+x)*4+4));maxError=Math.max(maxError,...actual.map((v,i)=>Math.abs(v-expected[i])));samples.push({x,y,expected,actual});}
 if(maxError>2e-6)throw Error('Original particle shader/GPU mismatch '+maxError);
 const bg=[.05,.07,.12,.42];renderer.autoClear=false;renderer.setClearColor(new T.Color(...bg.slice(0,3)),bg[3]);renderer.clear();const cleared=new Float32Array(4);renderer.readRenderTargetPixels(target,0,0,1,1,cleared);material.transparent=true;material.blending=T.CustomBlending;material.blendSrc=T.SrcAlphaFactor;material.blendDst=T.OneFactor;material.blendSrcAlpha=T.SrcAlphaFactor;material.blendDstAlpha=T.OneFactor;material.needsUpdate=true;
 mesh.onBeforeRender=r=>{r.state.buffers.color.setLocked(true);r.getContext().colorMask(true,true,true,false);};mesh.onAfterRender=r=>{r.state.buffers.color.setLocked(false);r.state.buffers.color.reset();r.getContext().colorMask(true,true,true,true);};renderer.render(scene,camera);renderer.readRenderTargetPixels(target,0,0,16,16,pixels);let blendError=0;
 for(const s of samples){const a=s.expected[3],expected=s.expected.map((v,i)=>i===3?cleared[3]:v*a+cleared[i]),actual=Array.from(pixels.slice((s.y*16+s.x)*4,(s.y*16+s.x)*4+4));s.blend={expected,actual};blendError=Math.max(blendError,...actual.map((v,i)=>Math.abs(v-expected[i])));}
 if(blendError>2e-6)throw Error('Native additive RGB-only blend mismatch '+JSON.stringify({blendError,samples}));
 renderer.autoClear=true;renderer.setRenderTarget(null);geometry.dispose();material.dispose();texture.dispose();target.dispose();return {scope:'Original shader/states with SYNTHETIC diagnostic vertex/texture inputs; NOT particle stretch/birth/native blade geometry',maxError,blendError,samples};
}
