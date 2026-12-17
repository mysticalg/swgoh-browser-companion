// Read-only source/native scale audit. Writes evidence only under work/cantina-world-scale.
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {execFileSync} from 'node:child_process';
import * as THREE from 'three';
import {readRig} from './owned-pose-rig.mjs';

const root=fileURLToPath(new URL('../',import.meta.url));
const output=path.join(root,'work/cantina-world-scale');
await fs.mkdir(output,{recursive:true});
const json=async file=>JSON.parse(await fs.readFile(path.join(root,file),'utf8'));
const hash=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const patrons=await json('assets/cantina/patrons/manifest.json');
const roomScale=.72,nativeHumanScale=patrons.actors.find(a=>a.key.startsWith('bartender_')).matrix[5];
const excluded=/^(?:swd_|rfl_|pst_|stf_|fx_|vfx_|effect)|lightsaber|thechild|pram/i;
const foot=/ankle|ballJNT|toe|foot/i,head=/headJNT|helmet|^head$/i;

if(process.argv.includes('--source-pose')){
  const held=await json('work/cantina-walk-input.json');
  if(held.clip?.m_Name!=='hmn_barpatron_walk'||held.sourceAvatar?.m_Name!=='barpatron_05_meshAvatar')throw Error('Held native source identity mismatch');
  const input={clip:held.clip,avatar:held.sourceAvatar,animatorRoot:'unit.char_barpatron_05_pre',model:path.join(root,'assets/cantina/patrons/barpatron_05_8239919940382364784.glb')};
  const inputFile=path.join(output,'native-source-input.json'),resultFile=path.join(output,'native-source-walk.json');
  await fs.writeFile(inputFile,JSON.stringify(input));
  let wrapper=await fs.readFile(path.join(root,'tools/convert_native_animation.mjs'),'utf8');
  wrapper=wrapper.replace("const adapted=path.join(tool,'converter.mjs');",`const adapted=${JSON.stringify(path.join(output,'native-decoder.mjs'))};`);
  wrapper=wrapper.replace('fs.writeFileSync(adapted,source+',`fs.writeFileSync(adapted,source.replace("from 'unity-asset-reader'",${JSON.stringify("from '"+pathToFileURL(path.join(root,'work/animation-tools/node_modules/unity-asset-reader/dist/index.mjs')).href+"'")})+`);
  const wrapperFile=path.join(output,'native-source-convert.mjs');await fs.writeFile(wrapperFile,wrapper);
  execFileSync(process.execPath,[wrapperFile,inputFile,resultFile],{cwd:root,stdio:'pipe',timeout:45000});
  const result=JSON.parse(await fs.readFile(resultFile,'utf8'));
  result.duration=held.clip.m_MuscleClip.m_StopTime-held.clip.m_MuscleClip.m_StartTime;
  await fs.writeFile(resultFile,JSON.stringify(result));
  const avatarBasis=avatar=>{
    const human=avatar.m_Avatar.m_Human.data,skeleton=human.m_Skeleton.data,tos=new Map(avatar.m_TOS);
    return {name:avatar.m_Name,metadataSha256:hash(JSON.stringify(avatar)),bones:skeleton.m_Node.map((node,i)=>({name:tos.get(skeleton.m_ID[i])?.split('/').at(-1),index:i,parent:node.m_ParentId,rest:human.m_SkeletonPose.data.m_X[i],axes:node.m_AxesId>=0?skeleton.m_AxesArray[node.m_AxesId]:null}))};
  };
  await fs.writeFile(path.join(output,'avatar-basis.json'),JSON.stringify({heldInput:'work/cantina-walk-input.json',heldInputSha256:hash(await fs.readFile(path.join(root,'work/cantina-walk-input.json'))),nativeClip:held.clip.m_Name,source:avatarBasis(held.sourceAvatar),target:avatarBasis(held.avatar),converter:'tools/convert_native_animation.mjs',converterSha256:hash(await fs.readFile(path.join(root,'tools/convert_native_animation.mjs'))),note:'Current retarget branch decodes the source Avatar and left-multiplies rest rotations; target Avatar pre/post muscle axes are not passed to sampleHumanoid.'},null,2));
}

function sample(rig,data,time=0,worldScale=1){
  if(data)rig.apply(data,time);else rig.reset();
  let sole=Infinity,helmet=-Infinity,footVertices=0,headVertices=0;
  const all=new THREE.Box3(),body=new THREE.Box3(),meshes=new Map();
  rig.vertices((vertex,part,index)=>{
    const v=vertex.clone().multiplyScalar(worldScale);all.expandByPoint(v);
    if(!meshes.has(part.node.name))meshes.set(part.node.name,{vertices:0,excluded:excluded.test(part.node.name),bounds:new THREE.Box3()});
    const mesh=meshes.get(part.node.name);mesh.vertices++;mesh.bounds.expandByPoint(v);
    if(mesh.excluded)return;body.expandByPoint(v);
    let footWeight=0,headWeight=0;
    if(part.skin)for(let i=0;i<4;i++){
      const name=rig.nodes[part.skin.joints[part.joints[index*4+i]]].userData.nativeBoneName||'';
      const weight=part.weights[index*4+i];if(foot.test(name))footWeight+=weight;if(head.test(name))headWeight+=weight;
    }
    if(footWeight>.2){sole=Math.min(sole,v.y);footVertices++;}
    if(headWeight>.2){helmet=Math.max(helmet,v.y);headVertices++;}
  });
  const points={};
  for(const [name,node] of rig.names){if(node&&/head|pelvic|clav|shldr|elbw|wrst|shoulder|elbow|wrist|armJNT|handJNT|ankle|ballJNT/i.test(name))points[name]=node.getWorldPosition(new THREE.Vector3()).multiplyScalar(worldScale).toArray();}
  return {time,worldScale,anatomicalSoleToHelmet:footVertices&&headVertices?helmet-sole:null,soleY:Number.isFinite(sole)?sole:null,helmetY:Number.isFinite(helmet)?helmet:null,footVertices,headVertices,
    fullRenderHeight:all.max.y-all.min.y,bodyRenderHeight:body.max.y-body.min.y,points,
    meshes:[...meshes].map(([name,value])=>({name,vertices:value.vertices,excluded:value.excluded,min:value.bounds.min.toArray(),max:value.bounds.max.toArray()}))};
}

const descriptors=[];
for(const key of ['vader','jediconsular','ahsoka','mandalorian_beskar'])descriptors.push({key,role:'legacy-added',model:`assets/cantina/avatars/${key}.glb`,idle:`assets/cantina/animations/${key}.json`,walk:key==='mandalorian_beskar'?null:`assets/cantina/locomotion/${key}.json`});
for(const key of ['luke_ep4','leia_princess','han','obiwanep4','macewindu','reyjakku'])descriptors.push({key,role:'owned-v2',model:`assets/cantina/owned-poses-v2/${key}.glb`,idle:`assets/cantina/owned-poses-v2/${key}-idle.json`,walk:`assets/cantina/owned-poses-v2/${key}-hmn_barpatron_walk.json`});
descriptors.push({key:'visas_marr',role:'representative-exact',model:'assets/cantina/representative-motion/visas_marr.glb',idle:'assets/cantina/representative-motion/visas_marr-idle.json',walk:'assets/cantina/representative-motion/visas_marr-hmn_barpatron_walk.json'});
for(const actor of patrons.actors)if(/bartender_|barpatron_05_|cantina_gran_|protocoldroid_/.test(actor.key))descriptors.push({key:actor.key,role:'native-room',model:`assets/cantina/patrons/${actor.model}`,idle:`assets/cantina/patrons/${actor.animation}`,nativeMatrix:actor.matrix});
if(process.argv.includes('--source-pose')){
  const source=descriptors.find(a=>a.key.startsWith('barpatron_05_'));source.walk='work/cantina-world-scale/native-source-walk.json';
}

const actors=[];
for(const descriptor of descriptors){
  try{
    const bytes=await fs.readFile(path.join(root,descriptor.model)),rig=readRig(bytes),rest=sample(rig),normalization=descriptor.role==='legacy-added'?1.75/rest.fullRenderHeight:1;
    const worldScale=descriptor.role==='native-room'?roomScale*Math.hypot(...descriptor.nativeMatrix.slice(4,7)):normalization;
    const actorRoot=rig.root.children.find(node=>/^(?:unit\.char_|char_)/.test(node.userData.nativeBoneName||''));
    const normalizationScale=actorRoot?Math.abs(actorRoot.scale.y):null;
    const restoredNativeWorldScale=normalizationScale?roomScale*nativeHumanScale/normalizationScale:null;
    const record={...descriptor,modelSha256:hash(bytes),assetExtras:rig.doc.asset?.extras,normalizationRoot:actorRoot?{name:actorRoot.name,scale:actorRoot.scale.toArray(),position:actorRoot.position.toArray()}:null,
      recoveredExportScale:normalizationScale,restoredNativeWorldScale:descriptor.role==='native-room'?null:restoredNativeWorldScale,
      rest,worldScale,restInServedScale:sample(rig,null,0,worldScale),clips:[]};
    for(const [kind,file] of [['idle',descriptor.idle],['walk',descriptor.walk]]){
      if(!file)continue;let clipBytes;
      try{clipBytes=await fs.readFile(path.join(root,file));}catch(error){record.clips.push({kind,file,missing:true});continue;}
      const clip=JSON.parse(clipBytes),samples=[];
      for(const time of [0,clip.duration*.25,clip.duration*.5,clip.duration*.75])samples.push(sample(rig,clip,time,worldScale));
      record.clips.push({kind,file,name:clip.name,duration:clip.duration,sha256:hash(clipBytes),rig:clip.rig,tracks:clip.tracks.length,samples});
    }
    actors.push(record);
  }catch(error){actors.push({...descriptor,error:error.message});}
}
const source=await fs.readFile(path.join(root,'main.js'),'utf8');
const distFiles=await fs.readdir(path.join(root,'dist/assets'));
for(const actor of actors){
  actor.distModelMatches=[];
  for(const file of distFiles.filter(file=>file.startsWith(actor.key+'-')&&file.endsWith('.glb'))){if(hash(await fs.readFile(path.join(root,'dist/assets',file)))===actor.modelSha256)actor.distModelMatches.push(file);}
}
const report={capturedAt:new Date().toISOString(),roomScale,nativeHumanPrefabScale:nativeHumanScale,nativeHumanCombinedScale:roomScale*nativeHumanScale,
  anatomyMethod:{foot:'skinned ankle/ball/toe/foot joint influence >0.2, lowest vertex',helmet:'skinned head/helmet joint influence >0.2, highest vertex',excludedRenderers:excluded.source},
  source:{file:'main.js',sha256:hash(source),legacyFullBounds175:source.includes('root.scale.setScalar(1.75/height)'),room072:source.includes('cantinaRoot.scale.setScalar(.72)')},actors};
{
  const bytes=await fs.readFile(path.join(root,'assets/cantina/cantina.glb')),rig=readRig(bytes),parts=new Map(),bounds=new THREE.Box3();
  rig.vertices((point,part)=>{const v=point.clone().multiplyScalar(roomScale);bounds.expandByPoint(v);if(!parts.has(part.node.name))parts.set(part.node.name,new THREE.Box3());parts.get(part.node.name).expandByPoint(v);});
  const center=bounds.getCenter(new THREE.Vector3()),offset=new THREE.Vector3(-center.x,-bounds.min.y,-center.z);
  let floorY=Infinity;
  for(const [name,box] of parts)if(name.toLowerCase().includes('cantina_floor_mesh'))floorY=Math.min(floorY,box.max.y+offset.y);
  const furniture=[...parts].filter(([name])=>/table|bar_mesh|barstool/i.test(name)&&!/^icon_|surface|projector/i.test(name)).map(([name,box])=>({name,min:box.min.clone().add(offset).toArray(),max:box.max.clone().add(offset).toArray(),height:box.max.y-box.min.y,topAboveFloor:box.max.y+offset.y-floorY}));
  report.room={file:'assets/cantina/cantina.glb',sha256:hash(bytes),offset:offset.toArray(),floorY,furniture};
}
await fs.writeFile(path.join(output,'scale-and-pose.json'),JSON.stringify(report,null,2));
console.log(JSON.stringify({roomScale,nativeHumanPrefabScale:nativeHumanScale,combined:report.nativeHumanCombinedScale,actors:actors.map(a=>({key:a.key,role:a.role,error:a.error,restBody:a.restInServedScale?.anatomicalSoleToHelmet,worldScale:a.worldScale,idleBody:a.clips?.find(c=>c.kind==='idle')?.samples?.[0]?.anatomicalSoleToHelmet,walkBody:a.clips?.find(c=>c.kind==='walk')?.samples?.[0]?.anatomicalSoleToHelmet}))},null,2));

if(process.argv.includes('--browser')){
  const {chromium}=await import('@playwright/test');
  const origin='http://127.0.0.1:5185',fixtureFile='work/post-load-cached-status.json';
  const fixtureBytes=await fs.readFile(path.join(root,fixtureFile)),status=JSON.parse(fixtureBytes);
  const browser=await chromium.launch({channel:'msedge',headless:true,args:['--use-angle=d3d11','--renderer-process-limit=2','--num-raster-threads=1']});
  const blocked=[],errors=[],reads=[],warnings=[],assetFailures=[],failedRequests=[];
  const page=await browser.newPage({viewport:{width:1280,height:720}});
  await page.addInitScript(()=>{
    localStorage.setItem('swgoh-sound-enabled','false');
    HTMLMediaElement.prototype.play=function(){return Promise.resolve();};
    for(const name of ['AudioContext','webkitAudioContext']){const Native=window[name];if(Native)window[name]=class extends Native{constructor(...args){super(...args);const destination=this.destination,mute=this.createGain();mute.gain.value=0;mute.connect(destination);Object.defineProperty(this,'destination',{get:()=>mute});}};}
  });
  page.on('pageerror',error=>errors.push(error.message));
  page.on('console',message=>{if(message.type()==='warning')warnings.push(message.text());});
  page.on('response',response=>{if(response.status()>=400)assetFailures.push({path:new URL(response.url()).pathname,status:response.status()});});
  page.on('requestfailed',request=>failedRequests.push({path:new URL(request.url()).pathname,reason:request.failure()?.errorText}));
  await page.route('**/*',async route=>{
    const request=route.request(),url=new URL(request.url());
    if(request.method()!=='GET'||url.origin!==origin){blocked.push({method:request.method(),origin:url.origin,path:url.pathname});return route.abort();}
    if(url.pathname.startsWith('/api/')){reads.push(url.pathname);return route.fulfill({contentType:'application/json',body:url.pathname==='/api/status'?fixtureBytes.toString():'{}'});}
    if(url.pathname.startsWith('/assets/')){
      const file=path.join(root,'dist',url.pathname);
      if(path.relative(path.join(root,'dist/assets'),file).startsWith('..'))throw Error('Unsafe served asset path');
      const contentTypes={'.js':'text/javascript','.css':'text/css','.json':'application/json','.png':'image/png','.webp':'image/webp','.ttf':'font/ttf'};
      try{return route.fulfill({body:await fs.readFile(file),contentType:contentTypes[path.extname(file)]||'application/octet-stream'});}catch{}
    }
    if(url.pathname.startsWith('/__audit__/')){
      let file;
      if(url.pathname==='/__audit__/fixture.html')file=path.join(output,'fixture.html');
      else if(url.pathname==='/__audit__/native-animation.js')file=path.join(root,'native-animation.js');
      else if(url.pathname.startsWith('/__audit__/three/'))file=path.join(root,'node_modules/three/build',url.pathname.slice('/__audit__/three/'.length));
      else if(url.pathname.startsWith('/__audit__/addons/'))file=path.join(root,'node_modules/three/examples/jsm',url.pathname.slice('/__audit__/addons/'.length));
      else if(url.pathname.startsWith('/__audit__/asset/'))file=path.join(root,url.pathname.slice('/__audit__/asset/'.length));
      if(!file||path.relative(root,file).startsWith('..'))throw Error('Unsafe local fixture path');
      return route.fulfill({body:await fs.readFile(file),contentType:file.endsWith('.html')?'text/html':file.endsWith('.js')?'text/javascript':file.endsWith('.json')?'application/json':'application/octet-stream'});
    }
    return route.continue();
  });
  try{
    await page.goto(origin+'/',{waitUntil:'domcontentloaded'});
    await page.waitForFunction(()=>window.__game&&document.querySelector('#loading')?.hidden,null,{timeout:90000});
    await page.locator('#accountdialog').evaluate(dialog=>{if(dialog.open)dialog.close();});
    await page.locator('#runallaccounts').check();
    await page.waitForFunction(()=>__game.cantinaPlacements.length>=5,null,{timeout:90000});
    await page.waitForTimeout(3000);
    const measure=()=>page.evaluate(()=>{
      const roots=[];__game.scene.traverse(node=>{if(node.userData?.modelKey||node.userData?.nativeIdle)roots.push(node);});
      const excluded=/^(?:swd_|rfl_|pst_|stf_|fx_|vfx_|effect)|lightsaber|thechild|pram/i;
      return roots.map(actor=>{
        let sole=Infinity,head=-Infinity,nFeet=0,nHead=0;
        actor.updateWorldMatrix(true,true);
        actor.traverse(mesh=>{
          if(!mesh.isSkinnedMesh||excluded.test(mesh.name))return;
          mesh.skeleton.update();const weights=mesh.geometry.getAttribute('skinWeight'),joints=mesh.geometry.getAttribute('skinIndex'),point=mesh.position.clone();
          const getters=['getX','getY','getZ','getW'];
          for(let i=0;i<mesh.geometry.getAttribute('position').count;i++){
            let foot=0,helmet=0;
            for(let k=0;k<4;k++){const bone=mesh.skeleton.bones[joints[getters[k]](i)],name=bone.userData.nativeBoneName||bone.name,weight=weights[getters[k]](i);if(/ankle|ballJNT|toe|foot/i.test(name))foot+=weight;if(/headJNT|helmet|^head$/i.test(name))helmet+=weight;}
            if(foot<=.2&&helmet<=.2)continue;mesh.getVertexPosition(i,point);point.applyMatrix4(mesh.matrixWorld);
            if(foot>.2){sole=Math.min(sole,point.y);nFeet++;}if(helmet>.2){head=Math.max(head,point.y);nHead++;}
          }
        });
        const chain=[];for(let node=actor;node;node=node.parent){chain.push({name:node.name,type:node.type,scale:node.scale.toArray(),worldScale:node.getWorldScale(node.position.clone()).toArray()});if(node===__game.scene)break;}
        const world=actor.getWorldPosition(actor.position.clone()),cameraDepth=world.clone().applyMatrix4(__game.camera.matrixWorldInverse).z;
        return {name:actor.name,...actor.userData,anatomicalSoleToHelmet:nFeet&&nHead?head-sole:null,soleY:nFeet?sole:null,headY:nHead?head:null,position:world.toArray(),cameraDepth,chain};
      });
    });
    const before=await measure();await page.screenshot({path:path.join(output,'served-before.png')});
    await page.waitForTimeout(8000);const later=await measure();await page.screenshot({path:path.join(output,'served-later.png')});
    const served={bundle:await page.locator('script[type=module]').first().getAttribute('src'),cachedStatus:fixtureFile,cachedStatusSha256:hash(fixtureBytes),before,later,errors,blocked,warnings,assetFailures,failedRequests,staticAssetTransport:'identical current dist/assets bytes fulfilled locally to avoid loopback transport pressure',apiReadsMocked:reads};
    await fs.writeFile(path.join(output,'served-browser.json'),JSON.stringify(served,null,2));
    const cards=[{key:process.argv.includes('--source-pose')?'barpatron_05_8239919940382364784':'bartender_8455269819567369642',kind:process.argv.includes('--source-pose')?'walk':'idle',title:process.argv.includes('--source-pose')?'Native source walk, own Avatar':'Native bartender, authored room scale'},{key:'vader',kind:'idle',title:'Vader, served idle scale'},{key:'vader',kind:'walk',title:'Vader, served walk pose'},{key:'han',kind:'walk',title:'Han, served walk pose'}].map(card=>{const actor=actors.find(a=>a.key===card.key),clip=actor.clips.find(c=>c.kind===card.kind);return {...card,model:actor.model,clip:clip.file,scale:actor.worldScale,restoredScale:actor.restoredNativeWorldScale||actor.worldScale,sole:clip.samples[0].soleY,height:clip.samples[0].anatomicalSoleToHelmet};});
    const html=`<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#152332;color:white;font:16px sans-serif}canvas{display:block}#labels{position:fixed;bottom:12px;left:0;right:0;display:grid;grid-template-columns:repeat(4,1fr);text-align:center}small{display:block;color:#bfe1ff}</style><script type="importmap">{"imports":{"three":"/__audit__/three/three.module.js","three/addons/":"/__audit__/addons/"}}</script><div id="labels"></div><script type="module">
import * as THREE from 'three';import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';import {nativeAnimationClip} from '/__audit__/native-animation.js';
const cards=${JSON.stringify(cards)},scene=new THREE.Scene();scene.background=new THREE.Color('#152332');
scene.add(new THREE.HemisphereLight(0xffffff,0x586375,3));const light=new THREE.DirectionalLight(0xffffff,3);light.position.set(-3,6,6);scene.add(light);
const renderer=new THREE.WebGLRenderer({antialias:true});renderer.setSize(1280,720);renderer.setPixelRatio(1);document.body.append(renderer.domElement);const camera=new THREE.OrthographicCamera(-6,6,3.375,-3.375,.1,50);camera.position.set(0,2.5,12);camera.lookAt(0,2.5,0);
const grid=new THREE.GridHelper(16,16,0x8ca6ba,0x3b5365);scene.add(grid);const loader=new GLTFLoader(),roots=[];
for(let i=0;i<cards.length;i++){const card=cards[i],gltf=await loader.loadAsync('/__audit__/asset/'+card.model),data=await(await fetch('/__audit__/asset/'+card.clip)).json(),root=gltf.scene;const mixer=new THREE.AnimationMixer(root);mixer.clipAction(nativeAnimationClip(root,data)).play();mixer.setTime(0);root.scale.setScalar(card.scale);root.position.set(-4.5+i*3,-card.sole,0);root.rotation.y=Math.PI;scene.add(root);root.updateMatrixWorld(true);roots.push({root,card});document.querySelector('#labels').insertAdjacentHTML('beforeend','<div>'+card.title+'<small>'+card.height.toFixed(3)+' world units sole→head</small></div>');}
window.auditReady=true;window.restoreSourceUnits=()=>{for(const {root,card} of roots){root.scale.setScalar(card.restoredScale);root.position.y=-card.sole*card.restoredScale/card.scale;}renderer.render(scene,camera);};renderer.render(scene,camera);
</script>`;
    await fs.writeFile(path.join(output,'fixture.html'),html);
    await page.goto(origin+'/__audit__/fixture.html',{waitUntil:'domcontentloaded'});await page.waitForFunction(()=>window.auditReady,null,{timeout:60000});
    await page.screenshot({path:path.join(output,process.argv.includes('--source-pose')?'native-source-vs-retarget-before.png':'pose-scale-equal-depth-before.png')});
    await page.evaluate(()=>window.restoreSourceUnits());await page.screenshot({path:path.join(output,process.argv.includes('--source-pose')?'native-source-vs-retarget-restored.png':'diagnostic-source-unit-restoration.png')});
    await fs.writeFile(path.join(output,'browser-summary.json'),JSON.stringify({servedBundle:served.bundle,actualActors:before.map(a=>({key:a.modelKey||a.name,role:a.role||'native-room',height:a.anatomicalSoleToHelmet})),errors,blocked,fixtureCards:cards},null,2));
    console.log(JSON.stringify({browser:'captured',servedBundle:served.bundle,actors:before.length,renderedAddedActors:before.filter(a=>a.role&&Number.isFinite(a.anatomicalSoleToHelmet)).length,errors,blocked,failedRequests}));
  }finally{await browser.close();}
}
