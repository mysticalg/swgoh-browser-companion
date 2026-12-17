import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import * as THREE from 'three';
import {readRig} from '../tools/owned-pose-rig.mjs';

const base=new URL('../',import.meta.url),directory=new URL('assets/cantina/gesture-playback/',base);
const read=url=>JSON.parse(fs.readFileSync(url)),hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const fetchStatic=async url=>{const bytes=fs.readFileSync(url);return {ok:true,arrayBuffer:async()=>bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength)};};
async function harness({shared=false,yaw=0,position=[0,0,0],reserveMode='free'}={}){
 const api=await import('../cantina-native-gesture-player.js'),m=read(new URL('manifest.json',directory)),modelBytes=fs.readFileSync(new URL(m.model.file,base)),rig=readRig(modelBytes),assets=await api.loadHanNativeGestureAssets({fetchImpl:fetchStatic});
 await api.verifyHanNativeGestureRig(rig.root,modelBytes);const anchor=new THREE.Group();anchor.position.fromArray(position);anchor.rotation.y=yaw;anchor.add(rig.root);api.placeHanNativeGestureRig(rig.root);anchor.updateMatrixWorld(true);
 const mixer=new THREE.AnimationMixer(rig.root),clips=api.buildHanNativeGestureClips(rig.root,assets),idleAction=shared?mixer.clipAction(clips.idle).play():null,context={definition:'HANSOLO',modelKey:'han',owned:true,accountKey:'fixture-generation-1',walking:false,modal:false,hidden:false};
 const leases={created:0,released:0,valid:true,mode:reserveMode,requests:[]};
 const reserve=required=>{leases.requests.push(required);if(leases.mode==='blocked')return {granted:false};leases.created++;let released=false;return {granted:true,reservedRadius:leases.mode==='small'?required.radius-.01:required.radius,center:[...required.center],isValid:()=>leases.valid,release(){assert.equal(released,false,'double release');released=true;leases.released++;}};};
 const player=api.createHanNativeGesturePlayer(rig.root,{mixer,assets,idleAction,eligibility:()=>context,reserve,floorY:position[1]});mixer.update(0);
 return {api,m,rig,assets,modelBytes,anchor,mixer,clips,idleAction,context,leases,reserve,player};
}
function advance(player,seconds,step=1/120){let left=seconds;while(left>1e-10){const dt=Math.min(step,left);player.update(dt);left-=dt;}}

function contactProbes(rig){
 rig.reset();const floor=rig.bounds().min.y,probes=new Map();
 rig.vertices((v,p,i)=>{if(!p.skin||v.y>floor+.12)return;const weights={Left:0,Right:0};for(let k=0;k<4;k++){const name=rig.nodes[p.skin.joints[p.joints[i*4+k]]].userData.nativeBoneName||'';for(const side of ['Left','Right'])if(new RegExp(`^${side}_(ankle|ball)JNT$`).test(name))weights[side]+=p.weights[i*4+k];}const side=weights.Left>weights.Right?'Left':'Right';if(weights[side]>.2){if(!probes.has(p))probes.set(p,new Map());probes.get(p).set(i,side);}});
 return probes;
}

/** Independent original-curve mixer sampling, including true entry/exit blends.
 * No pelvis/sole correction or native key/value changes are made here.
 */
export async function measureHanGesture(){
 const metadata=read(new URL('manifest.json',directory)),modelBytes=fs.readFileSync(new URL(metadata.model.file,base)),rig=readRig(modelBytes),probes=contactProbes(rig),rest=rig.bounds();
 const placement={nominalHeight:1.75,restBounds:{min:rest.min.toArray(),max:rest.max.toArray()},scale:1.75/(rest.max.y-rest.min.y)};placement.groundOffset=-rest.min.y*placement.scale;
 const playerModule=await import('../cantina-native-gesture-player.js'),assets=await playerModule.loadHanNativeGestureAssets({fetchImpl:fetchStatic});
 await playerModule.verifyHanNativeGestureRig(rig.root,modelBytes);const clips=playerModule.buildHanNativeGestureClips(rig.root,assets);
 const enter=metadata.transitions.enter.seconds,exitAt=metadata.clips.fidget.duration*metadata.transitions.exit.normalizedExitTime,endAt=exitAt+metadata.transitions.exit.seconds;
 const bounds=new THREE.Box3(),bodyBounds=new THREE.Box3(),weaponBounds=new THREE.Box3(),perFoot={Left:{min:Infinity,max:-Infinity},Right:{min:Infinity,max:-Infinity}},samples=[],weapons=new Set(),jointFirst={},jointMotion={};let minSole=Infinity,maxSole=-Infinity,persistentPenetrationSeconds=0,maxRun=0,highestNativeTime=0,maxRootError=0;
 // Native root/placement is constant. Sixteen starting home-idle phases cover
 // entry blends; .12m padding reserves interpolation/phase sampling margin.
 for(let phase=0;phase<16;phase++){
  rig.reset();rig.root.scale.setScalar(placement.scale);rig.root.position.y=placement.groundOffset;rig.root.updateMatrixWorld(true);const rootBefore=rig.root.matrixWorld.toArray();
  const mixer=new THREE.AnimationMixer(rig.root),idle=mixer.clipAction(clips.idle).setLoop(THREE.LoopRepeat,Infinity).play(),fidget=mixer.clipAction(clips.fidget).setLoop(THREE.LoopOnce,1);fidget.clampWhenFinished=true;
  idle.time=metadata.clips.idle.duration*phase/16;mixer.update(0);fidget.play();idle.crossFadeTo(fidget,enter,false);
  let elapsed=0,returning=false,finished=false,penetrationRun=0;
  while(elapsed<endAt+metadata.clips.idle.duration+1e-9){
   let left=1/120;
   while(left>1e-10){
    const boundary=!returning?exitAt:!finished?endAt:Infinity,step=Math.min(left,Math.max(0,boundary-elapsed));
    if(step>1e-10){mixer.update(step);elapsed+=step;left-=step;highestNativeTime=Math.max(highestNativeTime,fidget.time);}
    if(!returning&&elapsed>=exitAt-1e-9){idle.stopFading().reset().play();idle.time=metadata.transitions.exit.idleNormalizedOffset*metadata.clips.idle.duration;fidget.crossFadeTo(idle,metadata.transitions.exit.seconds,false);returning=true;}
    else if(returning&&!finished&&elapsed>=endAt-1e-9){fidget.stop();idle.stopFading().setEffectiveWeight(1).play();finished=true;}
    else if(step<=1e-10)break;
   }
   const low={Left:Infinity,Right:Infinity};
   rig.vertices((v,p,i)=>{bounds.expandByPoint(v);const weapon=/^(pst_|rfl_|swd_|stf_)/.test(p.node.name);(weapon?weaponBounds:bodyBounds).expandByPoint(v);if(weapon)weapons.add(p.node.name);const side=probes.get(p)?.get(i);if(side)low[side]=Math.min(low[side],v.y);});
   for(const side of ['Left','Right']){perFoot[side].min=Math.min(perFoot[side].min,low[side]);perFoot[side].max=Math.max(perFoot[side].max,low[side]);}
   const sole=Math.min(low.Left,low.Right);minSole=Math.min(minSole,sole);maxSole=Math.max(maxSole,sole);
   const jointPositions={};
   if(phase===0)for(const name of ['pelvicJNT','Left_ankleJNT','Right_ankleJNT','Left_ballJNT','Right_ballJNT']){
    const p=rig.names.get(name).getWorldPosition(new THREE.Vector3());jointPositions[name]=p.toArray();jointFirst[name]??=p.clone();jointMotion[name]??={maxXZDisplacement:0,maxRise:0,maxDrop:0};const motion=jointMotion[name],origin=jointFirst[name];motion.maxXZDisplacement=Math.max(motion.maxXZDisplacement,Math.hypot(p.x-origin.x,p.z-origin.z));motion.maxRise=Math.max(motion.maxRise,p.y-origin.y);motion.maxDrop=Math.min(motion.maxDrop,p.y-origin.y);
   }
   if(sole<-.012){penetrationRun+=1/120;persistentPenetrationSeconds+=1/120;maxRun=Math.max(maxRun,penetrationRun);}else penetrationRun=0;
   maxRootError=Math.max(maxRootError,...rig.root.matrixWorld.toArray().map((v,i)=>Math.abs(v-rootBefore[i])));
   if(phase===0&&samples.length<12&&elapsed>=[0,.25,1.24,2.48,3.1,3.72,4.96,exitAt,6.2,endAt,endAt+.5,endAt+2][samples.length])samples.push({time:elapsed,phase:finished?'idle':returning?'returning':elapsed<enter?'entering':'fidget',sole,perFoot:{...low},jointPositions});
  }
  mixer.stopAllAction();mixer.uncacheRoot(rig.root);
 }
 const rawBounds={min:bounds.min.clone().sub(new THREE.Vector3(0,placement.groundOffset,0)).divideScalar(placement.scale).toArray(),max:bounds.max.clone().sub(new THREE.Vector3(0,placement.groundOffset,0)).divideScalar(placement.scale).toArray()};
 const radius=Math.max(...[bounds.min.x,bounds.max.x].flatMap(x=>[bounds.min.z,bounds.max.z].map(z=>Math.hypot(x,z))))+.12;
 return {placement,footprint:{nativeBounds:rawBounds,radius,margin:.12,nominalBounds:{min:bounds.min.toArray(),max:bounds.max.toArray()},bodyBounds:{min:bodyBounds.min.toArray(),max:bodyBounds.max.toArray()},weaponBounds:{min:weaponBounds.min.toArray(),max:weaponBounds.max.toArray()},weaponMeshes:[...weapons].sort(),sampleHz:120,initialIdlePhases:16,includesEntryAndExit:true},contact:{floorY:0,minSole,maxSole,perFoot,jointMotion,persistentPenetrationThreshold:-.012,persistentPenetrationSeconds,maxPenetrationRunSeconds:maxRun,maxRootMatrixError:maxRootError,highestNativeTime,samples},timing:{entrySeconds:enter,exitAt,endAt,nativeDuration:metadata.clips.fidget.duration}};
}

if(process.argv.includes('--measure')){
 const metadata=read(new URL('manifest.json',directory)),measurement=await measureHanGesture();Object.assign(metadata,measurement);fs.writeFileSync(new URL('manifest.json',directory),JSON.stringify(metadata,null,2)+'\n');console.log(JSON.stringify(measurement,null,2));
}else{
 test('exact original Han home/fidget data and usable nominal placement/sweep evidence',async()=>{
  const m=read(new URL('manifest.json',directory));assert.equal(m.definition,'HANSOLO');assert.equal(m.modelKey,'han');for(const ref of Object.values(m.clips)){const bytes=fs.readFileSync(new URL(ref.file,directory));assert.equal(hash(bytes),ref.sha256);}
  const actual=await measureHanGesture();assert.deepEqual(actual.placement,m.placement);assert.deepEqual(actual.footprint,m.footprint);assert.deepEqual(actual.contact,m.contact);assert.equal(actual.contact.persistentPenetrationSeconds,0);assert.equal(actual.contact.maxRootMatrixError,0);assert.equal(actual.contact.highestNativeTime,m.clips.fidget.duration);assert.ok(actual.contact.minSole>-.012);assert.ok(actual.contact.maxSole<.012);
 });
 test('caller ownership, exact model/Avatar hierarchy and full reserved sweep are mandatory',async()=>{
  const h=await harness();
  for(const patch of [{owned:false},{definition:'STORMTROOPERHAN'},{modelKey:'trooperstorm_han'},{accountKey:''},{walking:true},{modal:true}]){Object.assign(h.context,patch);assert.equal(h.player.start().started,false);Object.assign(h.context,{definition:'HANSOLO',modelKey:'han',owned:true,accountKey:'fixture-generation-1',walking:false,modal:false});}
  assert.equal(h.leases.requests.length,0);
  h.leases.mode='blocked';assert.equal(h.player.start().started,false);h.leases.mode='small';assert.equal(h.player.start().started,false);assert.equal(h.leases.released,1);
  const broken=Buffer.from(h.modelBytes);broken[broken.length-1]^=1;await assert.rejects(h.api.verifyHanNativeGestureRig(new THREE.Group(),broken),/fingerprint/);await assert.rejects(h.api.verifyHanNativeGestureRig(new THREE.Group(),h.modelBytes),/hierarchy/);
  await assert.rejects(h.api.loadHanNativeGestureAssets({fetchImpl:async()=>({ok:true,arrayBuffer:async()=>new TextEncoder().encode('{}').buffer})}),/fingerprint/);
  assert.throws(()=>h.api.createHanNativeGesturePlayer(h.rig.root,{mixer:h.mixer,assets:h.assets,eligibility:()=>h.context,reserve:h.reserve,floorY:0}),/already/);
  h.player.dispose();assert.equal(h.mixer._actions.length,0);assert.equal(h.mixer._bindings.length,0);
  let released=0;const moved=h.api.createHanNativeGesturePlayer(h.rig.root,{mixer:h.mixer,assets:h.assets,eligibility:()=>h.context,floorY:0,reserve:required=>{h.anchor.position.x+=.1;h.anchor.updateMatrixWorld(true);return {granted:true,center:required.center,reservedRadius:required.radius,isValid:()=>true,release(){released++;}};}});
  assert.equal(moved.start().started,false);assert.match(moved.state.lastReason,/during reservation/);assert.equal(released,1);moved.dispose();
 });
 test('full original fidget, source blends/offset and entire geometry stay inside the reserved footprint',async()=>{
  const h=await harness({shared:true,yaw:.71,position:[2,1.4,-3]}),before=h.rig.root.matrixWorld.toArray(),probes=contactProbes(h.rig);h.rig.root.updateMatrixWorld(true);
  assert.equal(h.player.start().started,true);const required=h.leases.requests[0],worldBox=new THREE.Box3(new THREE.Vector3().fromArray(required.bounds.min),new THREE.Vector3().fromArray(required.bounds.max));
  let minimum=Infinity,maximum=-Infinity,seenExit=false,seenTail=false;
  for(let i=0;i<Math.ceil((h.m.timing.endAt+.2)*120);i++){
   h.player.update(1/120);let low=Infinity;
   h.rig.vertices((v,p,id)=>{assert.ok(worldBox.containsPoint(v),'vertex outside reserved body/weapon AABB');assert.ok(Math.hypot(v.x-required.center[0],v.z-required.center[2])<=required.radius);if(probes.get(p)?.has(id))low=Math.min(low,v.y-1.4);});minimum=Math.min(minimum,low);maximum=Math.max(maximum,low);
   const state=h.player.state;assert.deepEqual(h.rig.root.matrixWorld.toArray(),before);
   if(state.phase==='returning'){seenExit=true;assert.equal(state.reserved,true);if(state.nativeTime===h.m.clips.fidget.duration)seenTail=true;}
  }
  assert.ok(seenExit&&seenTail);assert.ok(minimum>-.012&&maximum<.012);assert.equal(h.player.state.highestNativeTime,h.m.clips.fidget.duration);assert.equal(h.player.state.completed,1);assert.equal(h.player.state.phase,'idle');assert.equal(h.leases.released,1);
  h.player.dispose();assert.equal(h.mixer._actions.length,1);assert.equal(h.idleAction.getEffectiveWeight(),1);h.mixer.stopAllAction();h.mixer.uncacheRoot(h.rig.root);
 });
 test('native exit boundary starts the source idle offset exactly and preserves full fidget tail',async()=>{
  const h=await harness({shared:true});h.player.start();advance(h.player,h.m.transitions.enter.seconds);assert.equal(h.player.state.phase,'fidget');advance(h.player,h.m.timing.exitAt-h.player.state.elapsed);assert.equal(h.player.state.phase,'returning');assert.ok(Math.abs(h.idleAction.time-h.m.transitions.exit.idleNormalizedOffset*h.m.clips.idle.duration)<1e-8);
  advance(h.player,h.m.clips.fidget.duration-h.player.state.elapsed);assert.equal(h.player.state.nativeTime,h.m.clips.fidget.duration);assert.equal(h.player.state.reserved,true);advance(h.player,h.m.timing.endAt-h.player.state.elapsed);assert.equal(h.player.state.phase,'idle');assert.equal(h.leases.released,1);h.player.dispose();h.mixer.stopAllAction();h.mixer.uncacheRoot(h.rig.root);
 });
 test('pause/modal/hidden freeze the same mixer; walking and account switches cancel without conflict',async()=>{
  const h=await harness({shared:true});h.player.start();advance(h.player,1);const before=h.player.state,clock=h.mixer.time,pose=h.rig.nodes.map(n=>n.matrixWorld.toArray());
  h.player.pause();h.player.update(50);assert.deepEqual(h.player.state,{...before,paused:true});assert.equal(h.mixer.time,clock);assert.deepEqual(h.rig.nodes.map(n=>n.matrixWorld.toArray()),pose);
  h.player.resume();h.context.modal=true;h.player.update(1);assert.equal(h.mixer.time,clock);h.context.modal=false;h.context.hidden=true;h.player.update(1);assert.equal(h.mixer.time,clock);h.context.hidden=false;h.player.update(50);assert.ok(Math.abs(h.mixer.time-clock-.1)<1e-8);
  h.context.walking=true;h.player.update(.1);assert.equal(h.player.active,false);assert.equal(h.leases.released,1);assert.equal(h.idleAction.getEffectiveWeight(),0);assert.equal(h.mixer._actions.find(a=>a.getClip().name===h.m.clips.fidget.name).isRunning(),false);
  h.context.walking=false;assert.equal(h.player.start().started,true);h.player.pause();h.context.accountKey='fixture-generation-2';h.player.update(0);assert.equal(h.player.active,false);assert.match(h.player.state.lastReason,/account/);assert.equal(h.leases.released,2);h.player.dispose();h.mixer.stopAllAction();h.mixer.uncacheRoot(h.rig.root);
 });
 test('clearance loss, moved anchors, competing actions and repeated teardown are bounded',async()=>{
  const h=await harness({shared:true});h.player.start();h.leases.valid=false;h.player.update(.02);assert.equal(h.player.active,false);assert.match(h.player.state.lastReason,/clearance/);h.leases.valid=true;
  h.player.start();h.anchor.position.x+=.25;h.anchor.updateMatrixWorld(true);h.player.update(.02);assert.match(h.player.state.lastReason,/placement/);assert.equal(h.anchor.position.x,.25);
  const other=h.mixer.clipAction(new THREE.AnimationClip('caller walk',1,[])).play();assert.equal(h.player.start().started,false);other.stop();
  for(let i=0;i<12;i++){assert.equal(h.player.start().started,true);advance(h.player,.2);h.player.stop();assert.equal(h.mixer._actions.length,3);}
  assert.equal(h.leases.created,h.leases.released);h.player.dispose();h.player.dispose();assert.equal(h.player.start().started,false);assert.equal(h.mixer._actions.length,2);h.mixer.stopAllAction();h.mixer.uncacheRoot(h.rig.root);assert.equal(h.mixer._bindings.length,0);
 });
 test('legacy scale/floor mistakes are rejected and an incoming animation retains sole control',async()=>{
  const h=await harness({shared:true});h.player.dispose();h.rig.root.scale.multiplyScalar(2.35/1.75);h.rig.root.updateMatrixWorld(true);
  const options={mixer:h.mixer,assets:h.assets,idleAction:h.idleAction,eligibility:()=>h.context,reserve:h.reserve,floorY:0};assert.throws(()=>h.api.createHanNativeGesturePlayer(h.rig.root,options),/1.75m/);
  h.api.placeHanNativeGestureRig(h.rig.root);h.anchor.position.y=.1;h.anchor.updateMatrixWorld(true);assert.throws(()=>h.api.createHanNativeGesturePlayer(h.rig.root,options),/floor/);h.anchor.position.y=0;h.anchor.updateMatrixWorld(true);
  const p=h.api.createHanNativeGesturePlayer(h.rig.root,options);p.start();advance(p,.5);const walk=h.mixer.clipAction(new THREE.AnimationClip('caller walk after gesture',1,[])).play();p.update(.01);assert.equal(p.active,false);assert.match(p.state.lastReason,/competing/);assert.equal(h.idleAction.getEffectiveWeight(),0);p.dispose();assert.equal(h.idleAction.getEffectiveWeight(),0);assert.equal(walk.isRunning(),true);walk.stop();h.mixer.stopAllAction();h.mixer.uncacheRoot(h.rig.root);
 });
}
