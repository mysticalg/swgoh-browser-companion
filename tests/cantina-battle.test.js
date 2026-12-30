import {readFileSync} from 'node:fs';
import {Vector3,Group} from 'three';
import {readRig} from '../tools/owned-pose-rig.mjs';
import {compileCombatClips,compileNativeAttackClip,selectCombatBank,bindCombatMotion} from '../cantina-combat-motion.js';
import test from 'node:test';
import assert from 'node:assert/strict';
import {createBrawlCamera} from '../cantina-battle-camera.js';
import {PerspectiveCamera,Object3D,Mesh,BoxGeometry,MeshBasicMaterial} from 'three';
import {createCantinaBattle,advanceBattle,canBattle,LIGHT,DARK} from '../cantina-battle.js';
import {nickname,addressedLine} from '../cantina-custom-interactions/address.js';

const seeded=seed=>()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296);
const lineup=sides=>sides.map((alignment,i)=>({name:String(i),alignment,position:{x:i%4,z:Math.floor(i/4)}}));
const mixed=lineup(Array.from({length:12},(_,index)=>index%2?DARK:LIGHT));
function simulate(entries,random,pace='1',fps=60){
 const game=createCantinaBattle(entries,random),hits=[],strikes=[];
 let seconds=0;
 for(let i=0;i<120*fps&&!game.winner;i++){
  seconds+=1/fps;
  advanceBattle(game,1/fps,pace,e=>{
   assert(e.from.hp);assert.deepEqual([e.from.side,e.to.side].sort(),[LIGHT,DARK]);
   if(e.kind==='strike'){
    assert(e.to.hp);strikes.push([e.from.index,e.to.index,e.at,e.delay,e.refire]);
   }else{
    assert(e.ko);assert.equal(e.to.hp,0);
    hits.push([e.from.index,e.to.index,e.at,seconds]);
   }
  });
 }
 return {game,hits,strikes,seconds};
}

test('The winning side stays standing and bystanders are never targeted',()=>{
 for(const sides of [[2,3],[2,2,2,3,1],[3,1,3,2],[2,3,2,3,3],Array.from({length:32},(_,i)=>1+i%3)]){
  const entries=lineup(sides);
  for(const rand of [()=>0,()=>.999,seeded(42)]){
   const {game,hits,strikes}=simulate(entries,rand);
   assert.equal(game.phase(),'winner');
   assert([LIGHT,DARK].includes(game.winner));
   assert.equal(game.fighters.filter(f=>f.side===1).every(f=>f.hp&&!f.kills),true);
   const alive=game.fighters.filter(f=>f.hp&&f.side!==1);
   assert(alive.length>0);assert(alive.every(f=>f.side===game.winner));
   assert.equal(game.turn,hits.length);assert.equal(hits.length,strikes.length);
   assert.equal(hits.length,game.fighters.filter(f=>!f.hp).length);
   assert.equal(new Set(hits.map(h=>h[1])).size,hits.length);
   assert.deepEqual(game.fighters.map(f=>f.kills).reduce((a,b)=>a+b),hits.length);
   assert.equal(game.step(1),null);
   assert(createCantinaBattle(entries).fighters.every(f=>f.hp===1));
  }
 }
 const small=simulate(lineup([2,2,2,3,1]),()=>0);
 assert.equal(small.game.winner,LIGHT);assert.equal(small.hits.length,1);
 for(const sides of [[],[2],[2,2,1],[1,1],[3,3],[1,3]]){
  assert.equal(canBattle(lineup(sides)),false);
  assert.throws(()=>createCantinaBattle(lineup(sides)),RangeError);
 }
});

test('Repeated lineups vary winners, nearby targets, timing and follow-up fire',()=>{
 const orders=new Set(),winners=new Set(),timings=new Set(),sameOpening=new Set();
 let doubles=0;
 for(let i=1;i<=200;i++){
  const stream=seeded(Math.imul(653143,i)),{game,strikes}=simulate(mixed,stream);
  orders.add(JSON.stringify(strikes.map(s=>s.slice(0,2))));winners.add(game.winner);timings.add(strikes[0][3]);
  if(strikes[0][0]===2)sameOpening.add(strikes[0][1]);
  for(const [i,s] of strikes.entries()){
   if(s[4]){assert.equal(s[0],strikes[i-1][0]);assert(!strikes[i-1][4]);assert(s[3]<.36);doubles++;}
   else assert(s[3]>=.365&&s[3]<=.425);
  }
 }
 assert.equal(winners.size,2);assert(orders.size>185);assert(timings.size>150);assert(sameOpening.size>1);assert(doubles>0);
});

test('Slow-mo surrounds each impact without changing the result or slowing the opening draw',()=>{
 const normal=simulate(mixed,seeded(42),'1'),slow=simulate(mixed,seeded(42),'impact'),quarter=simulate(mixed,seeded(42),'0.25');
 assert.deepEqual(normal.strikes,slow.strikes);assert.deepEqual(normal.strikes,quarter.strikes);
 assert(slow.seconds>normal.seconds*1.4&&slow.seconds<normal.seconds*2.6);
 assert(Math.abs(quarter.seconds-4*normal.seconds)<.08);
 const game=createCantinaBattle(mixed,seeded(42));
 advanceBattle(game,.09,'impact',()=>{});assert(Math.abs(game.time-.09)<1e-6);
 for(const fps of [24,30,120,144]){
  const test=simulate(mixed,seeded(42),'impact',fps);assert.deepEqual(test.strikes,normal.strikes);
  assert(Math.abs(test.seconds-slow.seconds)<.1);
 }
});

test('Cinematic framing keeps both fighters in view, racks focus and leaves the room camera untouched',()=>{
 const room=new PerspectiveCamera(38,2,.1,100);room.position.set(0,1,6);room.lookAt(0,1,0);room.updateMatrixWorld(true);
 const saved=room.matrixWorld.clone(),parent=new Group();
 const actors=[[-1.4,0],[1.4,1],[.1,2.4]].map(([x,z],i)=>{
  const head=new Object3D();head.position.set(x,1.6,z);parent.add(head);
  return {base:new Vector3(x,0,z),parent,row:{head,spot:{y:0}},fighter:{side:i===0?LIGHT:DARK},fall:null,motion:{chest:()=>new Vector3(x,1.2,z)}};
 });
 const effect={a:actors[0],b:actors[1],at:0,delay:.4,impact:null};
 const director=createBrawlCamera({camera:room,obstacles:[{minX:-2,maxX:2,minZ:3,maxZ:5,minY:0,maxY:2.2}]},actors);
 for(const aspect of [2.35,1.78,1,.6]){
  director.reset();
  for(let i=0;i<=24;i++){
   const f=director.frame({effect,t:i/60,dt:1/60,aspect,impact:i/24,turn:1});
   if(!i)assert.equal(f.rack,0);else if(i===24)assert(f.rack>.95);
   assert(f.focus>0&&Number.isFinite(f.focus));
   for(const a of actors.slice(0,2)){
    const p=a.row.head.getWorldPosition(new Vector3()).project(f.camera);
    assert(Math.abs(p.x)<.95&&Math.abs(p.y)<.95&&p.z<1);
   }
  }
 }
 assert(saved.equals(room.matrixWorld));
});

test('Each swing carries the previous camera pose through refires, new angles and victory',()=>{
 const room=new PerspectiveCamera(40,1.8,.1,80);room.position.set(1,2,7);room.lookAt(0,1,0);room.updateMatrixWorld(true);
 const parent=new Group(),actors=[[-2,0],[1.4,1],[1,-4],[-2,-4]].map(([x,z],i)=>{
  const head=new Object3D();head.position.set(x,1.6,z);parent.add(head);
  return {base:new Vector3(x,0,z),parent,row:{head,spot:{y:0}},fighter:{side:i%2?DARK:LIGHT},fall:null,motion:{chest:()=>new Vector3(x,1.2,z)}};
 });
 const director=createBrawlCamera({camera:room},actors);
 let t=0,turn=0,winner=null,effect=null;
 const step=dt=>{t+=dt;return director.frame({effect,t,dt,aspect:1.8,turn,impact:0,winner,fast:false});};
 step(0);
 for(const [a,b] of [[0,1],[0,3],[2,1]]){
  const start=step(0),eye=start.camera.position.clone(),rotation=start.camera.quaternion.clone();
  effect={a:actors[a],b:actors[b],at:t,delay:.39,impact:null};turn++;
  const first=step(0);
  assert.equal(first.blend,0);
  assert(eye.distanceTo(first.camera.position)<1e-6);assert(rotation.angleTo(first.camera.quaternion)<1e-6);
  assert(Math.abs(first.focus-start.focus)<1e-6);
  const middle=step(.16);assert(middle.blend>0&&middle.blend<1);
  if(turn!==2)assert.equal(step(.21).blend,1);
 }
 effect.impact=t;winner=LIGHT;actors[1].fall=actors[3].fall=t;
 step(.54);assert.equal(step(.02).blend,0);assert.equal(step(.8).mode,'victory');
});

test('Barrel follows the target during the draw and returns to its own idle pose',()=>{
 const rig=readRig(readFileSync('assets/cantina/owned-poses-v2/han.glb'));
 const gun=rig.names.get('Right_wpnJNT'),barrel=new Mesh(new BoxGeometry(.36,.03,.03),new MeshBasicMaterial());
 barrel.name='pst_test';barrel.position.x=.18;gun.add(barrel);
 const clips=compileCombatClips(JSON.parse(readFileSync('assets/anakin.json')));
 const motion=bindCombatMotion({anchor:rig.root,head:rig.names.get('headJNT'),entry:{definition:'HANSOLO'}},{},[clips,clips]);
 const start=motion.muzzle(),target=new Vector3(.5,1,-3);
 motion.attack(.36,target);
 const hand=motion.hand();
 assert(motion.muzzle().sub(hand).normalize().dot(target.clone().sub(hand).normalize())>.999);
 motion.restore();assert(start.distanceTo(motion.muzzle())<1e-6);
 barrel.geometry.dispose();barrel.material.dispose();
});

test('Live guest joints attack, take hits, fall and restore without changing parent or position',()=>{
 const clips=['anakin','ventress'].map(name=>compileCombatClips(JSON.parse(readFileSync('assets/'+name+'.json'))));
 for(const [model,definition] of [['macewindu','MACEWINDU'],['han','HANSOLO'],['leia_princess','PRINCESSLEIA'],['reyjakku','REY']]){
  const rig=readRig(readFileSync('assets/cantina/owned-poses-v2/'+model+'.glb'));
  const parent=new Group();parent.add(rig.root);parent.updateMatrixWorld(true);
  const motion=bindCombatMotion({anchor:rig.root,head:rig.names.get('headJNT'),entry:{definition}},{},clips);
  assert(motion.humanoid);
  const initial=motion.hand(),saved=rig.nodes.map(n=>n.matrix.clone());
  assert(motion.attack(.41,new Vector3(0,1,-3)));
  assert(motion.hand().distanceTo(initial)>.05);
  motion.restore();assert(motion.hit(.3,false));motion.restore();assert(motion.hit(.9,true));
  assert(motion.chest().y<1);motion.restore();assert.equal(rig.root.parent,parent);
  for(const [i,n] of rig.nodes.entries())assert(n.matrix.equals(saved[i]),model+' '+n.name);
 }
});

test('Native attack catalogue selects and plays both character-specific Cantina clips',()=>{
 const manifest=JSON.parse(readFileSync('character-models/attack-manifest.json'));
 const key='anakinknight',entry=manifest.models[key];
 const basic=compileNativeAttackClip(JSON.parse(readFileSync('character-models/'+entry.basic.file)));
 const special=compileNativeAttackClip(JSON.parse(readFileSync('character-models/'+entry.special.file)));
 const library={models:new Map([[key,{basic,special}]]),fallback:[compileCombatClips(JSON.parse(readFileSync('assets/anakin.json'))),compileCombatClips(JSON.parse(readFileSync('assets/ventress.json')))]};
 const row={anchor:readRig(readFileSync('character-models/'+entry.modelFile)).root,head:null,entry:{definition:'ANAKINKNIGHT',modelKey:key}};
 const rig=readRig(readFileSync('character-models/'+entry.modelFile));row.anchor=rig.root;row.head=rig.names.get('headJNT');
 const bank=selectCombatBank(row,library);assert.equal(bank.source,'native-with-fallback');assert.equal(bank.basic.name,entry.basic.clip);assert.equal(bank.special.name,entry.special.clip);
 const motion=bindCombatMotion(row,{categories:['affiliation_jedi']},library),target=new Vector3(0,1,-3);
 assert.equal(motion.source,'native-with-fallback');assert.equal(motion.attackNameFor('basic'),entry.basic.clip);assert.equal(motion.attackNameFor('special'),entry.special.clip);
 assert(motion.attack(.41,target,'basic'));motion.restore();assert(motion.attack(.41,target,'special'));motion.restore();
});

test('Dialogue addresses the listener by a familiar name and preserves authored lines',()=>{
 for(const [name,short] of [['Veteran Smuggler Han Solo','Han'],['Darth Vader (Duel\'s End)','Vader'],['Lord Vader','Vader'],['Jedi Master Luke Skywalker','Luke'],['Luke Skywalker (Farmboy)','Luke'],['General Skywalker','Anakin'],['Clone Wars Chewbacca','Chewie'],['CT-7567 "Rex"','Rex'],['The Mandalorian (Beskar Armor)','Mando']])assert.equal(nickname(name),short);
 const turn={kind:'original',voiceMode:'speech',text:'Give me the broken part. I would rather fix something.'};
 assert.equal(addressedLine(turn,'Commander Luke Skywalker'),'Luke, give me the broken part. I would rather fix something.');
 for(const t of [{...turn,text:'Yes, Luke.'},{...turn,kind:'quote'},{...turn,kind:'user-authored'},{...turn,voiceMode:'vocalization-subtitle'}])assert.equal(addressedLine(t,'Commander Luke Skywalker'),t.text);
});
