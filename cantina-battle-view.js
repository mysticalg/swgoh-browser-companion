import {loadCombatMotion,bindCombatMotion} from './cantina-combat-motion.js';
import * as T from 'three';
import {nickname} from './cantina-custom-interactions/address.js';
import {createCantinaBattle,canBattle,advanceBattle,sideName,LIGHT,DARK} from './cantina-battle.js';
import {createBrawlCamera} from './cantina-battle-camera.js';
import {createBattleLens} from './cantina-battle-focus.js';
import './cantina-battle.css';

const colors={1:'#ffca6a',2:'#50dcff',3:'#ff625c'};
const up=new T.Vector3(0,1,0);
export function mountCantinaBattle({document,renderer,room,rows,units,unlock,context,volume,enabled,onStart,onStop}){
 const actions=document.querySelector('.cantina-actions');
 if(!actions)return null;
 const el=(parent,tag,cls,text='')=>{const e=document.createElement(tag);e.className=cls;e.textContent=text;parent.append(e);return e;};
 const toolbar=el(actions.parentElement,'div','cantina-toolbar');
 const button=el(toolbar,'button','cantina-fight','Cantina Battle!');button.type='button';
 const hud=el(document.body,'section','cantina-fight-hud');hud.hidden=true;hud.setAttribute('aria-label','Cantina Battle');
 const score=el(hud,'div','fight-score'),light=el(score,'span','light'),title=el(score,'strong',''),dark=el(score,'span','dark');
 const feed=el(hud,'div','fight-feed');feed.setAttribute('role','status');
 const controls=el(hud,'div','fight-controls');
 const speed=el(controls,'select','fight-speed');speed.setAttribute('aria-label','Battle speed');
 for(const [value,label] of [['impact','Slow-mo impacts'],['0.25','¼× slow motion'],['0.5','½× slow motion'],['1','1× normal'],['2','2× fast'],['4','4× fast']]){
  el(speed,'option','',label).value=value;
 }
 const cinematic=el(controls,'button','fight-cinematic','Cinematic camera');
 const again=el(controls,'button','fight-again','Fight again'),exit=el(controls,'button','','Return to Cantina');
 const reduced=matchMedia('(prefers-reduced-motion: reduce)');
 let useCamera=!reduced.matches,game=null,stage=null,world=null,loading=false,disposed=false,actors=[],owned=[];
 let shot,flash,sparks=[],effect=null,impact=null,last=null,director=null,lens=null,framing=null;
 function cameraMode(){
  cinematic.setAttribute('aria-pressed',String(useCamera));
  cinematic.title=useCamera?'Switch to your free camera':'Follow the fight and focus on impacts';
  hud.classList.toggle('is-cinematic',useCamera);
  world?.setCinematic?.(useCamera);
  director?.reset();framing=null;
 }
 cinematic.onclick=()=>{useCamera=!useCamera;cameraMode();};
 const unit=row=>units[row.entry.definition]||{name:row.handle.displayName||row.entry.definition};
 function refresh(){
  const guests=rows(),valid=canBattle(guests.map(unit));
  button.disabled=loading||!valid;
  button.title=valid?'Local Light Side vs Dark Side brawl':'Show at least one Light Side and one Dark Side guest';
  if(!loading)button.textContent='Cantina Battle!';
 }
 function tone(frequency,end,length,level){
  const ctx=context();if(!enabled()||!ctx||ctx.state!=='running')return;
  const osc=ctx.createOscillator(),gain=ctx.createGain(),now=ctx.currentTime;
  osc.type='triangle';osc.frequency.setValueAtTime(frequency,now);osc.frequency.exponentialRampToValueAtTime(end,now+length);
  gain.gain.setValueAtTime(level*volume(),now);gain.gain.exponentialRampToValueAtTime(.0001,now+length);
  osc.connect(gain);gain.connect(ctx.destination);osc.onended=()=>{osc.disconnect();gain.disconnect();};osc.start();osc.stop(now+length);
 }
 function mesh(geometry,color,opacity=1){
  const material=new T.MeshBasicMaterial({color,transparent:opacity<1,opacity,depthWrite:opacity===1});
  const m=new T.Mesh(geometry,material);owned.push(geometry,material);stage.add(m);return m;
 }
 function scoreBoard(){
  const count=side=>game.fighters.filter(f=>f.hp&&f.side===side).length;
  light.textContent='LIGHT  '+count(LIGHT);dark.textContent=count(DARK)+'  DARK';
  title.textContent=game.winner?sideName(game.winner).toUpperCase()+' WINS':'CANTINA BATTLE';
  score.style.setProperty('--winner',colors[game.winner]||'#ffda8d');
 }
 let generation=0;
 async function start(event){
  if(game||loading||disposed||!canBattle(rows().map(unit)))return;
  void Promise.resolve(unlock(event)).catch(()=>{});
  const ticket=++generation;loading=true;button.textContent='Preparing…';refresh();
  const guests=rows(),entries=guests.map(unit);
  if(!canBattle(entries)){loading=false;refresh();return;}
  let bank;
  try{bank=await loadCombatMotion(guests.map(row=>row.entry?.modelKey));}
  catch{if(ticket===generation){loading=false;refresh();button.textContent='Retry Cantina Battle';}return;}
  if(disposed||ticket!==generation)return;
  loading=false;refresh();
  if(!canBattle(entries))return;
  world=room();if(!world?.scene||!world.camera)return;
  onStart();
  const motions=guests.map((row,i)=>bindCombatMotion(row,entries[i],bank));
  game=createCantinaBattle(entries.map((entry,i)=>({...entry,melee:motions[i].melee,position:guests[i].anchor.position.clone()})));
  stage=new T.Group();stage.name='Cantina combat effects';world.scene.add(stage);
  actors=guests.map((row,i)=>{
   const f=game.fighters[i],anchor=row.anchor;
   row.gesture?.restoreIdlePose();row.motion?.restoreIdlePose?.();
   const resumeWalk=row.motion?.motionState?.active==='walk';
   if(resumeWalk)row.motion.play(row.motionBinding.idleClip,.18);
   anchor.updateWorldMatrix(true,true);
   const motion=motions[i],rotation=anchor.rotation.clone();
   const label=el(hud,'div','fight-unit');label.style.setProperty('--side',colors[f.side]);
   const short=nickname(f.name);
   el(label,'span','',short&&entries.filter(e=>nickname(e.name)===short).length===1?short:f.name);
   const mark=el(label,'i','fight-mark');
   const pop=el(hud,'b','fight-damage');pop.hidden=label.hidden=true;
   return {row,anchor,parent:anchor.parent,base:anchor.position.clone(),rotation,visible:anchor.visible,
    fighter:f,resumeWalk,motion,label,mark,pop,alert:null,reacted:false,yaw:rotation.y,goal:rotation.y,
    hit:-10,attack:-10,delay:0,fall:null,target:null,lunge:0,refire:false};
  });
  shot=mesh(new T.CylinderGeometry(.025,.041,1,8),0xffffff);
  flash=mesh(new T.IcosahedronGeometry(1,1),0xffce87,.85);
  flash.material.blending=T.AdditiveBlending;
  shot.visible=flash.visible=false;
  sparks=Array.from({length:12},(_,i)=>{
   const part=mesh(new T.BoxGeometry(.014,.012,.09),i%3?0xffb04b:0xfff6c8,.9);
   part.visible=false;part.material.blending=T.AdditiveBlending;
   const dir=new T.Vector3(Math.cos(i*2.4),.15+Math.sin(i*3.8),Math.sin(i*2.4)).normalize();
   part.quaternion.setFromUnitVectors(new T.Vector3(0,0,1),dir);
   return {part,dir};
  });
  director=createBrawlCamera(world,actors);cameraMode();
  last=null;effect=null;impact=null;hud.hidden=false;again.hidden=true;document.body.classList.add('cantina-fighting');
  feed.textContent='Light Side vs Dark Side';scoreBoard();exit.focus();
 }
 function aim(a,b){a.goal=Math.atan2(a.base.x-b.base.x,a.base.z-b.base.z)+(a.row.handle.facingYaw||0);}
 function reach(a,b){
  if(!a.motion.melee||!world.clear)return 0;
  const dir=b.base.clone().sub(a.base);dir.y=0;
  let distance=Math.min(1.65,dir.length()-1.06);dir.normalize();
  for(;distance>.1;distance-=.2){
   const end=a.base.clone().addScaledVector(dir,distance);
   if(!world.clear(a.base,end,a.row.height))continue;
   if(actors.some(c=>c!==a&&c!==b&&c.fall===null&&
    new T.Line3(a.base,end).closestPointToPoint(c.base,true,new T.Vector3()).distanceTo(c.base)<.98))continue;
   return distance;
  }
  return 0;
 }
 function process(e){
  const a=actors[e.from.index],b=actors[e.to.index];
  if(e.kind==='strike'){
   aim(a,b);a.attack=e.at;a.target=b;a.lunge=reach(a,b);a.delay=e.delay;a.refire=e.refire;
   a.attackRole=e.role||'basic';
   a.alert=null;a.reacted=true;
   b.alert={at:e.at+.06+Math.random()*.06,source:a};b.reacted=true;
   effect={a,b,at:e.at,delay:e.delay,impact:null,origin:null,role:a.attackRole};
   shot.material.color.set(colors[e.from.side]);
   feed.textContent=e.from.name+'  ›  '+e.to.name;
  }else{
   effect.impact=e.at;impact={at:e.at,point:b.motion.chest()};b.hit=e.at;b.pop.textContent='KO';
   const crowd=actors.filter(c=>!c.reacted&&c.fall===null&&c!==a&&c!==b)
    .sort((c,d)=>c.base.distanceTo(b.base)-d.base.distanceTo(b.base));
   for(const [i,c] of crowd.slice(0,2).entries()){
    c.alert={at:e.at+.04+i*.14+Math.random()*.04,source:b};c.reacted=true;
   }
   b.fall=e.at;feed.textContent=e.from.name+' defeated '+e.to.name;
   tone(175,42,.26,.17);scoreBoard();
   if(game.winner){
    const count=game.fighters.filter(f=>f.side===game.winner&&f.hp).length;
    feed.textContent=sideName(game.winner)+' wins · '+count+' still standing';
    again.hidden=false;tone(392,784,.65,.14);
   }
  }
 }
 function restore(a){
  a.motion.restore();a.anchor.position.copy(a.base);a.anchor.rotation.copy(a.rotation);
  a.anchor.updateMatrixWorld(true);
 }
 function animate(a,t,dt){
  const {anchor,base,motion}=a;
  const reaction=a.alert?t-a.alert.at:-1;
  if(reaction>=0&&a.fall===null)aim(a,a.alert.source);
  const diff=Math.atan2(Math.sin(a.goal-a.yaw),Math.cos(a.goal-a.yaw));
  a.yaw+=T.MathUtils.clamp(diff,-dt*15,dt*15);anchor.rotation.y=a.yaw;
  const attack=t-a.attack,hit=t-a.hit,dead=a.fall!==null;
  anchor.visible=!dead||hit<.68;
  anchor.updateMatrixWorld(true);
  if(!anchor.visible||reduced.matches)return;
  if(a.target&&attack<a.delay+.31&&a.attack>a.hit){
   // Match the swing to this strike's randomized contact time.
   const progress=attack<a.delay?
    T.MathUtils.lerp(a.refire ? .28 : 0,.49,T.MathUtils.smoothstep(attack,0,a.delay)):
    T.MathUtils.lerp(.49,1,(attack-a.delay)/.31);
   const advance=T.MathUtils.smoothstep(progress,0,.41)*(1-T.MathUtils.smoothstep(progress,.57,1));
   const direction=a.target.base.clone().sub(base);direction.y=0;
   anchor.position.addScaledVector(direction.normalize(),a.lunge*advance);
   anchor.updateMatrixWorld(true);
   if(!motion.attack(progress,a.target.motion.chest(),a.attackRole||'basic'))anchor.rotation.x-=.22*Math.sin(Math.PI*progress);
  }else if(dead&&hit<.68){
   const progress=hit/.68;
   if(!motion.hit(progress,true))anchor.rotation.x+=progress*1.48;
  }else if(reaction>=0&&reaction<.35){
   if(!motion.react(reaction/.35))anchor.rotation.x+=Math.sin(Math.PI*reaction/.35)*.1;
  }
  anchor.updateMatrixWorld(true);
 }
 function effects(t){
  if(!effect)return;
  const {a,b,at,delay}=effect,age=t-at,melee=a.motion.melee;
  const begin=delay*(melee ? .74 : .63);
  if(age>=begin&&!effect.origin){
   effect.origin=a.motion.muzzle();
   // Very long rifles can extend beyond a point-blank opponent.
   const hand=a.motion.hand(),target=b.motion.chest();
   if(hand.distanceTo(effect.origin)>hand.distanceTo(target))effect.origin.lerpVectors(hand,target,.85);
   tone(melee?330:810,melee?90:140,.18,.1);
  }
  shot.visible=age>=begin&&effect.impact===null;
  if(shot.visible){
   const start=effect.origin,end=b.motion.chest(),dir=end.clone().sub(start),len=dir.length();
   const k=T.MathUtils.clamp((age-begin)/(delay-begin),0,1);
   shot.position.lerpVectors(start,end,k);shot.scale.y=Math.min(melee ? .50 : .67,len*.37)*(1-Math.abs(k-.5)*.78);
   shot.quaternion.setFromUnitVectors(up,dir.normalize());
  }
  if(!impact)return;
  const since=t-impact.at;
  flash.visible=since<.16&&!reduced.matches;
  if(flash.visible){
   flash.position.copy(impact.point);flash.scale.setScalar(.08+since*1.1);flash.material.opacity=.76*(1-since/.16);
  }
  for(const [i,{part,dir}] of sparks.entries()){
   part.visible=since<.26&&!reduced.matches;
   if(!part.visible)continue;
   part.position.copy(impact.point).addScaledVector(dir,since*(1.25+i%4*.4));
   part.position.y-=3*since*since;part.material.opacity=1-since/.26;
  }
 }
 function render(now){
  if(!game)return false;
  if(!actors.every(a=>a.anchor.parent===a.parent)){stop();return false;}
  const frame=last===null?0:Math.min(.1,Math.max(0,(now-last)/1000)),prior=game.time;last=now;
  for(const a of actors)restore(a);
  advanceBattle(game,frame,speed.value,process);
  const t=game.time,dt=t-prior;
  world.advance?.(dt);
  for(const a of actors)animate(a,t,dt);
  effects(t);
  const {scene}=world,canvas=renderer.domElement,width=canvas.clientWidth||1,height=canvas.clientHeight||1;
  framing=useCamera?director.frame({effect,t,dt,aspect:width/height,turn:game.turn,impact:game.impact,winner:game.winner,fast:Number(speed.value)>1}):null;
  const camera=framing?.camera||world.camera;
  camera.updateWorldMatrix(true,false);
  const boxes=[];
  // Keep cinematic shots clean, and prioritize the active pair in free view.
  const priority=a=>a===effect?.a||a===effect?.b?0:1;
  for(const a of [...actors].sort((a,b)=>priority(a)-priority(b))){
   const f=a.fighter,hit=t-a.hit;
   a.label.hidden=a.pop.hidden=true;
   if(f.side===1||useCamera&&(!game.winner||t-effect.impact<.55))continue;
   const point=a.row.head.getWorldPosition(new T.Vector3());point.y+=.22;point.project(camera);
   const x=(point.x+1)*width*.5,y=(1-point.y)*height*.5;
   if(point.z>1||point.z< -1||x<0||x>width||y>height||y<0)continue;
   a.pop.hidden=useCamera||hit>.63;
   if(!a.pop.hidden)a.pop.style.transform='translate('+x+'px,'+(y+32-hit*60)+'px) translateX(-50%)';
   a.mark.hidden=game.winner!==f.side&&a!==effect?.a&&a!==effect?.b;
   if(!f.hp)continue;
   const left=T.MathUtils.clamp(x,65,width-65),top=T.MathUtils.clamp(y,94,height-100);
   const slot=[top,top-35,top+35].find(p=>p>=86&&p<=height-92&&boxes.every(b=>Math.abs(b.y-p)>32||Math.abs(b.x-left)>130));
   if(slot===undefined)continue;
   boxes.push({x:left,y:slot});a.label.hidden=false;
   a.label.style.transform='translate('+left+'px,'+slot+'px) translate(-50%,-100%)';
  }
  if(framing){lens??=createBattleLens(renderer);lens.render(scene,framing);}
  else renderer.render(scene,camera);
  return true;
 }
 function stop(){
  generation++;
  if(loading){loading=false;refresh();}
  if(!game)return;
  for(const a of actors){
   if(a.anchor.parent===a.parent){
    restore(a);a.anchor.visible=a.visible;
    if(a.resumeWalk)a.row.motion.play(a.row.motionBinding.walkClip,.18);
   }
   a.label.remove();a.pop.remove();
  }
  stage.removeFromParent();for(const item of owned)item.dispose();
  world.setCinematic?.(false);lens?.dispose();lens=director=framing=null;
  game=stage=world=effect=impact=shot=flash=null;actors=[];owned=[];sparks=[];hud.hidden=true;
  document.body.classList.remove('cantina-fighting');onStop();refresh();if(!disposed)button.focus();
 }
 function cameraPosition(){return (framing?.camera||world.camera).getWorldPosition(new T.Vector3()).toArray();}
 function escape(e){if((game||loading)&&e.key==='Escape'){e.preventDefault();stop();}}
 button.onclick=start;exit.onclick=stop;again.onclick=e=>{stop();start(e);};
 document.addEventListener('keydown',escape);refresh();
 return {render,stop,refresh,get active(){return Boolean(game);},
  state:()=>game&&({phase:game.phase(),remaining:game.fighters.filter(f=>f.hp&&f.side!==1).length,
   winner:game.winner?sideName(game.winner):null,turn:game.turn,reacted:actors.filter(a=>a.reacted).length,
   time:game.time,speed:speed.value,impact:game.impact,attack:effect?.a.motion.attackNameFor?.(effect.role)||effect?.a.motion.attackName,
   attackRole:effect?.role,
   cameraMode:framing?.mode??'free',swing:framing?.blend,cameraPosition:cameraPosition(),focus:framing?.focus,rack:framing?.rack,
   attacks:actors.map(a=>a.motion.attackName),scene:world.scene.uuid,camera:(framing?.camera||world.camera).uuid}),
  dispose(){disposed=true;stop();document.removeEventListener('keydown',escape);hud.remove();toolbar.remove();}};
}
