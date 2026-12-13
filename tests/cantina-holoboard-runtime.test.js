import test from 'node:test';import assert from 'node:assert/strict';
import {createCantinaNavigation} from '../cantina-navigation.js';
import {createCantinaWander} from '../cantina-wander.js';
import {createHoloboardGathering} from '../cantina-holoboard-gathering.js';
const navigation=createCantinaNavigation({floorRegions:[{minX:-10,maxX:10,minZ:-10,maxZ:10}],obstacles:[{minX:-1,maxX:1,minZ:-1,maxZ:1}],cellSize:.5});
const actor=(id,x,z)=>({id:'representative',accountId:id,role:'account',confirmedRoster:true,modelKey:'exact-rig',x,z,radius:.5,speed:1,idleClip:'native-idle',walkClip:{name:'native-walk',verified:true},contexts:[{key:'relaxed-standing',pose:'standing',verified:true,contactFree:true,clip:'native-fidget',duration:3}]});
test('external account routes keep the existing collision and two-mover execution guards',()=>{
 const w=createCantinaWander({navigation,maxActors:4});w.setActors([actor('one',-5,-5),actor('two',5,-5),actor('three',5,5)]);
 const command=(key,route)=>({accountId:key,actorKey:key+':representative',command:'route',phase:'approaching',walkClip:'native-walk',target:route.at(-1),route});
 const accepted=w.applyCommands({one:command('one',[{x:-5,z:-5},{x:-5,z:3}]),two:command('two',[{x:5,z:-5},{x:5,z:3}]),three:command('three',[{x:5,z:5},{x:3,z:5}])});
 assert.equal(Object.values(accepted).filter(Boolean).length,2);assert.equal(w.getStates().filter(a=>a.phase==='turn').length,2);
 for(let i=0;i<120;i++){w.update(.1);for(const a of w.getStates())assert.equal(navigation.isWalkable(a,a.radius),true);}
 const state=w.getStates()[0];w.applyCommands({one:{accountId:'one',actorKey:state.key,command:'hold',phase:'gathered',facingYaw:1}});const position=[state.x,state.z];for(let i=0;i<100;i++)w.update(.1);assert.deepEqual([state.x,state.z],position);
 w.applyCommands({one:{accountId:'one',actorKey:state.key,command:'fidget',phase:'gathered',clip:'invented-clip'}});assert.notEqual(state.clip,'invented-clip');
 w.applyCommands({one:{accountId:'one',actorKey:state.key,command:'fidget',phase:'gathered',clip:'native-fidget'}});assert.equal(state.clip,'native-fidget');
 w.applyCommands({one:{accountId:'one',actorKey:state.key,command:'release'}});assert.equal(state.externalControlled,false);
});
test('a route crossing table geometry or another account identity is rejected',()=>{
 const w=createCantinaWander({navigation});w.setActors([actor('one',-4,0)]);const key='one:representative';
 assert.equal(w.applyCommands({one:{accountId:'one',actorKey:key,command:'route',walkClip:'native-walk',route:[{x:-4,z:0},{x:4,z:0}],target:{x:4,z:0}}})[key],false);
 w.applyCommands({one:{accountId:'another',actorKey:key,command:'hold'}});assert.notEqual(w.getStates()[0].accountId,'another');
});
test('gathering coordinator and real wander execution reach two distinct ring slots without exceeding mover cap',()=>{
 const board={verifiedGeometry:true,center:{x:0,y:1,z:0},surfaceY:1,bounds:{minX:-1,maxX:1,minZ:-1,maxZ:1},radius:Math.SQRT2};
 const definitions=[actor('one',-5,-4),actor('two',5,-4)],w=createCantinaWander({navigation,maxActors:4}),g=createHoloboardGathering({board,navigation});w.setActors(definitions);
 let commands={},max=0;
 for(let i=0;i<600;i++){
  const states=w.getStates(),rows=states.map(s=>({...definitions.find(a=>a.accountId===s.accountId),...s,walkClip:definitions.find(a=>a.accountId===s.accountId).walkClip}));commands=g.update(.1,{actors:rows,runs:{one:'running',two:'running'}});
  for(const [key,accepted] of Object.entries(w.applyCommands(commands)))g.acknowledgeRoute?.(key,accepted);
  w.update(.1);max=Math.max(max,w.getStates().filter(a=>['walk','turn'].includes(a.phase)).length);
 }
 assert.ok(max<=2);assert.equal(Object.values(commands).filter(c=>c.phase==='gathered').length,2);
 const [a,b]=w.getStates();assert.ok(Math.hypot(a.x-b.x,a.z-b.z)>a.radius+b.radius+.2);for(const state of [a,b])assert.equal(navigation.isWalkable(state,state.radius),true);
});
