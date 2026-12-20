import test from 'node:test';
import assert from 'node:assert/strict';
import {accountActivities,activityDestinations} from '../cantina-account-activity.js';
import {createModernSourceWander} from '../modern-source-wander.js';
import {selectCohort} from '../cantina-custom-interactions/cohort.js';
import {polygonsSeparated,boxPolygon} from '../modern-source-footprint.js';
test('waypoint hints never bypass the full body turn and furniture sweep',()=>{
 const a={id:'one',accountId:'123456789',confirmedRoster:true,sourceValidated:true,x:0,z:-4,y:0,yaw:0,height:2,speed:1,footprint:{minX:-.2,maxX:.2,minZ:-.2,maxZ:.2},idleClip:'idle',walkClip:'walk'},box=boxPolygon({minX:-1,maxX:1,minZ:-1,maxZ:1});
 const make=findRoute=>createModernSourceWander({actors:[a],sourceClear:p=>polygonsSeparated(p,box),findRoute});
 const w=make(()=>[{x:0,z:-4},{x:-3,z:-4},{x:-3,z:4},{x:0,z:4}]);w.setActivities(new Map([[a.accountId,'coliseum']]),{coliseum:[{x:0,z:4}]});for(let i=0;i<300;i++)w.update(.1);assert(w.getStates()[0].activityArrived);assert.equal(w.getStates()[0].z,4);w.dispose();
 const bad=make(()=>[{x:0,z:-4},{x:0,z:0},{x:0,z:4}]);bad.setActivities(new Map([[a.accountId,'coliseum']]),{coliseum:[{x:0,z:4}]});for(let i=0;i<100;i++)bad.update(.1);assert.equal(bad.getStates()[0].z,-4);assert(!bad.getStates()[0].activityArrived);bad.dispose();
});
test('each parallel account follows its own stage; idle, queued and completed accounts mingle',()=>{
 const status={busy:true,multiRun:{running:true,accounts:[{allyCode:'123456789',current:'Coliseum free battles'},{allyCode:'987654321',current:'Finish challenges'},{allyCode:'111111111',current:'Finished · done'},{allyCode:'222222222',current:'Waiting'}]}};
 assert.deepEqual([...accountActivities(status)],[['123456789','coliseum'],['987654321','challenges']]);assert.equal(accountActivities({...status,busy:false,multiRun:{running:false}}).size,0);
});
test('terminal rows with stage text never keep walking, and independent jobs follow their own account',()=>{
 const done={busy:true,multiRun:{running:true,accounts:[{allyCode:'123456789',current:'Finished · Coliseum battles'},{allyCode:'987654321',current:'Coliseum battles',ok:true},{allyCode:'111111111',current:'Queued · Arena'}]}};assert.equal(accountActivities(done).size,0);
 const separate={busy:true,profile:{allyCode:'123456789'},operationProgress:{current:'Coliseum'},accountRuns:{'987654321':{running:true,path:'smart.complete',accounts:[{allyCode:'987654321',current:'Finish challenges'}]}}};assert.deepEqual([...accountActivities(separate)],[['987654321','challenges']]);separate.accountRuns['987654321'].path='coliseum.run';separate.accountRuns['987654321'].accounts[0].current='Starting';assert.deepEqual([...accountActivities(separate)],[['987654321','coliseum']]);
});
test('destinations use actual table markers and exactly one room coordinate conversion',()=>{
 const d=activityDestinations([{name:'home_holotable_events',worldMatrix:[1,0,0,0,0,1,0,0,0,0,1,0,2,0,5,1]}],p=>({...p,z:-p.z}));assert.equal(d.coliseum.length,48);assert(d.coliseum.every(p=>p.lookX===2&&p.lookZ===-5));assert.equal(d.challenges,undefined);
});
test('activity destinations hold until task changes, then idle wandering resumes without teleporting',()=>{
 const a={id:'one',accountId:'123456789',confirmedRoster:true,sourceValidated:true,x:0,z:0,y:0,yaw:0,height:2,speed:1,footprint:{minX:-.2,maxX:.2,minZ:-.2,maxZ:.2},idleClip:'idle',walkClip:'walk'};
 const w=createModernSourceWander({actors:[a],sourceClear:()=>true,targets:[{x:0,z:6}]});w.setActivities(new Map([[a.accountId,'coliseum']]),{coliseum:[{x:0,z:-4}]});for(let i=0;i<100;i++)w.update(.1);assert.equal(w.getStates()[0].z,-4);assert(w.getStates()[0].activityArrived);for(let i=0;i<200;i++)w.update(.1);assert.equal(w.getStates()[0].z,-4);
 w.setActivities(new Map());assert.equal(w.getStates()[0].z,-4);for(let i=0;i<100;i++)w.update(.1);assert(w.getStates()[0].z>-3);w.dispose();
});
test('optional mobile preference retains exact owned instances and stable choices; default unchanged',()=>{
 const account='123456789',roster=['MACEWINDU','DROID','REY','OTHER','EXTRA'].map((definition,i)=>({definition,instanceId:String(i+1)})),input={ready:true,scope:{accounts:[account]},frames:[{source:'confirmed-snapshot',confirmed:true,profile:{allyCode:account,snapshotRevision:'r1',syncedAt:1,roster,rosterCount:5}}]},characters=Object.fromEntries(roster.map(u=>[u.definition,{type:1}]));
 const selected=selectCohort(input,characters,{seed:'test',preferredDefinitions:['REY','MACEWINDU']});assert(['REY','MACEWINDU'].includes(selected[0].definition));assert(selected.every(h=>roster.some(u=>u.instanceId===h.instanceId&&u.definition===h.definition)));assert.deepEqual(selectCohort(input,characters,{seed:'test',previous:selected,preferredDefinitions:['REY','MACEWINDU']}),selected);
});


test('completed path failures advance beyond the first two activity slots',()=>{
 const actor={id:'one',accountId:'123456789',confirmedRoster:true,sourceValidated:true,x:0,z:-4,y:0,yaw:0,height:2,speed:1,footprint:{minX:-.2,maxX:.2,minZ:-.2,maxZ:.2},idleClip:'idle',walkClip:'walk'},wall=boxPolygon({minX:-1,maxX:1,minZ:-1,maxZ:1}),calls=[];
 const w=createModernSourceWander({actors:[actor],sourceClear:p=>polygonsSeparated(p,wall),findRoute:(from,to)=>{calls.push(to.z);return to.z===6?[{x:0,z:-4},{x:-3,z:-4},{x:-3,z:6},{x:0,z:6}]:null;}});
 w.setActivities(new Map([[actor.accountId,'coliseum']]),{coliseum:[{x:0,z:4,lookX:0,lookZ:4},{x:.2,z:4,lookX:0,lookZ:4},{x:0,z:6,lookX:0,lookZ:4}]});
 for(let i=0;i<500;i++)w.update(.1);
 assert(calls.includes(6),'later reachable table slot must receive a path search');assert(w.getStates()[0].activityArrived);assert.equal(w.getStates()[0].z,6);w.dispose();
});

test('pending route searches retain their current candidate window',()=>{
 const actor={id:'one',accountId:'123456789',confirmedRoster:true,sourceValidated:true,x:0,z:-4,y:0,yaw:0,height:2,speed:1,footprint:{minX:-.2,maxX:.2,minZ:-.2,maxZ:.2},idleClip:'idle',walkClip:'walk'},wall=boxPolygon({minX:-1,maxX:1,minZ:-1,maxZ:1}),calls=[];
 const w=createModernSourceWander({actors:[actor],sourceClear:p=>polygonsSeparated(p,wall),findRoute:(from,to)=>{calls.push(to.z);return undefined;}});
 w.setActivities(new Map([[actor.accountId,'coliseum']]),{coliseum:[{x:0,z:4,lookX:0,lookZ:4},{x:.2,z:4,lookX:0,lookZ:4},{x:0,z:6,lookX:0,lookZ:4}]});for(let i=0;i<100;i++)w.update(.1);
 assert(calls.length>2);assert(calls.every(z=>z===4));assert(!w.getStates()[0].activityArrived);w.dispose();
});

test('idle trips return to the counter, turn toward it and give way to Smart Complete',()=>{
 const actor={id:'one',accountId:'123456789',confirmedRoster:true,sourceValidated:true,x:0,z:0,y:0,yaw:0,height:2,speed:1,footprint:{minX:-.3,maxX:.3,minZ:-.3,maxZ:.3},idleClip:'idle',walkClip:'walk'};
 const bar=[{x:2,z:0,lookX:2,lookZ:-1}],social=[{x:-1,z:-1},{x:-1,z:1}];
 const w=createModernSourceWander({actors:[actor],sourceClear:()=>true,idleAreas:{bar,social},targets:[{x:22,z:12}]});
 const s=w.getStates()[0];let refills=0,last=0;
 for(let i=0;i<1500;i++){w.update(.1);assert(s.x<=2);if(s.idleTrips>last){last=s.idleTrips;if(s.idleIntent==='refill-at-bar')refills++;}if(s.idleIntent==='refill-at-bar'&&s.phase==='idle'&&s.wait>0&&s.wait<5)assert(Math.cos(s.yaw)>.999);}
 assert(refills>=2);w.setActivities(new Map([[actor.accountId,'arena']]),{arena:[{x:4,z:-2}]});for(let i=0;i<120;i++)w.update(.1);
 assert(s.activityArrived);assert.equal(s.x,4);w.dispose();
});
