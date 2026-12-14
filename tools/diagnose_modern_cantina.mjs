// Local, fixed-workload stage diagnostics. Never sends any game mutations.
import {chromium} from '@playwright/test';
import fs from 'node:fs/promises';
import path from 'node:path';
const out=process.env.SWGOH_CAPTURE;if(!out||!path.isAbsolute(out))throw Error('Set SWGOH_CAPTURE to an absolute directory');await fs.mkdir(out,{recursive:true});
const browser=await chromium.launch({channel:'msedge',headless:true});const errors=[];
try{
 const page=await browser.newPage({viewport:{width:1280,height:800},deviceScaleFactor:1});page.setDefaultTimeout(180000);page.on('pageerror',e=>errors.push(String(e)));page.on('requestfailed',request=>errors.push(new URL(request.url()).pathname+': '+request.failure()?.errorText));page.on('response',response=>{if(response.status()>=400)errors.push(new URL(response.url()).pathname+': HTTP '+response.status());});
 await page.route('**/api/**',route=>route.request().method()==='GET'?route.continue():route.abort());
 if(process.env.SWGOH_FIXTURE_ORIGIN)await page.route('http://127.0.0.1:5185/**',async route=>{if(route.request().method()!=='GET'){await route.abort();return;}const url=new URL(route.request().url());url.host=new URL(process.env.SWGOH_FIXTURE_ORIGIN).host;const response=await route.fetch({url:url.href});await route.fulfill({response});});
 await page.addInitScript(()=>{Object.defineProperty(crypto,'randomUUID',{value:()=> '21c0a925-8539-44ac-9010-b10d1f213161'});localStorage.setItem('swgoh-cantina-variant-v1','modern');localStorage.setItem('swgoh-scene-view-v1','cantina');localStorage.setItem('swgoh-sound-enabled','false');localStorage.setItem('swgoh-display-quality-v1','high');});
 await page.goto('http://127.0.0.1:5185/',{waitUntil:'domcontentloaded'});try{await page.waitForFunction(()=>window.__game&&document.querySelector('#loading')?.hidden&&__game.sceneViews.getCantinaActors('modern').length===32,{},{timeout:Number(process.env.SWGOH_READY_MS||180000)});}catch(error){console.log(JSON.stringify({errors,state:await page.evaluate(()=>{const g=window.__game,s=g?.scenes;return {loading:document.querySelector('#loading')?.textContent,game:Boolean(g),scene:s?.variant,actors:g?.sceneViews.getCantinaActors('modern').length,preparationError:s?.preparationError,provider:s?.cantinaProvider,actorInput:s?.modern?.actorInput,actorError:s?.modern?.actorError,pending:s?.modern?.pending};})}));throw error;}await page.evaluate(()=>__game.sceneViews.whenSettled());await page.waitForTimeout(3000);
 const measure=async(name,duration=Number(process.env.SWGOH_SAMPLE_MS||4000))=>{
  const result=await page.evaluate(async({name,duration})=>{
   const g=__game,r=g.renderer,gl=r.getContext(),ext=gl.getExtension('EXT_disjoint_timer_query_webgl2'),original=r.render,times=[],cpu=[],queries=[],gpu=[];let counter=0;const start=performance.now();
   r.render=function(...args){const query=ext&&counter++%20===0?gl.createQuery():null;if(query)gl.beginQuery(ext.TIME_ELAPSED_EXT,query);const t=performance.now();const result=original.apply(this,args);cpu.push(performance.now()-t);times.push(performance.now());if(query){gl.endQuery(ext.TIME_ELAPSED_EXT);queries.push(query);}return result;};
   await new Promise(resolve=>setTimeout(resolve,duration));const measured=performance.now()-start;r.render=original;await new Promise(resolve=>setTimeout(resolve,100));
   if(ext&&!gl.getParameter(ext.GPU_DISJOINT_EXT))for(const q of queries){if(gl.getQueryParameter(q,gl.QUERY_RESULT_AVAILABLE))gpu.push(gl.getQueryParameter(q,gl.QUERY_RESULT)/1e6);gl.deleteQuery(q);}
   const stats=values=>{const sorted=[...values].sort((a,b)=>a-b);return {mean:values.reduce((a,b)=>a+b,0)/values.length,median:sorted[Math.floor(sorted.length/2)],p95:sorted[Math.floor(sorted.length*.95)]};};
   const debug=gl.getExtension('WEBGL_debug_renderer_info');return {name,fps:times.length*1000/measured,intervalMs:stats(times.slice(1).map((t,i)=>t-times[i])),renderCpuMs:stats(cpu),gpuMs:gpu.length?stats(gpu):null,gpuSamples:gpu.length,renderer:debug?gl.getParameter(debug.UNMASKED_RENDERER_WEBGL):null,graphics:g.graphics,buffer:[r.domElement.width,r.domElement.height]};
  },{name,duration});console.log(JSON.stringify(result));return result;
 };
 const results=[];results.push(await measure('baseline'));
 if(process.env.SWGOH_WORLD_EXPERIMENT==='1'){
  const proof=await page.evaluate(async()=>{
   const g=__game,r=g.renderer,scene=g.scene,gl=r.getContext(),render=r.render,width=r.domElement.width,height=r.domElement.height,a=new Uint8Array(width*height*4),b=new Uint8Array(a.length),results=[];scene.updateMatrixWorld(true);
   await new Promise(resolve=>{r.render=function(...args){
    scene.matrixWorldAutoUpdate=false;render.apply(this,args);gl.readPixels(0,0,width,height,gl.RGBA,gl.UNSIGNED_BYTE,a);const before=[];scene.traverse(n=>before.push([n,n.matrixWorld.elements.slice(),n.bindMatrixInverse?.elements.slice()]));
    scene.matrixWorldAutoUpdate=true;render.apply(this,args);gl.readPixels(0,0,width,height,gl.RGBA,gl.UNSIGNED_BYTE,b);let changedPixels=0,maxChannelDelta=0,matrixChanges=0,maxMatrixDelta=0;
    for(let i=0;i<a.length;i+=4){let changed=false;for(let k=0;k<4;k++){const d=Math.abs(a[i+k]-b[i+k]);maxChannelDelta=Math.max(maxChannelDelta,d);changed ||= d!==0;}if(changed)changedPixels++;}
    for(const [node,world,bind]of before){let changed=false;for(let k=0;k<16;k++){let d=Math.abs(world[k]-node.matrixWorld.elements[k]);if(bind)d=Math.max(d,Math.abs(bind[k]-node.bindMatrixInverse.elements[k]));maxMatrixDelta=Math.max(maxMatrixDelta,d);changed ||= d>1e-10;}if(changed)matrixChanges++;}
    results.push({nodes:before.length,changedPixels,maxChannelDelta,matrixChanges,maxMatrixDelta});scene.matrixWorldAutoUpdate=false;if(results.length===8){r.render=render;resolve();}
   };});
   return {results,qualification:'For8actual animated frames: explicit owner world matrices without renderer traversal vs forced whole-scene renderer traversal; canvas and every node world/bind matrix compared.'};
  });console.log(JSON.stringify({worldMatrixProof:proof}));await page.waitForTimeout(2000);results.push(await measure('explicit-world-matrices'));await fs.writeFile(path.join(out,'world-matrix-proof.json'),JSON.stringify(proof,null,2));await fs.writeFile(path.join(out,'stages.json'),JSON.stringify({results,errors,accountActors:32,gameMutations:0},null,2));
 }else if(process.env.SWGOH_LIGHTMAP_EXPERIMENT==='1'){
  if(!path.isAbsolute(process.env.SWGOH_LIGHTMAP_MODULE||''))throw Error('Set SWGOH_LIGHTMAP_MODULE to the archived candidate module.');
  const source=await fs.readFile(process.env.SWGOH_LIGHTMAP_MODULE,'utf8');
  const proof=await page.evaluate(source=>{
   const g=__game,r=g.renderer,gl=r.getContext(),scene=g.scene,camera=g.camera,root=scene.children.find(n=>n.userData.nativeRoomVariant==='modern');let sample;
   root.traverse(n=>{if(!sample&&n.isMesh&&[n.material].flat().some(m=>m.userData.nativeShader==='Custom/Env/Lightmap, Emission and Fog'))sample=n;});
   const ShaderMaterial=[sample.material].flat().find(m=>m.isShaderMaterial).constructor,T={ShaderMaterial,Material:Object.getPrototypeOf(ShaderMaterial.prototype).constructor,BufferGeometry:sample.geometry.constructor,BufferAttribute:sample.geometry.getAttribute('uv1').constructor};
   const optimize=new Function(source.replace(/export /g,'')+';return optimizeModernStaticLightmaps;')(),original=camera.quaternion.clone(),axis=camera.position.clone().set(0,1,0),views=[[0,0],[.6,0],[-.6,0],[1.2,0],[-1.2,0],[Math.PI,0],[0,.25],[0,-.25]],width=r.domElement.width,height=r.domElement.height,pixels=[];
   const render=(yaw,pitch)=>{camera.quaternion.copy(original);camera.rotateOnWorldAxis(axis,yaw);camera.rotateX(pitch);camera.updateMatrixWorld(true);r.render(scene,camera);const buffer=new Uint8Array(width*height*4);gl.readPixels(0,0,width,height,gl.RGBA,gl.UNSIGNED_BYTE,buffer);return buffer;};
   for(const view of views)pixels.push(render(...view));const adapter=optimize({root,THREE:T}),comparisons=[];
   for(let view=0;view<views.length;view++){const a=pixels[view],b=render(...views[view]);let changed=0,maximum=0,sum=0;for(let i=0;i<a.length;i+=4){let diff=false;for(let k=0;k<4;k++){const delta=Math.abs(a[i+k]-b[i+k]);maximum=Math.max(maximum,delta);sum+=delta;if(delta)diff=true;}if(diff)changed++;}comparisons.push({view:views[view],changedPixels:changed,maxChannelDelta:maximum,meanChannelDelta:sum/a.length});}
   camera.quaternion.copy(original);camera.updateMatrixWorld(true);r.render(scene,camera);window.__lightmapExperiment=adapter;return {diagnostics:adapter.diagnostics(),comparisons,width,height};
  },source);console.log(JSON.stringify({lightmapPixelProof:proof}));await page.waitForTimeout(4000);results.push(await measure('shared-static-lightmaps'));
  await page.screenshot({path:path.join(out,'shared-lightmaps.png')});await fs.writeFile(path.join(out,'lightmap-pixel-proof.json'),JSON.stringify(proof,null,2));
  await fs.writeFile(path.join(out,'stages.json'),JSON.stringify({results,errors,accountActors:32,gameMutations:0,qualification:'Actual fixed-workload baseline versus external UV/material adapter in isolated browser; no lowered render quality.'},null,2));
 }else{
 await page.evaluate(()=>{const g=__game;window.__diagnostic={frame:g.sceneViews.frame,render:g.renderer.render,ratio:g.renderer.getPixelRatio(),setRatio:g.renderer.setPixelRatio};g.sceneViews.frame=()=>{g.renderer.render(g.scene,g.camera);return true;};});results.push(await measure('frozen-animation-full-render'));
 await page.evaluate(()=>{__game.sceneViews.frame=__diagnostic.frame;__game.renderer.setPixelRatio=function(){return __diagnostic.setRatio.call(this,.5);};__game.renderer.setPixelRatio(.5);});results.push(await measure('half-drawing-buffer'));
 await page.evaluate(()=>{__game.renderer.setPixelRatio=__diagnostic.setRatio;__game.renderer.setPixelRatio(__diagnostic.ratio);__diagnostic.actors=__game.sceneViews.getCantinaActors('modern').map(row=>[row.anchor,row.anchor.visible]);for(const [anchor]of __diagnostic.actors)anchor.visible=false;});results.push(await measure('room-render-actors-hidden-animation-active'));
 await page.evaluate(()=>{for(const [anchor,visible]of __diagnostic.actors)anchor.visible=visible;__game.renderer.render=()=>{};});results.push(await measure('animation-without-gpu-submission'));
 await page.evaluate(()=>{__game.renderer.render=__diagnostic.render;delete window.__diagnostic;});
 await fs.writeFile(path.join(out,'stages.json'),JSON.stringify({results,errors,accountActors:32,gameMutations:0,qualification:'Diagnostic toggles are temporary in an isolated browser. Only baseline renders the complete scene normally.'},null,2));
 }
}finally{await browser.close();}
