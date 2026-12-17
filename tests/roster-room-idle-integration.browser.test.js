import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {createServer} from 'node:http';
import {build} from 'vite';
import {chromium} from './browser-test-support.js';

test('real provider native skin cycles produce visible GPU motion with original textures, pause and clean teardown', {timeout:120000},async()=>{
 const root=process.cwd(),work=path.join(root,'work/roster-room-idle-integration/browser'),outDir=path.join(work,'build');await fs.mkdir(work,{recursive:true});
 const html=`<!doctype html><meta charset="utf-8"><link rel="icon" href="data:,"><style>html,body{margin:0;background:#101820}canvas{display:block}</style><script type="module">
 import * as THREE from 'three';import {createRosterRoomSourceProvider} from '/roster-room-source-provider.js';import catalogue from '/assets/roster/catalogue.json';import bindings from '/assets/cantina/roster-models.json';
 const baseURL=new URL('/starwars/character-models/manifest.json',location.href),manifest=await(await fetch(baseURL)).json();
 const provider=await createRosterRoomSourceProvider({catalogue,bindings,manifest,baseURL,evidenceBaseURL:new URL('/starwars/assets/roster-room-source-evidence/',location.href),animateNativeIdles:true,maxTemplates:0,maxTextureSize:256});
 const scene=new THREE.Scene();scene.background=new THREE.Color('#101820');const camera=new THREE.PerspectiveCamera(38,1280/720,.02,100),renderer=new THREE.WebGLRenderer({antialias:false,preserveDrawingBuffer:true});renderer.setPixelRatio(1);renderer.setSize(1280,720);renderer.outputColorSpace=THREE.SRGBColorSpace;document.body.append(renderer.domElement);
 scene.add(new THREE.HemisphereLight(0xd9eaff,0x303b4a,2));const light=new THREE.DirectionalLight(0xffefd5,3);light.position.set(3,6,5);scene.add(light);const actors=[],box=new THREE.Box3();
 const probe=new THREE.Mesh(new THREE.PlaneGeometry(1,1),new THREE.MeshStandardMaterial());probe.position.z=-1;probe.frustumCulled=false;scene.add(probe);renderer.render(scene,camera);scene.remove(probe);probe.geometry.dispose();probe.material.dispose();renderer.render(scene,camera);const rendererBaseline={...renderer.info.memory};

 for(const [i,definition]of ['HANSOLO','BB8','THEMANDALORIAN','B1BATTLEDROIDV2','CAPTAINREX','SEVENTHSISTER'].entries()){
 const lease=await provider.acquire({definition});if(!lease.animation)throw Error(definition+': '+JSON.stringify(lease.animationUnavailable||lease));
 const wrapper=new THREE.Group();wrapper.scale.setScalar(lease.scaleContract.outerScale);wrapper.rotation.y=lease.facing.yaw;wrapper.position.set((i-2.5)*2.1,-lease.anatomy.soleY*lease.scaleContract.outerScale,0);wrapper.add(lease.object);scene.add(wrapper);wrapper.updateMatrixWorld(true);
 const bounds=new THREE.Box3(new THREE.Vector3(...lease.animationEnvelope.min),new THREE.Vector3(...lease.animationEnvelope.max)).applyMatrix4(wrapper.matrixWorld);box.union(bounds);actors.push({lease,wrapper,definition});}
 const center=box.getCenter(new THREE.Vector3()),size=box.getSize(new THREE.Vector3());camera.position.copy(center).add(new THREE.Vector3(0,.4*size.y,Math.max(size.x/(2*Math.tan(camera.fov*Math.PI/360)*camera.aspect),size.y/(2*Math.tan(camera.fov*Math.PI/360)))*1.3+1));camera.lookAt(center);camera.updateMatrixWorld(true);
 let reference=null;function render(fraction){for(const a of actors)a.lease.animation.seek((a.lease.pose.clipStop-a.lease.pose.clipStart)*fraction);scene.updateMatrixWorld(true);renderer.render(scene,camera);const gl=renderer.getContext();gl.finish();const bytes=new Uint8Array(1280*720*4);gl.readPixels(0,0,1280,720,gl.RGBA,gl.UNSIGNED_BYTE,bytes);let changedPixels=0;if(reference)for(let i=0;i<bytes.length;i+=4)if(bytes[i]!==reference[i]||bytes[i+1]!==reference[i+1]||bytes[i+2]!==reference[i+2])changedPixels++;reference=bytes;return {changedPixels,diagnostics:actors.map(a=>({definition:a.definition,height:a.lease.scaleContract.toWorldLength(a.lease.anatomy.soleToHead),animation:a.lease.animation.getDiagnostics()})),draw:{...renderer.info.render},memory:{...renderer.info.memory}};}
 window.fixture={ready:true,render,async cleanup(){for(const a of actors){a.lease.release();a.wrapper.removeFromParent();}provider.destroy();renderer.render(scene,camera);const result={rendererBaseline,provider:provider.diagnostics(),gpu:{...renderer.info.memory}};renderer.dispose();renderer.forceContextLoss();return result;}};
 </script>`;
 // This fixture uses actual native model/pose/texture bytes. Display lights and
 // camera are deliberately authored; no native lighting/FSM parity is claimed.
 await fs.writeFile(path.join(work,'index.html'),html);
 await build({configFile:false,root,base:'/starwars/',logLevel:'error',build:{outDir,emptyOutDir:true,rollupOptions:{input:path.join(work,'index.html')}}});
 const errors=[],blocked=[],requests=[];
 const server=createServer(async(req,res)=>{try{const p=decodeURIComponent(new URL(req.url,'http://fixture').pathname);if(req.method!=='GET'||!p.startsWith('/starwars/')||p.includes('..'))return res.writeHead(404).end();const rel=p.slice('/starwars/'.length);let file=p==='/starwars/'?path.join(outDir,path.relative(root,path.join(work,'index.html'))):path.join(outDir,rel);
   try{await fs.access(file);}catch{if(rel.startsWith('character-models/'))file=path.join(root,'dist',rel);else if(rel.startsWith('assets/roster-room-'))file=path.join(root,rel);else return res.writeHead(404).end();}
   const raw=await fs.readFile(file),mime={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.png':'image/png','.webp':'image/webp','.glb':'model/gltf-binary'};res.writeHead(200,{'Content-Type':mime[path.extname(file)]||'application/octet-stream'}).end(raw);
  }catch{res.writeHead(404).end();}});await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;let browser;
 try{
  browser=await chromium.launch({channel:'msedge',headless:true,args:['--use-angle=d3d11','--renderer-process-limit=1']});const page=await browser.newPage({viewport:{width:1280,height:720}});page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
  await page.route('**/*',r=>{const q=r.request();requests.push(new URL(q.url()).pathname);if(q.method()!=='GET'||!q.url().startsWith(origin+'/starwars/')||q.url().includes('/api/')){blocked.push(q.url());return r.abort();}return r.continue();});
  await page.goto(origin+'/starwars/');await page.waitForFunction(()=>window.fixture?.ready,null,{timeout:60000});
  const before=await page.evaluate(()=>fixture.render(0));await page.screenshot({path:path.join(work,'before.png')});const after=await page.evaluate(()=>fixture.render(.37));await page.screenshot({path:path.join(work,'after.png')});const changed=after.changedPixels;
  assert(changed>100);assert.equal(after.diagnostics.length,6);assert(after.diagnostics.every(d=>d.animation.originalWeightedSkinRestored));const cleanup=await page.evaluate(()=>fixture.cleanup());await fs.writeFile(path.join(work,'cleanup-interim.json'),JSON.stringify(cleanup,null,2));assert.equal(cleanup.provider.retainedBytes,0);assert.equal(cleanup.provider.idlePayload.activeLeases,0);assert.equal(cleanup.provider.idlePayload.bytes,0);assert.equal(cleanup.gpu.geometries,0);assert.equal(cleanup.rendererBaseline.textures,1,'Three shared DFG LUT baseline');assert.equal(cleanup.gpu.textures,cleanup.rendererBaseline.textures);assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
  await fs.writeFile(path.join(work,'report.json'),JSON.stringify({passed:true,changedPixels:changed,draw:after.draw,memory:after.memory,actors:after.diagnostics,cleanup,errors,blocked,requests:requests.length,qualification:'Original weighted skin/local source cycles and textures; authored display lights/camera/regenerated normals; no whole Animator/FSM/finger/native-lighting claim; renderer-owned DFG LUT retained to renderer/context teardown'},null,2));
 }finally{await browser?.close();server.closeAllConnections();await new Promise(r=>server.close(r));}
});
