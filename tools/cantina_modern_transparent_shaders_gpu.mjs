import * as T from 'three';
import {vertexShader,fragmentShader,beginNativeRGBWrite} from '../assets/cantina-modern-transparent-shaders/factory.mjs';
import {execute} from './cantina_modern_transparent_shaders_reference.mjs';

// Explicit synthetic input vectors test PROGRAM arithmetic, not missing native
// mesh-channel defaults or a reference screenshot/exposure fit.
export async function verifyTransparentGPU(renderer){
 const size=64,mainBytes=new Uint8Array([31,70,170,90,180,50,90,160,70,190,80,100,160,70,150,180]),alphaBytes=new Uint8Array([20,240,0,255,170,30,0,255,100,180,0,255,220,70,0,255]);
 const make=b=>{const t=new T.DataTexture(b,2,2);t.colorSpace=T.NoColorSpace;t.flipY=false;t.minFilter=t.magFilter=T.NearestFilter;t.wrapS=t.wrapT=T.RepeatWrapping;t.generateMipmaps=false;t.needsUpdate=true;return t;};
 const main=make(mainBytes),alpha=make(alphaBytes),sample=(id,u,v)=>{const b=id===0?mainBytes:alphaBytes,x=((Math.floor(u*2)%2)+2)%2,y=((Math.floor(v*2)%2)+2)%2;return Array.from(b.slice((y*2+x)*4,(y*2+x)*4+4),x=>x/255);},identity=new T.Matrix4(),tint=[.2,.3,.5,.35],color=[.4,.7,.3,.6],mainST=[.8,1.2,.1,-.2],alphaST=[.6,1.4,.13,-.17],cases=[],scene=new T.Scene(),camera=new T.Camera(),geometry=new T.PlaneGeometry(2,2);
 for(const pid of ['757','777'])for(const uv1 of [[0,0],[.23,.71]]){
  const assembly=await(await fetch(`/assets/cantina-modern-transparent-shaders/source/${pid}-4-0-4.asm`)).text(),uniforms={uMain:{value:main},uAlpha:{value:alpha},uMainST:{value:new T.Vector4(...mainST)},uAlphaST:{value:new T.Vector4(...alphaST)},uNativeUV1:{value:new T.Vector2(...uv1)},uNativeColor:{value:new T.Vector4(...color)},uTint:{value:new T.Vector4(...tint)},uObject:{value:identity},uView:{value:identity},uRasterProjection:{value:identity}},material=new T.ShaderMaterial({vertexShader,fragmentShader,defines:{NATIVE_ADDITIVE:pid==='757'?1:0},uniforms,depthTest:false,depthWrite:false,toneMapped:false,blending:T.NoBlending}),mesh=new T.Mesh(geometry,material);mesh.frustumCulled=false;scene.add(mesh);
  const target=new T.WebGLRenderTarget(size,size,{type:T.FloatType,format:T.RGBAFormat,depthBuffer:false});renderer.setSize(size,size);renderer.setRenderTarget(target);renderer.setClearColor(0,0);renderer.render(scene,camera);const pixels=new Float32Array(size*size*4);renderer.readRenderTargetPixels(target,0,0,size,size,pixels);const points=[];let maxError=0;
  for(const [x,y]of [[7,5],[17,19],[31,32],[49,53]]){
   const u=(x+.5)/size,v=(y+.5)/size,native=execute(assembly,{inputs:{v1:[u*mainST[0]+mainST[2],v*mainST[1]+mainST[3],uv1[0]*alphaST[0]+alphaST[2],uv1[1]*alphaST[1]+alphaST[3]],v2:color},cb:{'cb0[2]':tint},sample}).o0,actual=Array.from(pixels.slice((y*size+x)*4,(y*size+x)*4+4));for(let c=0;c<4;c++)maxError=Math.max(maxError,Math.abs(native[c]-actual[c]));points.push({x,y,native,actual});
  }
  if(maxError>3e-6)throw Error('Original instruction/GPU mismatch '+JSON.stringify({pid,uv1,maxError,points}));
  const bg=[.07,.09,.13,.77];renderer.autoClear=false;renderer.setClearColor(new T.Color(...bg.slice(0,3)),bg[3]);renderer.clear();const clear=new Float32Array(4);renderer.readRenderTargetPixels(target,0,0,1,1,clear);material.transparent=true;material.blending=T.CustomBlending;material.blendSrc=material.blendSrcAlpha=T.SrcAlphaFactor;material.blendDst=material.blendDstAlpha=pid==='757'?T.OneFactor:T.OneMinusSrcAlphaFactor;material.needsUpdate=true;let restore;
  material.onBeforeRender=()=>{restore=beginNativeRGBWrite(renderer);};mesh.onAfterRender=()=>restore?.();renderer.render(scene,camera);renderer.readRenderTargetPixels(target,0,0,size,size,pixels);let blendError=0;
  for(const p of points){const a=p.native[3],expected=p.native.map((value,c)=>c===3?clear[3]:value*a+clear[c]*(pid==='757'?1:1-a)),actual=Array.from(pixels.slice((p.y*size+p.x)*4,(p.y*size+p.x)*4+4));p.blended={expected,actual};for(let c=0;c<4;c++)blendError=Math.max(blendError,Math.abs(expected[c]-actual[c]));}
  if(blendError>3e-6)throw Error('Native RGB-mask/blend mismatch '+JSON.stringify({pid,uv1,blendError,points}));
  const mask=Array.from(renderer.getContext().getParameter(renderer.getContext().COLOR_WRITEMASK));if(!mask.every(Boolean))throw Error('RGB mask leaked to following draws');renderer.autoClear=true;cases.push({pid,uv1,maxError,blendError,points,maskRestored:mask});scene.remove(mesh);material.dispose();target.dispose();
 }
 renderer.setRenderTarget(null);main.dispose();alpha.dispose();geometry.dispose();return {syntheticInputsOnly:true,nativeDefaultStreamProof:false,cases};
}
