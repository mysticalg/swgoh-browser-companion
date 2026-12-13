import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createHash} from 'node:crypto';
import * as THREE from 'three';
import {furnitureCollider} from '../cantina-layout.js';
import {createCantinaFloor} from '../cantina-floor.js';
import {createCantinaNavigation} from '../cantina-navigation.js';
import {deriveCantinaHoloboard,holoboardLookTarget,planHoloboardGathering,createHoloboardGathering} from '../cantina-holoboard-gathering.js';

function actualRoom(){
 const bytes=fs.readFileSync(new URL('../assets/cantina/cantina.glb',import.meta.url)),size=bytes.readUInt32LE(12),doc=JSON.parse(bytes.subarray(20,20+size).toString()),bin=bytes.subarray(28+size),root=new THREE.Group(),meshes=[];
 const array=id=>{const a=doc.accessors[id],b=doc.bufferViews[a.bufferView],width=a.componentType===5123?2:4,start=(b.byteOffset||0)+(a.byteOffset||0);if(a.type==='VEC3')return new Float32Array(Array.from({length:a.count*3},(_,i)=>bin.readFloatLE(start+i*4)));return a.componentType===5123?new Uint16Array(Array.from({length:a.count},(_,i)=>bin.readUInt16LE(start+i*width))):new Uint32Array(Array.from({length:a.count},(_,i)=>bin.readUInt32LE(start+i*width)));};
 const nodes=doc.nodes.map(node=>{const object=new THREE.Group();object.name=node.name||'';if(node.matrix)object.applyMatrix4(new THREE.Matrix4().fromArray(node.matrix));if(node.mesh!==undefined)for(const primitive of doc.meshes[node.mesh].primitives){const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.BufferAttribute(array(primitive.attributes.POSITION),3));if(primitive.indices!==undefined)geometry.setIndex(new THREE.BufferAttribute(array(primitive.indices),1));const mesh=new THREE.Mesh(geometry);mesh.name=node.name;object.add(mesh);meshes.push(mesh);}return object;});
 doc.nodes.forEach((node,index)=>(node.children||[]).forEach(id=>nodes[index].add(nodes[id])));for(const id of doc.scenes[doc.scene||0].nodes)root.add(nodes[id]);root.scale.setScalar(.72);root.updateMatrixWorld(true);
 // Exactly main.js's conservative mesh-box centering, not an invented center.
 const box=new THREE.Box3().setFromObject(root),center=box.getCenter(new THREE.Vector3());root.position.set(-center.x,-box.min.y,-center.z);root.updateMatrixWorld(true);
 const observations=meshes.map(mesh=>({name:mesh.name,bounds:new THREE.Box3().setFromObject(mesh)})),floors=meshes.filter(mesh=>mesh.name.includes('cantina_floor_mesh')),floorY=Math.min(...floors.map(mesh=>new THREE.Box3().setFromObject(mesh).max.y))+.04,triangles=[];
 for(const mesh of floors){const p=mesh.geometry.attributes.position,index=mesh.geometry.index;for(let i=0;i<index.count;i+=3)triangles.push([0,1,2].map(j=>new THREE.Vector3().fromBufferAttribute(p,index.getX(i+j)).applyMatrix4(mesh.matrixWorld).toArray()));}
 const floor=createCantinaFloor(triangles),obstacles=observations.filter(m=>furnitureCollider(m.name)&&m.bounds.max.y>=floorY+.12&&m.bounds.min.y<=floorY+2.35).map(m=>({name:m.name,minX:m.bounds.min.x,maxX:m.bounds.max.x,minZ:m.bounds.min.z,maxZ:m.bounds.max.z}));
 return {sha256:createHash('sha256').update(bytes).digest('hex'),observations,obstacles,floorY,board:deriveCantinaHoloboard(observations),navigation:createCantinaNavigation({floorRegions:[{minX:-19,maxX:12,minZ:-14,maxZ:6.5}],obstacles,floorContains:(p,r)=>floor.contains(p,r),cellSize:.65,maxNodes:4096})};
}
const room=actualRoom();
const actor=(accountId,x,z,extra={})=>({id:'account-avatar',role:'account',accountId,modelKey:'verified-'+accountId,confirmedRoster:true,x,z,yaw:0,radius:.55,idleClip:'native-idle',walkClip:{name:'hmn_barpatron_walk',verified:true},contexts:[{verified:true,contactFree:true,pose:'standing',key:'relaxed-standing',clip:'hmn_cantina_standingfidget_lookleft',duration:4.583335876464844}],...extra});
const openNavigation=createCantinaNavigation({floorRegions:[{minX:-30,maxX:30,minZ:-25,maxZ:25}],obstacles:[room.board.bounds],cellSize:.8,maxNodes:6000});
const sampleActors=()=>Array.from({length:7},(_,i)=>{const a=i*Math.PI*2/7;return actor('account-'+i,room.board.center.x+Math.sin(a)*12,room.board.center.z+Math.cos(a)*12,{radius:[.67,.69,.83,.92,1.11,1.28,1.86][i]});});

test('actual central board is derived from its unique native low-table pair and current room transform',()=>{
 assert.equal(room.sha256,'9cc5d81e374259c91515401bceb1407b7a2fb34bb5febea4d5206ba9e559f422');assert.ok(room.board);assert.ok(Math.abs(room.board.center.x+5.77219988)<1e-5);assert.ok(Math.abs(room.board.center.z+4.39878964)<1e-5);assert.ok(Math.abs(room.board.surfaceY-2.78147932)<1e-5);assert.deepEqual(room.board.sources,['holotable_base_low_mesh','holotable_surface_low_mesh']);
 assert.equal(deriveCantinaHoloboard(room.observations.filter(m=>m.name!=='holotable_surface_low_mesh')),null);assert.equal(deriveCantinaHoloboard([...room.observations,room.observations.find(m=>m.name==='holotable_base_low_mesh')]),null);assert.equal(deriveCantinaHoloboard(room.observations.filter(m=>m.name==='tournament_table_top')),null);
});

test('seven varied swept radii receive deterministic separated ring reservations and safe routes around actual central-board geometry',()=>{
 const actors=sampleActors(),result=planHoloboardGathering({board:room.board,navigation:openNavigation,actors}),slots=Object.values(result.slots);assert.equal(slots.length,7);assert.ok(slots.every(s=>s.target),JSON.stringify(slots));
 for(const slot of slots){assert.equal(slot.actorKey,slot.accountId+':account-avatar');assert.ok(distance(slot.target,room.board.center)>=room.board.radius+slot.radius+.54);assert.ok(openNavigation.isWalkable(slot.target,slot.radius));assert.ok(slot.route.length>=2);for(let i=1;i<slot.route.length;i++)assert.ok(openNavigation.isSegmentClear(slot.route[i-1],slot.route[i],slot.radius));assert.equal(slot.target.lookX,room.board.center.x);assert.equal(slot.target.lookZ,room.board.center.z);}
 for(let i=0;i<slots.length;i++)for(let j=i+1;j<slots.length;j++)assert.ok(distance(slots[i].target,slots[j].target)>slots[i].radius+slots[j].radius+.2);
 assert.deepEqual(planHoloboardGathering({board:room.board,navigation:openNavigation,actors:[...actors].reverse()}),result);
 const reused=planHoloboardGathering({board:room.board,navigation:openNavigation,actors,previous:result.slots});for(const actor of actors)assert.deepEqual(reused.slots[actor.accountId].target,result.slots[actor.accountId].target);
});
const distance=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);

test('actual floor and all native furniture admit real clear gathering destinations and no off-floor or table-crossing route',()=>{
 const nav=room.navigation,radius=.55,starts=[];
 for(let i=1;i<=250&&starts.length<7;i++){const p={x:-18+29*((i*.618033988749895)%1),z:-13+17*((i*.414213562373095)%1)};if(nav.isWalkable(p,radius)&&starts.every(q=>distance(q,p)>1.5))starts.push(p);}
 assert.equal(starts.length,7);const actors=starts.map((p,i)=>actor('actual-'+i,p.x,p.z)),plan=planHoloboardGathering({board:room.board,navigation:nav,actors}),slots=Object.values(plan.slots).filter(s=>s.target);
 assert.ok(slots.length>=4,JSON.stringify(plan.slots));for(const slot of slots){assert.ok(nav.isWalkable(slot.target,slot.radius));for(let i=1;i<slot.route.length;i++)assert.ok(nav.isSegmentClear(slot.route[i-1],slot.route[i],slot.radius));}
});

test('standing reservations, duplicate accounts and unsupported rigs never multiply a caption anchor or substitute an actor',()=>{
 const actors=sampleActors(),first=planHoloboardGathering({board:room.board,navigation:openNavigation,actors}),reserved=first.slots['account-0'].reservation;
 const modified=[{...actors[0],walkClip:null},...actors.slice(1),{...actors[1],id:'z-extra',role:'owned-extra'}],plan=planHoloboardGathering({board:room.board,navigation:openNavigation,actors:modified,reservations:[reserved]});assert.equal(Object.keys(plan.slots).length,7);assert.equal(plan.slots['account-0'].reason,'no-verified-walk');assert.equal(plan.slots['account-0'].target,null);
 for(const slot of Object.values(plan.slots).filter(s=>s.target))assert.ok(openNavigation.isWalkable(slot.target,slot.radius,[reserved]));
 const blocked=planHoloboardGathering({board:room.board,navigation:openNavigation,actors:sampleActors(),reservations:[{minX:-30,maxX:30,minZ:-25,maxZ:25}]});assert.ok(Object.values(blocked.slots).every(s=>s.target===null));
});

test('coordinator staggers route commands, consumes actual movement and never adds a third mover including extras',()=>{
 const actors=sampleActors(),runs=Object.fromEntries(actors.map(a=>[a.accountId,'running'])),coordinator=createHoloboardGathering({board:room.board,navigation:openNavigation,maxMoving:99});let peak=0,starts=[];
 for(let frame=0;frame<160;frame++){
  const otherActors=frame<15?[{id:'extra',phase:'walk',x:22,z:20,radius:.5}]:[],commands=coordinator.update(.1,{actors,runs,otherActors});
  for(const actor of actors){const c=commands[actor.accountId];if(c.command==='route'){assert.equal(actor.phase==='walk',false);actor.phase='walk';actor.route=c.route;actor.remaining=12;starts.push(frame);}else if(c.command==='stop'){actor.phase='idle';}if(actor.phase==='walk'&&--actor.remaining<=0){Object.assign(actor,c.target);actor.phase='idle';}}
  const moving=actors.filter(a=>a.phase==='walk').length+otherActors.length;peak=Math.max(peak,moving);assert.ok(moving<=2);
 }
 assert.ok(starts.length>=4);assert.ok(peak<=2);assert.ok(new Set(starts).size===starts.length);coordinator.dispose();assert.deepEqual(Object.keys(coordinator.update(.1,{actors,runs})),[]);
});

test('running/attention/completed/account-switch transitions hold or release exactly the associated representative; hidden frames freeze scheduling',()=>{
 const actors=sampleActors().slice(0,2),runs=Object.fromEntries(actors.map(a=>[a.accountId,'running'])),coordinator=createHoloboardGathering({board:room.board,navigation:openNavigation});let commands=coordinator.update(.1,{actors,runs});assert.equal(commands['account-0'].command,'route');actors[0].phase='walk';
 const elapsed=coordinator.elapsed;commands=coordinator.update(100,{actors,runs,active:false});assert.equal(coordinator.elapsed,elapsed);assert.ok(Object.values(commands).every(c=>c.command===null));
 runs['account-0']='attention';commands=coordinator.update(.1,{actors,runs});assert.equal(commands['account-0'].command,'stop');assert.equal(commands['account-0'].target,null);actors[0].phase='idle';
 runs['account-1']='completed';commands=coordinator.update(.1,{actors,runs});assert.equal(commands['account-1'].command,'release');assert.equal(commands['account-1'].anchorKey,'account-1:account-avatar');
 const replacement=actor('new-account',actors[0].x,actors[0].z);commands=coordinator.update(.1,{actors:[replacement],runs:{'new-account':'running'}});assert.equal(commands['account-0'].reason,'actor-removed');assert.equal(commands['new-account'].anchorKey,'new-account:account-avatar');assert.notEqual(commands['new-account'].actorKey,commands['account-0'].actorKey);
 for(const terminal of ['idle','completed']){const actor=sampleActors()[0],c=createHoloboardGathering({board:room.board,navigation:openNavigation});c.update(.1,{actors:[actor],runs:{'account-0':'attention'}});assert.equal(c.update(.1,{actors:[actor],runs:{'account-0':terminal}})['account-0'].command,'release');assert.equal(c.update(.1,{actors:[actor],runs:{'account-0':terminal}})['account-0'].command,null);}
});

test('a newly moving extra revokes an excess gathering route and lost verified walk support stops the exact actor',()=>{
 const actors=sampleActors().slice(0,2),runs=Object.fromEntries(actors.map(a=>[a.accountId,'running'])),coordinator=createHoloboardGathering({board:room.board,navigation:openNavigation});
 for(let i=0;i<12;i++){const commands=coordinator.update(.1,{actors,runs});for(const a of actors)if(commands[a.accountId].command==='route')a.phase='walk';}
 assert.equal(actors.filter(a=>a.phase==='walk').length,2);
 const commands=coordinator.update(.1,{actors,runs,otherActors:[{phase:'walk',x:22,z:20,radius:.5}]});assert.equal(Object.values(commands).filter(c=>c.command==='stop').length,1);for(const a of actors)if(commands[a.accountId].command==='stop')a.phase='idle';assert.equal(actors.filter(a=>a.phase==='walk').length,1);
 const moving=actors.find(a=>a.phase==='walk');moving.walkClip=null;const stopped=coordinator.update(.1,{actors,runs});assert.equal(stopped[moving.accountId].command,'stop');assert.equal(stopped[moving.accountId].reason,'no-verified-walk');assert.equal(stopped[moving.accountId].target,null);
});

test('runtime route acknowledgement clears refused work and retries only after a bounded cooldown or changed occupancy',()=>{
 const actors=sampleActors().slice(0,1),runs={'account-0':'running'},coordinator=createHoloboardGathering({board:room.board,navigation:openNavigation});let command=coordinator.update(.1,{actors,runs})['account-0'];assert.equal(command.command,'route');assert.equal(coordinator.acknowledgeRoute(command.actorKey,false),true);assert.equal(coordinator.acknowledgeRoute('wrong-account:account-avatar',false),false);
 for(let i=0;i<8;i++){command=coordinator.update(.1,{actors,runs})['account-0'];assert.equal(command.phase,'blocked');assert.notEqual(command.phase,'awaiting-route-consumption');assert.notEqual(command.command,'route');}
 let retried=false;for(let i=0;i<5;i++){command=coordinator.update(.1,{actors,runs})['account-0'];if(command.command==='route'){retried=true;break;}}assert.ok(retried);assert.equal(coordinator.acknowledgeRoute(command.actorKey,true),true);actors[0].phase='turn';assert.equal(coordinator.update(.1,{actors,runs})['account-0'].phase,'approaching');
 const changed=createHoloboardGathering({board:room.board,navigation:openNavigation}),otherActors=[{phase:'idle',x:22,z:20,radius:.5}];actors[0].phase='idle';command=changed.update(.1,{actors,runs,otherActors})['account-0'];changed.acknowledgeRoute(command.actorKey,false);otherActors[0].x-=2;assert.equal(changed.update(.1,{actors,runs,otherActors})['account-0'].command,'route');
 const ignored=createHoloboardGathering({board:room.board,navigation:openNavigation});ignored.update(.1,{actors,runs});let observedTimeout=false;for(let i=0;i<35;i++){command=ignored.update(.1,{actors,runs})['account-0'];observedTimeout||=command.reason==='route-motion-not-observed';}assert.ok(observedTimeout);
});

test('missing board/navigation stays planted and look angles remain optional bounded geometry without native facial claims',()=>{
 const actors=sampleActors(),runs=Object.fromEntries(actors.map(a=>[a.accountId,'running']));for(const options of [{board:null,navigation:openNavigation},{board:room.board,navigation:null}]){const c=createHoloboardGathering(options);const commands=c.update(.1,{actors,runs});assert.ok(Object.values(commands).every(v=>v.command==='hold'&&v.target===null));}
 const look=holoboardLookTarget(room.board,{x:0,z:0,yaw:Math.PI,head:{x:0,y:5,z:0}});assert.ok(Math.abs(look.yawOffset)<=.35&&Math.abs(look.pitch)<=.2);assert.equal(look.nativeAnimation,false);assert.deepEqual(look.target,{x:room.board.center.x,y:room.board.surfaceY,z:room.board.center.z});assert.equal(holoboardLookTarget(null,actors[0]),null);
});

test('gathered actors face the real surface and request only supplied verified contact-free standing fidgets',()=>{
 const initial=sampleActors().slice(0,1),plan=planHoloboardGathering({board:room.board,navigation:openNavigation,actors:initial}),actorAtSlot={...initial[0],...plan.slots['account-0'].target},coordinator=createHoloboardGathering({board:room.board,navigation:openNavigation});let seen=false;
 for(let i=0;i<180;i++){const command=coordinator.update(.1,{actors:[actorAtSlot],runs:{'account-0':'running'}})['account-0'];if(command.phase==='gathered'){assert.ok(Math.abs(command.facingYaw-Math.atan2(actorAtSlot.x-room.board.center.x,actorAtSlot.z-room.board.center.z))<1e-8);if(command.command==='fidget'){seen=true;assert.equal(command.clip,'hmn_cantina_standingfidget_lookleft');}}}
 assert.ok(seen);const invalid={...actorAtSlot,contexts:[{...actorAtSlot.contexts[0],pose:'seated'},{...actorAtSlot.contexts[0],contactFree:false}]},noPose=createHoloboardGathering({board:room.board,navigation:openNavigation});for(let i=0;i<180;i++)assert.notEqual(noPose.update(.1,{actors:[invalid],runs:{'account-0':'running'}})['account-0'].command,'fidget');
});
