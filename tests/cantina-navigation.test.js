import test from 'node:test';
import assert from 'node:assert/strict';
import {createCantinaNavigation,segmentBoxInterval} from '../cantina-navigation.js';
import {createCantinaWander,turnToward,sweptActorClear} from '../cantina-wander.js';
import {readFileSync} from 'node:fs';
import {Box3,Matrix4,Vector3} from 'three';
import {CANTINA_SPOTS,furnitureCollider} from '../cantina-layout.js';
const floor={minX:-8,maxX:8,minZ:-6,maxZ:6},table={minX:-1,maxX:1,minZ:-2,maxZ:2};
const navigation=options=>createCantinaNavigation({floorRegions:[floor],obstacles:[table],...options});
const actor=(id,x,z,extra={})=>({id,accountId:'111222333',modelKey:'model-'+id,confirmedRoster:true,x,z,yaw:0,radius:.4,speed:.8,idleClip:'verified-idle',walkClip:{name:'verified-walk',verified:true},...extra});

test('routes remain on explicit verified floor and clear inflated table/wall bounds',()=>{
 const nav=navigation(),start={x:-5,z:0},end={x:5,z:0};assert.equal(nav.isSegmentClear(start,end,.4),false);const route=nav.findPath(start,end,{radius:.4});assert.ok(route?.length>2);assert.deepEqual(route[0],start);assert.deepEqual(route.at(-1),end);for(let i=1;i<route.length;i++)assert.ok(nav.isSegmentClear(route[i-1],route[i],.4));
 assert.equal(nav.findPath({x:20,z:0},end),null);assert.equal(createCantinaNavigation().available,false);assert.equal(createCantinaNavigation().findPath(start,end),null);
 assert.ok(segmentBoxInterval({x:-4,z:0},{x:4,z:0},table));
});
test('disconnected floor and too-narrow passages do not create diagonal corner shortcuts',()=>{
 const divided=createCantinaNavigation({floorRegions:[{minX:-5,maxX:-.1,minZ:-3,maxZ:3},{minX:.1,maxX:5,minZ:-3,maxZ:3}],obstacles:[]});assert.equal(divided.findPath({x:-3,z:0},{x:3,z:0},{radius:.3}),null);
 const gap=navigation({obstacles:[{minX:-1,maxX:1,minZ:-6,maxZ:-.35},{minX:-1,maxX:1,minZ:.35,maxZ:6}]});assert.equal(gap.findPath({x:-4,z:0},{x:4,z:0},{radius:.4}),null);assert.ok(gap.findPath({x:-4,z:0},{x:4,z:0},{radius:.15}));
});
test('optional native floor raycast rejects nonrectangular floor holes along every route segment',()=>{
 const nav=navigation({obstacles:[],floorContains:p=>!(p.x>-.5&&p.x<.5&&p.z>-2&&p.z<2)});const route=nav.findPath({x:-5,z:0},{x:5,z:0},{radius:.3});assert.ok(route);for(let i=1;i<route.length;i++)assert.ok(nav.isSegmentClear(route[i-1],route[i],.3));
});
test('account-specific actors use deterministic routes and never overlap or walk through furniture',()=>{
 const nav=navigation(),options={navigation:nav,targets:[{x:-5,z:-4},{x:5,z:-4},{x:5,z:4},{x:-5,z:4}],seed:77,pauseMin:.2,pauseMax:.4};const one=createCantinaWander(options),two=createCantinaWander(options),input=[actor('a',-5,-4),actor('b',5,4)];one.setActors(input);two.setActors(input);const start=one.getStates().map(a=>[a.x,a.z]);
 for(let i=0;i<500;i++){one.update(.1);two.update(.1);const states=one.getStates();for(const state of states)assert.ok(nav.isWalkable(state,state.radius));assert.ok(Math.hypot(states[0].x-states[1].x,states[0].z-states[1].z)>states[0].radius+states[1].radius);}
 assert.deepEqual(one.getStates().map(a=>[a.x,a.z,a.phase]),two.getStates().map(a=>[a.x,a.z,a.phase]));assert.notDeepEqual(one.getStates().map(a=>[a.x,a.z]),start);
 one.dispose();assert.equal(one.getStates().length,0);
});
test('missing verified walk clips stay planted, hidden updates freeze and huge deltas cannot teleport',()=>{
 const wander=createCantinaWander({navigation:navigation(),targets:[{x:5,z:4}],pauseMin:0,pauseMax:0});wander.setActors([actor('idle',-5,-4,{walkClip:{name:'unverified',verified:false}}),actor('moving',-5,4)]);for(let i=0;i<70;i++)wander.update(.1);const idle=wander.getStates().find(a=>a.id==='idle');assert.equal(idle.x,-5);assert.equal(idle.z,-4);const before=wander.getStates().map(a=>[a.x,a.z]);wander.update(50,{active:false});assert.deepEqual(wander.getStates().map(a=>[a.x,a.z]),before);wander.update(50);const after=wander.getStates();for(let i=0;i<after.length;i++)assert.ok(Math.hypot(after[i].x-before[i][0],after[i].z-before[i][1])<=.081);
});
test('account switching removes stale actors and never admits unknown roster membership',()=>{
 const wander=createCantinaWander({navigation:navigation(),targets:[]});wander.setActors([actor('unit',-5,-4),actor('unknown',4,4,{confirmedRoster:false})]);assert.equal(wander.getStates().length,1);wander.setActors([actor('unit',4,4,{accountId:'444555666'})]);assert.equal(wander.getStates().length,1);assert.equal(wander.getStates()[0].accountId,'444555666');assert.equal(wander.getStates()[0].x,4);
});
test('standing pairs use only matching verified contextual clips and synchronized windows',()=>{
 const nav=navigation({obstacles:[]}),wander=createCantinaWander({navigation:nav,targets:[],pauseMin:2,pauseMax:2});const context={verified:true,contactFree:true,verifiedRoles:true,role:'speaker',partnerRole:'listener',pairKey:'source-compatible-pose',pose:'standing',clip:'actual-source-clip',duration:2},opposite={...context,role:'listener',partnerRole:'speaker'};wander.setActors([actor('a',-2,0,{contexts:[context]}),actor('b',0,0,{contexts:[opposite]})]);wander.update(.1);const states=wander.getStates();assert.deepEqual(states.map(a=>a.phase),['context','context']);assert.equal(states[0].contextUntil,states[1].contextUntil);assert.equal(states[0].clip,'actual-source-clip');assert.equal(states[0].partner,states[1].key);
 const noSeated=createCantinaWander({navigation:nav,targets:[]});noSeated.setActors([actor('a',-2,0,{contexts:[{...context,pose:'seated'}]}),actor('b',0,0,{contexts:[context]})]);noSeated.update(.1);assert.ok(noSeated.getStates().every(a=>a.phase==='idle'));
 for(let i=0;i<20;i++)wander.update(.1);assert.ok(wander.getStates().every(a=>a.phase==='idle'&&!a.partner&&a.pairCooldown>wander.elapsed));
 for(const invalid of [context,{...opposite,verifiedRoles:false},{...opposite,contactFree:false},{...opposite,duration:0}]){const rejected=createCantinaWander({navigation:nav,targets:[]});rejected.setActors([actor('a',-2,0,{contexts:[context]}),actor('b',0,0,{contexts:[invalid]})]);rejected.update(.1);assert.ok(rejected.getStates().every(a=>a.phase==='idle'));rejected.dispose();}
 const removed=createCantinaWander({navigation:nav,targets:[]});removed.setActors([actor('a',-2,0,{contexts:[context]}),actor('b',0,0,{contexts:[opposite]})]);removed.update(.1);removed.setActors([actor('a',-2,0,{contexts:[context]})]);removed.update(.1);assert.equal(removed.getStates()[0].phase,'idle');assert.equal(removed.getStates()[0].partner,null);
});

test('standing fidgets preserve position, reject contact poses, cap actors and movers, and dispose',()=>{
 const nav=navigation({obstacles:[]}),context={verified:true,contactFree:true,key:'relaxed-standing',pose:'standing',clip:'verified-fidget',duration:2};
 const w=createCantinaWander({navigation:nav,targets:[],maxMoving:20});w.setActors([actor('a',-4,0,{contexts:[context],walkClip:null}),actor('b',0,0,{contexts:[{...context,contactFree:false}],walkClip:null})]);
 let played=false;for(let i=0;i<350;i++){w.update(.1);played||=w.getStates()[0].phase==='context';assert.equal(w.getStates()[1].phase,'idle');assert.equal(w.getStates()[0].x,-4);}assert.ok(played);
 const before=w.elapsed;w.update(2,{active:false});assert.equal(w.elapsed,before);w.dispose();w.setActors([actor('c',0,0)]);w.update(1);assert.deepEqual(w.getStates(),[]);
 const bounded=createCantinaWander({navigation:nav,targets:[{x:6,z:4}],maxMoving:99,pauseMin:0,pauseMax:0});bounded.setActors(Array.from({length:9},(_,i)=>actor(String(i),-6+i*2,-4)));assert.equal(bounded.getStates().length,4);for(let i=0;i<200;i++){bounded.update(.1);assert.ok(bounded.getStates().filter(a=>['walk','turn'].includes(a.phase)).length<=2);}
});
test('account representatives and extras share a bounded actor pool without losing later actors',()=>{
 const nav=navigation({obstacles:[]}),wander=createCantinaWander({navigation:nav,targets:[],maxActors:12});
 const input=Array.from({length:15},(_,i)=>actor(String(i),-6+i,-4));
 wander.setActors(input);assert.equal(wander.getStates().length,12);
 assert.ok(wander.getStates().some(a=>a.id==='11'));
 wander.setActors(input.slice(4,10));assert.equal(wander.getStates().length,6);
 assert.deepEqual(wander.getStates().map(a=>a.id).sort(),['4','5','6','7','8','9']);
 wander.dispose();
});

test('verified selected account appearances remain distinct from owned roster extras',()=>{
 const wander=createCantinaWander({navigation:navigation(),targets:[]});
 wander.setActors([
  actor('selected',-5,-4,{confirmedRoster:false,verifiedAppearance:true,role:'account'}),
  actor('unowned-extra',5,4,{confirmedRoster:false,verifiedAppearance:true,role:'owned-extra'}),
  actor('unverified',5,-4,{confirmedRoster:false,verifiedAppearance:false,role:'account'}),
 ]);
 assert.deepEqual(wander.getStates().map(a=>a.id),['selected']);
 wander.dispose();
});

test('turn smoothing follows the shortest arc and swept collision detects tunnelling',()=>{
 const turned=turnToward(Math.PI-.05,-Math.PI+.05,.03);assert.ok(Math.abs(turned-(Math.PI-.02))<1e-6);assert.equal(sweptActorClear({x:-3,z:0},{x:3,z:0},{x:0,z:0,radius:.4},.4),false);assert.equal(sweptActorClear({x:-3,z:2},{x:3,z:2},{x:0,z:0,radius:.4},.4),true);
});

test('actual extracted room retains a connected safe public-floor route around native furniture',()=>{
 const bytes=readFileSync(new URL('../assets/cantina/cantina.glb',import.meta.url)),jsonSize=bytes.readUInt32LE(12),gltf=JSON.parse(bytes.subarray(20,20+jsonSize).toString()),binary=bytes.subarray(28+jsonSize),meshes=[];
 const positions=index=>{const acc=gltf.accessors[index],view=gltf.bufferViews[acc.bufferView],start=(view.byteOffset||0)+(acc.byteOffset||0),stride=view.byteStride||12;return Array.from({length:acc.count},(_,i)=>new Vector3(binary.readFloatLE(start+i*stride),binary.readFloatLE(start+i*stride+4),binary.readFloatLE(start+i*stride+8)));};
 const indices=index=>{const acc=gltf.accessors[index],view=gltf.bufferViews[acc.bufferView],start=(view.byteOffset||0)+(acc.byteOffset||0),width=acc.componentType===5123?2:4;return Array.from({length:acc.count},(_,i)=>width===2?binary.readUInt16LE(start+i*2):binary.readUInt32LE(start+i*4));};
 const visit=(id,parent)=>{const node=gltf.nodes[id],matrix=parent.clone().multiply(new Matrix4().fromArray(node.matrix||new Matrix4().toArray()));if(node.mesh!==undefined){const tris=[];for(const primitive of gltf.meshes[node.mesh].primitives){const points=positions(primitive.attributes.POSITION).map(p=>p.applyMatrix4(matrix));const ids=indices(primitive.indices);for(let i=0;i<ids.length;i+=3)tris.push([points[ids[i]],points[ids[i+1]],points[ids[i+2]]]);}meshes.push({name:node.name,triangles:tris});}for(const child of node.children||[])visit(child,matrix);};
 for(const id of gltf.scenes[gltf.scene||0].nodes)visit(id,new Matrix4().makeScale(.72,.72,.72));const all=new Box3();for(const mesh of meshes)for(const triangle of mesh.triangles)for(const p of triangle)all.expandByPoint(p);const center=all.getCenter(new Vector3()),shift=new Vector3(-center.x,-all.min.y,-center.z);for(const mesh of meshes){for(const p of new Set(mesh.triangles.flat()))p.add(shift);mesh.bounds=new Box3().setFromPoints(mesh.triangles.flat());}
 const floors=meshes.filter(mesh=>mesh.name.includes('cantina_floor_mesh')).sort((a,b)=>a.bounds.max.y-b.bounds.max.y),floorMesh=floors[0],y=floorMesh.bounds.max.y+.04;assert.ok(floorMesh);const obstacles=meshes.filter(mesh=>furnitureCollider(mesh.name)&&mesh.bounds.max.y>=y+.12&&mesh.bounds.min.y<=y+2.35).map(mesh=>({minX:mesh.bounds.min.x,maxX:mesh.bounds.max.x,minZ:mesh.bounds.min.z,maxZ:mesh.bounds.max.z}));
 const inTriangle=(p,[a,b,c])=>{const cross=(u,v,w)=>(v.x-u.x)*(w.z-u.z)-(v.z-u.z)*(w.x-u.x),aa=cross(a,b,p),bb=cross(b,c,p),cc=cross(c,a,p);return !([aa,bb,cc].some(n=>n<-.0001)&&[aa,bb,cc].some(n=>n>.0001));};
 const contains=(p,radius)=>[p,...Array.from({length:8},(_,i)=>({x:p.x+Math.cos(i*Math.PI/4)*radius,z:p.z+Math.sin(i*Math.PI/4)*radius}))].every(sample=>floorMesh.triangles.some(triangle=>inTriangle(sample,triangle)));
 const nav=createCantinaNavigation({floorRegions:[{minX:-19,maxX:12,minZ:-14,maxZ:6.5}],obstacles,floorContains:contains}),safe=nav.safeTargets(CANTINA_SPOTS,.4);assert.ok(safe.length>=2);let route=null;for(const a of safe){for(const b of safe){if(a===b)continue;route=nav.findPath(a,b,{radius:.4});if(route)break;}if(route)break;}assert.ok(route);for(let i=1;i<route.length;i++)assert.ok(nav.isSegmentClear(route[i-1],route[i],.4));
});
