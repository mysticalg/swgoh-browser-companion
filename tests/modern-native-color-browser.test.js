import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {createServer} from 'node:http';
import {fileURLToPath} from 'node:url';
import {chromium} from './browser-test-support.js';

test('actual presented GPU pixels preserve raw native Gamma RGB without altering standard actors', {timeout:60000}, async()=>{
  const root=new URL('../',import.meta.url),errors=[],requests=[];
  const html=`<!doctype html><link rel="icon" href="data:,"><script type="importmap">{"imports":{"three":"/starwars/vendor/three.module.js"}}</script><script type="module">
import * as THREE from 'three';import {applyModernNativeColorPipeline} from '/starwars/modern-native-color-pipeline.js';
const renderer=new THREE.WebGLRenderer({antialias:false,preserveDrawingBuffer:true});renderer.setSize(32,32);renderer.outputColorSpace=THREE.SRGBColorSpace;document.body.append(renderer.domElement);
const scene=new THREE.Scene(),camera=new THREE.OrthographicCamera(-1,1,1,-1,.1,10);camera.position.z=2;
const root=new THREE.Group();root.userData={nativeRoomVariant:'modern',sourceRoot:'env_home_pre'};scene.add(root);
const texture=new THREE.DataTexture(new Uint8Array([51,127,229,255]),1,1);texture.colorSpace=THREE.NoColorSpace;texture.needsUpdate=true;
const native=new THREE.ShaderMaterial({uniforms:{map:{value:texture}},vertexShader:'varying vec2 v;void main(){v=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'uniform sampler2D map;varying vec2 v;void main(){gl_FragColor=texture2D(map,v);\\n#include <colorspace_fragment>\\n}'});
native.userData={nativeMaterialId:'source-program',coverage:'native-equations-engine-globals-unverified'};
const fallback=new THREE.MeshBasicMaterial({map:texture});fallback.userData={nativeMaterialId:'source-fallback',coverage:'source-texture-fallback-not-native-program'};
const actor=new THREE.MeshBasicMaterial({color:new THREE.Color(.2,.5,.9)}),geometry=new THREE.PlaneGeometry(2,2),mesh=new THREE.Mesh(geometry,native);root.add(mesh);
function pixel(m){mesh.material=m;renderer.render(scene,camera);const gl=renderer.getContext(),p=new Uint8Array(4);gl.finish();gl.readPixels(16,16,1,1,gl.RGBA,gl.UNSIGNED_BYTE,p);return [...p];}
const before={native:pixel(native),fallback:pixel(fallback),actor:pixel(actor)};mesh.material=[native,fallback];const policy=applyModernNativeColorPipeline({root},{THREE});
const after={native:pixel(native),fallback:pixel(fallback),actor:pixel(actor)},diagnostics=policy.describe();policy.restore();const restored=pixel(native);
const result={before,after,restored,diagnostics,outputColorSpace:renderer.outputColorSpace,toneMapping:renderer.toneMapping,exposure:renderer.toneMappingExposure};
geometry.dispose();native.dispose();fallback.dispose();actor.dispose();texture.dispose();renderer.dispose();renderer.forceContextLoss();window.result=result;
</script>`;
  const server=createServer(async(req,res)=>{try{requests.push(req.url);let data;
    if(req.url==='/starwars/fixture.html')return res.writeHead(200,{'Content-Type':'text/html'}).end(html);
    if(req.url==='/starwars/modern-native-color-pipeline.js')data=await fs.readFile(new URL('modern-native-color-pipeline.js',root));
    else if(/^\/starwars\/vendor\/three\.(module|core)\.js$/.test(req.url))data=await fs.readFile(new URL('node_modules/three/build/'+req.url.split('/').at(-1),root));
    else return res.writeHead(404).end();res.writeHead(200,{'Content-Type':'text/javascript'}).end(data);
  }catch{res.writeHead(500).end();}});await new Promise(r=>server.listen(0,'127.0.0.1',r));let browser;
  try{browser=await chromium.launch({channel:'msedge',headless:true,args:['--use-angle=d3d11']});const page=await browser.newPage();page.on('pageerror',e=>errors.push(e.message));await page.goto('http://127.0.0.1:'+server.address().port+'/starwars/fixture.html');await page.waitForFunction(()=>window.result);const result=await page.evaluate(()=>window.result);
    for(const kind of ['native','fallback'])for(let i=0;i<3;i++)assert(Math.abs(result.after[kind][i]-[51,127,229][i])<=1,JSON.stringify(result));
    assert(result.before.native[0]>110);assert.deepEqual(result.after.actor,result.before.actor);assert.deepEqual(result.restored,result.before.native);assert.equal(result.diagnostics.translatedMaterials,1);assert.equal(result.diagnostics.fallbackMaterials,1);assert.equal(result.exposure,1);assert.deepEqual(errors,[]);
    const dir=new URL('work/modern-gfx-audit/',root);await fs.mkdir(dir,{recursive:true});await fs.writeFile(new URL('gpu-color-report.json',dir),JSON.stringify({passed:true,...result,errors,requests},null,2));
  }finally{await browser?.close();await new Promise(r=>server.close(r));}
});
