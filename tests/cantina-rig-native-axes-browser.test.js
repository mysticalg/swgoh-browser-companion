// Isolated real GLTF/Three render; every request is fulfilled from local bytes.
// No helper/server/game is contacted, and no application runtime is loaded.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {chromium} from './browser-test-support.js';
const root=fileURLToPath(new URL('../',import.meta.url)),folder=path.join(root,'work/cantina-rig-native-axes');
test('exact native-axis poses render on original models without requests or page errors',{skip:!process.argv.includes('--capture')},async()=>{
 await fs.mkdir(folder,{recursive:true});
 const manifest=JSON.parse(await fs.readFile(path.join(root,'assets/cantina/rig-native-axes/manifest.json')));
 const cards=[
  {key:'vader',kind:'walk',label:'Vader · previous borrowed axes',clip:'assets/cantina/locomotion/vader.json'},
  {key:'vader',kind:'walk',label:'Vader · exact native axes (contact-disabled)',clip:'assets/cantina/rig-native-axes/vader-walk.json'},
  {key:'han',kind:'walk',label:'Han · previous borrowed axes',clip:'assets/cantina/owned-poses-v2/han-hmn_barpatron_walk.json'},
  {key:'han',kind:'idle',label:'Han · exact original home idle fallback',clip:'assets/cantina/rig-native-axes/han-idle.json'}
 ].map(c=>({...c,model:manifest.rigs[c.key].modelFile,scale:1.9821430206298827/manifest.rigs[c.key].exportNormalizationScale}));
 const html=`<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#152332;color:white;font:16px sans-serif}canvas{display:block}.labels{position:fixed;bottom:10px;left:0;right:0;display:grid;grid-template-columns:repeat(4,1fr);text-align:center;font-size:15px;padding:8px}small{display:block;color:#bddcff;margin-top:4px}</style><script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script><div class="labels"></div><script type="module">
import * as THREE from 'three';import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';import {nativeAnimationClip} from '/native-animation.js';import {RIG_NATIVE_AXES,verifyNativeAxesRig,bindNativeAxesClip} from '/assets/cantina/rig-native-axes/loader.js';
const cards=${JSON.stringify(cards)},scene=new THREE.Scene();scene.background=new THREE.Color('#152332');scene.add(new THREE.HemisphereLight(0xffffff,0x586375,3));const light=new THREE.DirectionalLight(0xffffff,3);light.position.set(-3,6,6);scene.add(light);
const renderer=new THREE.WebGLRenderer({antialias:true});renderer.setSize(1280,800);renderer.setPixelRatio(1);document.body.append(renderer.domElement);const camera=new THREE.OrthographicCamera(-6.5,6.5,4.5,-3.625,.1,50);camera.position.set(0,3.1,12);camera.lookAt(0,3.1,0);scene.add(new THREE.GridHelper(20,20,0x8ca6ba,0x3b5365));const loader=new GLTFLoader(),actors=[];
for(let i=0;i<cards.length;i++){const card=cards[i],gltf=await loader.loadAsync('/'+card.model),root=gltf.scene,clipBytes=new Uint8Array(await(await fetch('/'+card.clip)).arrayBuffer()),data=JSON.parse(new TextDecoder().decode(clipBytes)),mixer=new THREE.AnimationMixer(root);root.scale.setScalar(card.scale);root.position.set(-4.8+i*3.2,0,0);root.rotation.y=Math.PI;scene.add(root);root.updateMatrixWorld(true);let clip;
if(card.clip.includes('/rig-native-axes/')){const row=RIG_NATIVE_AXES.rigs[card.key],modelBytes=new Uint8Array(await(await fetch('/'+card.model)).arrayBuffer()),receipt=await verifyNativeAxesRig(modelBytes,{modelKey:card.key,definition:row.definition,avatarSha256:row.avatarSha256});clip=await bindNativeAxesClip(root,clipBytes,{receipt,definition:row.definition,owned:true,kind:card.kind,presentationScale:card.scale,eligible:true,reserveClearance:()=>true,inspection:row.clips[card.kind].enabled!==true});}else clip=nativeAnimationClip(root,data);
mixer.clipAction(clip).play();actors.push({root,mixer,data,card});document.querySelector('.labels').insertAdjacentHTML('beforeend','<div>'+card.label+'<small>Exact model · original props</small></div>');}
window.sample=time=>{for(const a of actors){a.mixer.setTime(Math.min(time,a.data.duration));a.root.updateMatrixWorld(true);}renderer.render(scene,camera);return actors.map(a=>{const points={};a.root.traverse(n=>{const name=n.userData.nativeBoneName;if(['Left_shldrJNT','Right_shldrJNT','Left_elbwJNT','Right_elbwJNT','Left_wrstJNT','Right_wrstJNT','headJNT'].includes(name))points[name]=n.getWorldPosition(new THREE.Vector3()).toArray();});return {key:a.card.key,clip:a.card.clip,points};});};window.sample(0);window.ready=true;
</script>`;
 const errors=[],blocked=[],reads=[];
 const browser=await chromium.launch({channel:'msedge',headless:true,args:['--use-angle=d3d11','--renderer-process-limit=2','--num-raster-threads=1']});
 try{
  const page=await browser.newPage({viewport:{width:1280,height:800}});page.on('pageerror',e=>errors.push(String(e)));
  await page.route('**/*',async route=>{
   const q=route.request(),u=new URL(q.url());
   if(q.method()!=='GET'||u.origin!=='http://127.0.0.1:51795'){blocked.push({method:q.method(),origin:u.origin});return route.abort();}
   if(u.pathname==='/fixture')return route.fulfill({contentType:'text/html',body:html});
   const p=path.resolve(root,'.'+decodeURIComponent(u.pathname));
   if(!p.startsWith(root)||u.pathname.startsWith('/api/')){blocked.push({path:u.pathname});return route.abort();}
   try{const body=await fs.readFile(p);reads.push(u.pathname);return route.fulfill({body,contentType:p.endsWith('.js')?'application/javascript':p.endsWith('.json')?'application/json':'application/octet-stream'});}catch(e){errors.push('Missing local fixture asset '+u.pathname);return route.abort();}
  });
  await page.goto('http://127.0.0.1:51795/fixture');await page.waitForFunction(()=>window.ready,null,{timeout:60000});
  const samples=[];
  for(const [name,t] of [['start',0],['quarter',1/3],['half',2/3],['threequarter',1]]){samples.push({t,actors:await page.evaluate(t=>window.sample(t),t)});await page.screenshot({path:path.join(folder,'before-after-'+name+'.png')});}
  // Native corrected relaxed fidgets/idle, compared on the same exact Vader rig.
  // Reuse the same fixture with approved candidates rather than start app/UI.
  const relaxed=cards.map((c,i)=>({...c,key:'vader',kind:['idle','lookleft','shoulder','walk'][i],label:['Vader native home idle','Vader native look-left','Vader native shoulder fidget','Vader native walk · disabled'][i],model:manifest.rigs.vader.modelFile,scale:cards[0].scale,clip:'assets/cantina/rig-native-axes/vader-'+['idle','lookleft','shoulder','walk'][i]+'.json'}));
  await page.route('http://127.0.0.1:51795/relaxed',route=>route.fulfill({contentType:'text/html',body:html.replace(JSON.stringify(cards),JSON.stringify(relaxed))}));
  await page.goto('http://127.0.0.1:51795/relaxed');await page.waitForFunction(()=>window.ready,null,{timeout:60000});
  for(const [name,t] of [['start',0],['one-second',1],['two-seconds',2]]){samples.push({relaxed:true,t,actors:await page.evaluate(t=>window.sample(t),t)});await page.screenshot({path:path.join(folder,'relaxed-'+name+'.png')});}
  assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);assert(reads.some(x=>x.endsWith('vader.glb')));assert(reads.some(x=>x.endsWith('han.glb')));
  await fs.writeFile(path.join(folder,'browser-report.json'),JSON.stringify({errors,blocked,reads,samples,cards,relaxed},null,2));
 }catch(error){await fs.writeFile(path.join(folder,'browser-failure.json'),JSON.stringify({errors,blocked,error:String(error)},null,2));throw error;}finally{await browser.close();}
});
