import * as T from 'three';
import {compilePlanet837BrowserOracle} from '../../tools/planet837-dxbc-oracle.mjs';
import {planet837VertexShader,planet837FragmentShader,packPlanet837Uniforms} from '../../modern-cantina-planet-shaders.js';
import {planet837MaterialValues,PLANET837_SCENE_SHA256} from '../../modern-cantina-planets.js';

const MESH_SHA='5d82b035606707d3a6a36da5ce68fc8861b2b54990cae3db4813a070528d0f1c';
const ROOT='/assets/cantina-modern/',WIDTH=8,HEIGHT=8;
const textureNames=['pBlend1','pBlend2','pSea','pHeight','pAtmo','pIllum','pScan'];
const varyings=[['gl_Position',4],['pUV01',4],['pUV23',4],['pUV4Rim',3],['pLight',3],['pScreen',4]];
const stride=varyings.reduce((sum,[,size])=>sum+size,0);
const tolerances=Object.freeze({vertex:{absolute:2e-4,relative:2e-4},fragment:{absolute:2e-5,relative:2e-4}});
const assert=(condition,message)=>{if(!condition)throw Error(message);};
const hash=async bytes=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(v=>v.toString(16).padStart(2,'0')).join('');
const read=async(url,sha)=>{
 const response=await fetch(url,{cache:'no-store',credentials:'omit'});assert(response.ok,'Static fixture GET failed: '+url);
 const bytes=await response.arrayBuffer();if(sha)assert(await hash(bytes)===sha,'Fixture source hash mismatch: '+url);return bytes;
};
const cbRows=packed=>Object.fromEntries(Object.entries(packed).flatMap(([bank,data])=>Array.from({length:data.length/4},(_,i)=>[`${bank}[${i}]`,Array.from(data.subarray(4*i,4*i+4))])));
const errorSummary=()=>({compared:0,maxAbsolute:0,maxRelative:0,failures:[],nonfinite:0});
function compare(summary,actual,expected,label,tolerance){
 assert(actual.length===expected.length,'Oracle output arity differs');
 for(let i=0;i<expected.length;i++){
  summary.compared++;const a=actual[i],e=expected[i];
  if(!Number.isFinite(a)||!Number.isFinite(e)){
   summary.nonfinite++;if(summary.failures.length<12)summary.failures.push({label,lane:i,actual:String(a),expected:String(e),reason:'nonfinite'});continue;
  }
  const absolute=Math.abs(a-e),relative=absolute/Math.max(Math.abs(e),1e-30);
  summary.maxAbsolute=Math.max(summary.maxAbsolute,absolute);summary.maxRelative=Math.max(summary.maxRelative,relative);
  if(absolute>tolerance.absolute+tolerance.relative*Math.abs(e)&&summary.failures.length<12)summary.failures.push({label,lane:i,actual:a,expected:e,absolute});
 }
}
function frame(index){
 const near=.2,far=80,eye=new T.Vector3(3.17+index*.2,2.43,-5.61),target=new T.Vector3(.13,-.2,.07);
 const cameraWorld=new T.Matrix4().lookAt(eye,target,new T.Vector3(0,1,0)).setPosition(eye),view=cameraWorld.clone().invert();
 const projection=new T.Matrix4().makePerspective(-.21,.27,.23,-.19,near,far);
 // Explicit D3D native clip01: z'=(GL z+w)/2. This is fixture math, not live Home.
 for(let column=0;column<4;column++){const at=column*4;projection.elements[at+2]=(projection.elements[at+2]+projection.elements[at+3])*.5;}
 const object=new T.Matrix4().compose(new T.Vector3(.23,-.37,.41),new T.Quaternion().setFromEuler(new T.Euler(.23+index*.1,-.31,.17)),new T.Vector3(index===2?-1.31:1.31,.73,1.77));
 const time=[0,37.25,2034.625][index];
 return {policy:'APP-explicit-review',provenance:'isolated GPU oracle fixture; no native Home lighting observation',coordinates:'Unity-local-LH/column-major/D3D-clip01',named:{
  unity_ObjectToWorld:object.toArray(),unity_MatrixVP:projection.multiply(view).toArray(),_WorldSpaceCameraPos:[eye.x,eye.y,eye.z,0],
  _Time:[time/20,time,time*2,time*3],_ProjectionParams:[index===1?-1:1,near,far,1/far],_ScreenParams:[WIDTH,HEIGHT,1+1/WIDTH,1+1/HEIGHT],
  _LightColor0:[.37,.61,.83,1],glstate_lightmodel_ambient:[.013,.023,.033,0],_WorldSpaceLightPos0:[.23,.37,.71,0],
  unity_SHAr:[.03,-.02,.01,index===1?1e-8:.19],unity_SHAg:[-.01,.02,.03,index===1?1e-7:.17],unity_SHAb:[.02,.01,-.02,index===1?1e-6:.23],
  unity_SHBr:[.011,.007,-.013,.017],unity_SHBg:[-.007,.013,.017,.011],unity_SHBb:[.017,-.011,.007,.013],unity_SHC:[.013,-.007,.011,0]
 }};
}

function compile(gl,type,text){
 const shader=gl.createShader(type);assert(shader,'Cannot allocate fixture shader');
 gl.shaderSource(shader,text);gl.compileShader(shader);
 if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS)){const log=gl.getShaderInfoLog(shader);gl.deleteShader(shader);throw Error('Fixture shader compile: '+log);}
 return shader;
}
function vertexReplay(gl,attributes,packed){
 const shaders=[],buffers=[];let program,vao,feedback,feedbackActive=false;
 try{
  shaders.push(compile(gl,gl.VERTEX_SHADER,'#version 300 es\nprecision highp float;precision highp int;\nin vec3 position;in vec3 normal;in vec2 uv;\n'+planet837VertexShader.replace(/\bvarying\b/g,'out')));
  shaders.push(compile(gl,gl.FRAGMENT_SHADER,'#version 300 es\nprecision highp float;out vec4 pixel;void main(){pixel=vec4(0.);}'));
  program=gl.createProgram();assert(program,'Cannot allocate transform feedback program');for(const shader of shaders)gl.attachShader(program,shader);
  gl.transformFeedbackVaryings(program,varyings.map(([name])=>name),gl.INTERLEAVED_ATTRIBS);gl.linkProgram(program);
  assert(gl.getProgramParameter(program,gl.LINK_STATUS),'Transform feedback link: '+gl.getProgramInfoLog(program));
  gl.useProgram(program);vao=gl.createVertexArray();assert(vao,'Cannot allocate fixture VAO');gl.bindVertexArray(vao);
  const activeUniforms=new Map(Array.from({length:gl.getProgramParameter(program,gl.ACTIVE_UNIFORMS)},(_,i)=>{const info=gl.getActiveUniform(program,i);return [info.name,info];}));
  for(const [name,{data,size}] of Object.entries(attributes)){
   const location=gl.getAttribLocation(program,name);assert(location>=0,'Missing source attribute '+name);
   const buffer=gl.createBuffer();assert(buffer,'Cannot allocate source attribute buffer');buffers.push(buffer);
   gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);gl.enableVertexAttribArray(location);gl.vertexAttribPointer(location,size,gl.FLOAT,false,0,0);
  }
  for(const [name,data] of Object.entries(packed)){
   const uniformName=name+'[0]',location=gl.getUniformLocation(program,uniformName),info=activeUniforms.get(uniformName);
   assert(location!==null&&info?.type===gl.FLOAT_VEC4&&info.size*4<=data.length,'Missing or incompatible active source buffer '+name);
   gl.uniform4fv(location,data.subarray(0,info.size*4));
  }
  const count=attributes.position.data.length/3,out=new Float32Array(count*stride),buffer=gl.createBuffer();assert(buffer,'Cannot allocate result buffer');buffers.push(buffer);
  feedback=gl.createTransformFeedback();assert(feedback,'Cannot allocate transform feedback');gl.bindTransformFeedback(gl.TRANSFORM_FEEDBACK,feedback);
  gl.bindBuffer(gl.TRANSFORM_FEEDBACK_BUFFER,buffer);gl.bufferData(gl.TRANSFORM_FEEDBACK_BUFFER,out.byteLength,gl.DYNAMIC_READ);gl.bindBufferBase(gl.TRANSFORM_FEEDBACK_BUFFER,0,buffer);
  gl.enable(gl.RASTERIZER_DISCARD);gl.beginTransformFeedback(gl.POINTS);feedbackActive=true;gl.drawArrays(gl.POINTS,0,count);gl.endTransformFeedback();feedbackActive=false;
  gl.getBufferSubData(gl.TRANSFORM_FEEDBACK_BUFFER,0,out);assert(gl.getError()===gl.NO_ERROR,'WebGL error in vertex replay');return out;
 }finally{
  if(feedbackActive)gl.endTransformFeedback();gl.disable(gl.RASTERIZER_DISCARD);gl.bindTransformFeedback(gl.TRANSFORM_FEEDBACK,null);gl.bindBufferBase(gl.TRANSFORM_FEEDBACK_BUFFER,0,null);
  gl.bindBuffer(gl.ARRAY_BUFFER,null);gl.bindBuffer(gl.TRANSFORM_FEEDBACK_BUFFER,null);gl.bindVertexArray(null);gl.useProgram(null);
  if(feedback)gl.deleteTransformFeedback(feedback);if(vao)gl.deleteVertexArray(vao);for(const buffer of buffers)gl.deleteBuffer(buffer);if(program)gl.deleteProgram(program);for(const shader of shaders)gl.deleteShader(shader);
 }
}
const rgba=[[[.125,.25,.75,1]],[[.875,.5,.125,1]],[[.375,.875,.25,1]],[[.625,.25,.75,1]],[[.125,.5,.75,1]],[[.875,.25,.625,1]],[[.25,.75,.5,1]]];
function textureFixture(mode){
 const textures=[],pixels=[];
 for(let t=0;t<7;t++){
  const data=mode==='constant'?new Float32Array(rgba[t][0]):new Float32Array(Array.from({length:16},(_,i)=>i%4===3?1:((t*3+Math.floor(i/4)*5+i%4*2)%15+1)/16));
  const size=mode==='constant'?1:2,texture=new T.DataTexture(data,size,size,T.RGBAFormat,T.FloatType);
  texture.wrapS=texture.wrapT=T.RepeatWrapping;texture.minFilter=texture.magFilter=T.NearestFilter;texture.generateMipmaps=false;texture.flipY=false;texture.colorSpace=T.NoColorSpace;texture.unpackAlignment=1;texture.needsUpdate=true;
  textures.push(texture);pixels.push({data,size});
 }
 return {textures,sample(t,u,v,s){
  assert([0,1,5,4,2,3,6][t]===s,'Unexpected original sampler register');
  const {data,size}=pixels[t],x=Math.floor((u-Math.floor(u))*size),y=Math.floor((v-Math.floor(v))*size),offset=(y*size+x)*4;return Array.from(data.subarray(offset,offset+4));
 },dispose(){for(const texture of textures)texture.dispose();}};
}
const constantVertex=`
uniform vec4 caseUV01,caseUV23,caseScreen;
uniform vec3 caseUV4Rim,caseLight;
varying vec4 pUV01,pUV23,pScreen;
varying vec3 pUV4Rim,pLight;
void main(){gl_Position=vec4(position.xy,0.,1.);pUV01=caseUV01;pUV23=caseUV23;pScreen=caseScreen;pUV4Rim=caseUV4Rim;pLight=caseLight;}`;
const pixelCases=[
 {name:'positive-stripe',uv01:[.125,.375,.625,.875],uv23:[.375,.625,.875,.125],rim:.37,screen:[.375,.375,0,1]},
 {name:'negative-stripe',uv01:[-.125,-.375,-.625,-.875],uv23:[-.375,-.625,-.875,-.125],rim:.71,screen:[-.375,-.375,0,1]},
 {name:'repeat-positive',uv01:[2.125,3.375,4.625,5.875],uv23:[2.375,3.625,4.875,5.125],rim:0,screen:[2.375,2.375,0,1]},
 {name:'repeat-negative',uv01:[-2.125,-3.375,-4.625,-5.875],uv23:[-2.375,-3.625,-4.875,-5.125],rim:1,screen:[-2.375,-2.375,0,1]},
 {name:'stripe-boundary-before',uv01:[.125,.375,.625,.875],uv23:[.375,.625,.875,.125],rim:.11,screen:[.375,.2499,0,1]},
 {name:'stripe-boundary-after',uv01:[.125,.375,.625,.875],uv23:[.375,.625,.875,.125],rim:.93,screen:[.375,.2501,0,1]}
];
function pixelReplay(renderer,oracle,values,frameValue,textureSet){
 let geometry,material,target;
 try{
  const packed=packPlanet837Uniforms(values,frameValue),uniforms=Object.fromEntries(Object.entries(packed).map(([name,value])=>[name,{value}]));
  textureNames.forEach((name,i)=>uniforms[name]={value:textureSet.textures[i]});
  for(const name of ['caseUV01','caseUV23','caseScreen'])uniforms[name]={value:new T.Vector4()};
  for(const name of ['caseUV4Rim','caseLight'])uniforms[name]={value:new T.Vector3()};
  material=new T.ShaderMaterial({vertexShader:constantVertex,fragmentShader:planet837FragmentShader,uniforms,precision:'highp',blending:T.NoBlending,depthTest:false,depthWrite:false,toneMapped:false});
  geometry=new T.BufferGeometry();geometry.setAttribute('position',new T.Float32BufferAttribute([-1,-1,0,3,-1,0,-1,3,0],3));
  const mesh=new T.Mesh(geometry,material);mesh.frustumCulled=false;const scene=new T.Scene();scene.add(mesh);const camera=new T.Camera();
  target=new T.WebGLRenderTarget(WIDTH,HEIGHT,{type:T.FloatType,format:T.RGBAFormat,minFilter:T.NearestFilter,magFilter:T.NearestFilter,depthBuffer:false,stencilBuffer:false,generateMipmaps:false});target.texture.colorSpace=T.NoColorSpace;
  const summary=errorSummary(),cases=[],buffer=new Float32Array(WIDTH*HEIGHT*4);
  for(const value of pixelCases){
   uniforms.caseUV01.value.fromArray(value.uv01);uniforms.caseUV23.value.fromArray(value.uv23);uniforms.caseScreen.value.fromArray(value.screen);uniforms.caseUV4Rim.value.set(.25,.75,value.rim);uniforms.caseLight.value.set(.37,.73,1.13);
   material.uniformsNeedUpdate=true;renderer.setRenderTarget(target);renderer.render(scene,camera);renderer.readRenderTargetPixels(target,0,0,WIDTH,HEIGHT,buffer);
   assert(renderer.getContext().getError()===renderer.getContext().NO_ERROR,'WebGL error in Three float fragment replay');
   const inputs={v1:value.uv01,v2:value.uv23,v3:[.25,.75,value.rim,0],v4:[.37,.73,1.13,0],v5:value.screen};
   const expected=oracle.execute({inputs,cb:cbRows(packed),sample:textureSet.sample}).o0;
   for(let pixel=0;pixel<WIDTH*HEIGHT;pixel++)compare(summary,buffer.subarray(pixel*4,pixel*4+4),expected,value.name+':'+pixel,tolerances.fragment);
   cases.push({name:value.name,expected,actual:Array.from(buffer.subarray(0,4)),unclampedAlpha:expected[3]});
  }
  return {summary,cases};
 }finally{renderer.setRenderTarget(null);target?.dispose();material?.dispose();geometry?.dispose();}
}

let active;
window.runPlanet837Oracle=()=>{
 if(active)return active;
 active=(async()=>{
  const result={schema:'planet837-gpu-oracle/1',passed:false,execution:'actual GPU only when this fixture is explicitly opened',nativeActiveLightingVerified:false,nativeFinalTargetVerified:false,tolerances,vertex:[],fragment:[],limits:['Synthetic texture RGBA32F nearest/repeat; no original PNG/filter equivalence claim','Unblended Float32 target; native blend/depth/cull/final target are separate gates','VM MAD/dot/transcendental tolerance; not native D3D driver bit parity','No room integration, account visibility or performance measurement']};
  let renderer,canvas;document.getElementById('run').disabled=true;
  try{
   document.getElementById('result').textContent='Reading pinned static source and replaying original instructions…';
   const [sceneBytes,vsBytes,psBytes]=await Promise.all([read(ROOT+'scene-spec.json',PLANET837_SCENE_SHA256),read('./planet837-vs2.dxbc'),read('./planet837-ps6.dxbc')]);
   const source=JSON.parse(new TextDecoder().decode(sceneBytes)),mesh=source.meshes.find(m=>m.id==='unity default resources:10207'),shader=source.shaders.find(s=>s.id==='resources.assets:837');
   assert(mesh?.sha256===MESH_SHA&&mesh.vertexCount===515,'Source sphere metadata differs');
   const meshBytes=await read(ROOT+mesh.path,MESH_SHA),attributes=Object.fromEntries(['position','normal','uv'].map(name=>{const a=mesh.attributes[name];return [name,{data:new Float32Array(meshBytes,a.offset,a.bytes/4),size:a.itemSize}];}));
   const [vertexOracle,fragmentOracle]=await Promise.all([compilePlanet837BrowserOracle(new Uint8Array(vsBytes),{stage:'vertex'}),compilePlanet837BrowserOracle(new Uint8Array(psBytes),{stage:'fragment'})]);
   result.sources={scene:PLANET837_SCENE_SHA256,mesh:MESH_SHA,vertex:vertexOracle.program.source.sha256,fragment:fragmentOracle.program.source.sha256};
   canvas=document.createElement('canvas');document.body.append(canvas);renderer=new T.WebGLRenderer({canvas,antialias:false,alpha:false,preserveDrawingBuffer:false});renderer.setPixelRatio(1);renderer.setSize(WIDTH,HEIGHT,false);renderer.toneMapping=T.NoToneMapping;renderer.outputColorSpace=T.LinearSRGBColorSpace;
   renderer.debug.onShaderError=(gl,program,vs,ps)=>{throw Error('Three shader compilation failed: '+gl.getProgramInfoLog(program)+' '+gl.getShaderInfoLog(vs)+' '+gl.getShaderInfoLog(ps));};
   const gl=renderer.getContext();assert(gl instanceof WebGL2RenderingContext,'WebGL2 is required');assert(gl.getExtension('EXT_color_buffer_float'),'EXT_color_buffer_float is required');
   result.capabilities={webgl2:true,floatColorBuffer:true,maxVertexUniformVectors:gl.getParameter(gl.MAX_VERTEX_UNIFORM_VECTORS),maxFragmentUniformVectors:gl.getParameter(gl.MAX_FRAGMENT_UNIFORM_VECTORS),maxInterleavedComponents:gl.getParameter(gl.MAX_TRANSFORM_FEEDBACK_INTERLEAVED_COMPONENTS)};
   assert(result.capabilities.maxInterleavedComponents>=stride,'Transform feedback limit is insufficient');
   const materials=['resources.assets:20','resources.assets:21','resources.assets:26'].map(id=>{const native=source.materials.find(m=>m.id===id);assert(native?.shader==='resources.assets:837','Source planet material differs');return {id,values:planet837MaterialValues(native,shader)};});
   for(const material of materials)for(let state=0;state<3;state++){
    const packed=packPlanet837Uniforms(material.values,frame(state)),gpu=vertexReplay(gl,attributes,packed),summary=errorSummary();
    for(let i=0;i<mesh.vertexCount;i++){
     const position=Array.from(attributes.position.data.subarray(i*3,i*3+3)),normal=Array.from(attributes.normal.data.subarray(i*3,i*3+3)),uv=Array.from(attributes.uv.data.subarray(i*2,i*2+2));
     const expected=vertexOracle.execute({inputs:{v0:[...position,1],v2:[...normal,0],v3:[...uv,0,0]},cb:cbRows(packed)});
     const flat=[expected.o0[0],expected.o0[1],Math.fround(2*expected.o0[2]-expected.o0[3]),expected.o0[3],...expected.o1,...expected.o2,...expected.o3.slice(0,3),...expected.o4.slice(0,3),...expected.o5];
     compare(summary,gpu.subarray(i*stride,(i+1)*stride),flat,'vertex'+i,tolerances.vertex);
    }
    result.vertex.push({material:material.id,state,vertices:mesh.vertexCount,summary});
   }
   renderer.resetState();
   for(const mode of ['constant','repeat-nearest-2x2']){
    const textures=textureFixture(mode);
    try{for(const material of materials){const replay=pixelReplay(renderer,fragmentOracle,material.values,frame(mode==='constant'?0:2),textures);result.fragment.push({material:material.id,textureMode:mode,...replay});}}
    finally{textures.dispose();}
   }
   const summaries=[...result.vertex,...result.fragment].map(r=>r.summary);
   result.passed=summaries.every(s=>s.failures.length===0&&s.nonfinite===0);
   result.hasAlphaAboveOne=result.fragment.some(r=>r.cases.some(c=>c.expected[3]>1&&c.actual[3]>1));
   assert(result.hasAlphaAboveOne,'Float-target fixture failed to exercise unclamped alpha above one');
  }catch(error){result.error=String(error?.stack||error);result.passed=false;}
  finally{
   if(renderer){renderer.setRenderTarget(null);renderer.dispose();renderer.forceContextLoss();}canvas?.remove();document.getElementById('run').disabled=false;
   window.planet837Result=result;document.getElementById('result').textContent=JSON.stringify(result,null,2);
  }
  return result;
 })().finally(()=>{active=null;});return active;
};
document.getElementById('run').addEventListener('click',()=>{window.planet837Ready=window.runPlanet837Oracle();});
if(new URL(location.href).searchParams.get('autorun')!=='0')window.planet837Ready=window.runPlanet837Oracle();
else document.getElementById('result').textContent='Ready. Run with window.planet837Ready = window.runPlanet837Oracle().';
