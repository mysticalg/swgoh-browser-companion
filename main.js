import * as THREE from 'three';
import {createBattleCamera} from './battle-camera.js';
import './style.css';
import './roster.css';
import './inbox.css';
import './account-roster.js';
import {Battle,MISSIONS} from './engine.js';
const $=s=>document.querySelector(s),asset=p=>new URL(`./assets/${p}`,import.meta.url).href;
const canvas=$('#scene'),renderer=new THREE.WebGLRenderer({canvas,antialias:true,alpha:false});
renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.setSize(innerWidth,innerHeight);renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;
const scene=new THREE.Scene();scene.background=new THREE.Color('#bf8c68');scene.fog=new THREE.Fog('#bf8c68',19,55);
const camera=new THREE.PerspectiveCamera(innerWidth<750?75:36,innerWidth/innerHeight,.1,120);camera.position.set(10,7,13);camera.lookAt(0,.7,0);
scene.add(new THREE.HemisphereLight('#ffe7c5','#73503b',2.5));const sun=new THREE.DirectionalLight('#ffebd0',3);sun.position.set(-8,14,6);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);Object.assign(sun.shadow.camera,{left:-15,right:15,top:15,bottom:-15,near:1,far:50});sun.shadow.bias=-.0003;scene.add(sun);
const fill=new THREE.DirectionalLight('#9dc5ed',1.2);fill.position.set(5,4,-6);scene.add(fill);
const loader=new THREE.TextureLoader(),textures=new Map(),models=new Map(),units=new Map();
let battle=null,mode='menu',selectedMission=0,targetIndex=0,auto=false,paused=false,busy=false,speed=1,timeline=0,action=null,last=performance.now(),sound=true,ac=null,shake=0;
let progress;try{progress=JSON.parse(localStorage.getItem('swgoh-opening-v1'))||[0,0,0];}catch{progress=[0,0,0];}if(!Array.isArray(progress))progress=[0,0,0];
function tex(name){if(!textures.has(name)){const t=loader.load(asset(name));t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=renderer.capabilities.getMaxAnisotropy();textures.set(name,t);}return textures.get(name);}
const flat=a=>a.flat(),v3=new THREE.Vector3();
function geometry(d,skin=false){const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(flat(d.position),3));if(d.normal.length)g.setAttribute('normal',new THREE.Float32BufferAttribute(flat(d.normal),3));else g.computeVertexNormals();if(d.uv.length)g.setAttribute('uv',new THREE.Float32BufferAttribute(flat(d.uv),2));g.setIndex(d.index);if(skin){g.setAttribute('skinIndex',new THREE.Uint16BufferAttribute(flat(d.skinIndex),4));g.setAttribute('skinWeight',new THREE.Float32BufferAttribute(flat(d.skinWeight),4));}g.computeBoundingSphere();return g;}
function material(d){return new THREE.MeshStandardMaterial({map:tex(d.texture),roughness:.9,metalness:.03,side:THREE.DoubleSide});}
class Character {
  constructor(kind){
    this.kind=kind;this.data=models.get(kind);const d=this.data;
    this.group=new THREE.Group();this.mirror=new THREE.Group();this.mirror.scale.z=-1;this.group.add(this.mirror);
    this.nodes=d.nodes.map(n=>{const b=new THREE.Bone();b.name=n.name;b.position.fromArray(n.position);b.quaternion.fromArray(n.rotation);b.scale.fromArray(n.scale);return b;});
    d.nodes.forEach((n,i)=>{if(n.parent>=0)this.nodes[n.parent].add(this.nodes[i]);else this.mirror.add(this.nodes[i]);});
    this.mesh=new THREE.SkinnedMesh(geometry(d,true),material(d));this.mesh.castShadow=true;this.mesh.receiveShadow=true;this.mesh.frustumCulled=false;
    this.mirror.add(this.mesh);this.mirror.updateMatrixWorld(true);
    const skeleton=new THREE.Skeleton(d.bones.map(i=>this.nodes[i]),d.bindPose.map(m=>new THREE.Matrix4().fromArray(m)));this.mesh.bind(skeleton,new THREE.Matrix4());this.mesh.normalizeSkinWeights();
    this.clips=Object.keys(d.clips);this.idle=this.clips[0];this.play(this.idle);this.group.position.y=.03;this.base=new THREE.Vector3();scene.add(this.group);
    this.ring=new THREE.Mesh(new THREE.RingGeometry(.55,.6,48),new THREE.MeshBasicMaterial({color:'#6bd2ff',transparent:true,opacity:.65,side:THREE.DoubleSide,depthWrite:false}));this.ring.rotation.x=-Math.PI/2;this.ring.position.y=.025;this.group.add(this.ring);
    this.label=document.createElement('div');this.label.className='unitlabel';$('#labels').append(this.label);
    this.animCache=new Map();
  }
  play(name,loop=true){this.clipName=name in this.data.clips?name:this.idle;this.animTime=0;this.loop=loop;}
  sample(dt){
    const c=this.data.clips[this.clipName];if(!c)return;
    this.animTime+=dt;const t=this.loop?this.animTime%c.duration:Math.min(this.animTime,c.duration-.0001);
    let prepared=this.animCache.get(this.clipName);
    if(!prepared){const curves=Array.from({length:c.streamCount},()=>[]);for(const [time,ks] of c.streamed)for(const [i,a,b,cc,v] of ks)if(curves[i])curves[i].push({time,a,b,c:cc,v});prepared=curves;this.animCache.set(this.clipName,prepared);}
    const dense=c.dense,dc=dense.m_CurveCount,frame=Math.max(0,Math.min(dense.m_FrameCount-1,(t-dense.m_BeginTime)*dense.m_SampleRate)),f0=Math.floor(frame),f1=Math.min(f0+1,dense.m_FrameCount-1),mix=frame-f0;
    const value=i=>{if(i<c.streamCount){const ks=prepared[i];if(!ks.length)return 0;let k=ks[0];for(let j=1;j<ks.length&&ks[j].time<=t;j++)k=ks[j];const delta=Math.max(0,t-k.time);return ((k.a*delta+k.b)*delta+k.c)*delta+k.v;}i-=c.streamCount;if(i<dc)return THREE.MathUtils.lerp(dense.m_SampleArray[f0*dc+i],dense.m_SampleArray[f1*dc+i],mix);return c.constant.data[i-dc];};
    for(const b of c.bindings){if(b.node<0)continue;const n=this.nodes[b.node];if(b.attribute===1){n.position.set(value(b.start),value(b.start+1),value(b.start+2));}else if(b.attribute===2){n.quaternion.set(value(b.start),value(b.start+1),value(b.start+2),value(b.start+3)).normalize();}else if(b.attribute===3){n.scale.set(value(b.start),value(b.start+1),value(b.start+2));}}
  }
  dispose(){scene.remove(this.group);this.label.remove();this.mesh.geometry.dispose();this.mesh.material.dispose();this.ring.geometry.dispose();this.ring.material.dispose();}
}
function clearUnits(){for(const u of units.values())u.dispose();units.clear();}
function demo(){clearUnits();[['anakin',1.6,1.1,Math.PI*.85],['ahsoka',3.7,-.5,Math.PI*.9],['b1',-2,-2,0],['droideka',-4.5,-1,0]].forEach(([k,x,z,r],i)=>{const u=new Character(k);u.group.position.set(x,0,z);u.group.rotation.y=r;u.label.hidden=true;u.ring.visible=false;units.set('demo'+i,u);});}
function setupBattleModels(){clearUnits();const positions={ally:[[-3.1,1.5],[-3.4,-1.3]],enemy:[[3.1,-1.9],[3.7,.6],[2.5,2.7]]};
 for(const side of ['ally','enemy'])battle[side==='ally'?'allies':'enemies'].forEach((u,i)=>{if(u.hp<=0)return;const m=new Character(u.kind);m.base.set(...[positions[side][i][0],0,positions[side][i][1]]);m.group.position.copy(m.base);m.group.rotation.y=side==='ally'?Math.PI/2:-Math.PI/2;m.unit=u;m.label.classList.add(side);m.label.innerHTML=`<div class="unitname">${u.name}</div><div class="hp"><i></i></div><div class="tm"><i></i></div>`;m.label.addEventListener('click',()=>{if(side==='enemy'&&mode==='battle'&&!paused){targetIndex=battle.alive('enemy').findIndex(t=>t.id===u.id);updateHud();}});units.set(u.id,m);});
}
function updateMenu(){document.body.classList.add('menu');$('#missions').innerHTML=MISSIONS.map((m,i)=>`<button data-mission="${i}" ${i>0&&!progress[i-1]?'disabled':''} class="${i===selectedMission?'selected':''}"><span class="missionnum">0${i+1}</span><span class="missionname">${m.name}<small>${i>0&&!progress[i-1]?'Complete the previous mission':m.place}</small></span><span class="missionstars">${progress[i]?'★'.repeat(progress[i]):i>0&&!progress[i-1]?'LOCKED':'PLAY'}</span></button>`).join('');$('#missions').querySelectorAll('button').forEach(b=>b.onclick=()=>startMission(Number(b.dataset.mission)));}
function showMenu(){battle=null;mode='menu';action=null;busy=false;paused=false;$('#menu').hidden=false;$('#battlehud').hidden=true;$('#overlay').hidden=true;updateMenu();demo();}
function startMission(i){orbit.reset();if(i>0&&!progress[i-1])return;resumeAudio();selectedMission=i;battle=new Battle(i);mode='battle';paused=false;auto=false;busy=false;action=null;targetIndex=0;document.body.classList.remove('menu');$('#menu').hidden=true;$('#battlehud').hidden=false;$('#overlay').hidden=true;setupBattleModels();log('Select a target, then choose an ability.');nextTurn();}
function nextTurn(){if(!battle||mode!=='battle')return;const oldWave=battle.wave;const actor=battle.next();if(battle.result){finish();return;}if(oldWave!==battle.wave){setupBattleModels();targetIndex=0;log(`Wave ${battle.wave+1}: reinforcements incoming.`);}targetIndex=Math.max(0,Math.min(targetIndex,battle.alive('enemy').length-1));busy=false;updateHud();if(actor.side==='enemy'||auto)timeline=.6;}
function abilityDescription(kind){return kind==='anakin'?['Deft Bladework','Overpowering Assault','Damage all enemies']:['Energetic Slash','Protective Maneuver','Attack + heal your team'];}
function updateHud(){if(!battle)return;const a=battle.actor;$('#location').textContent=MISSIONS[battle.mission].place;$('#missiontitle').textContent=MISSIONS[battle.mission].name;$('#wave').textContent=`WAVE ${Math.min(battle.wave+1,2)} / 2`;$('#auto').textContent=auto?'Auto on':'Auto off';$('#speed').textContent=speed+'×';const t=battle.alive('enemy')[targetIndex];
 if(a){$('#actor').innerHTML=`<img src="${portrait(a.kind)}" alt=""><div><h3>${a.name}</h3><p>${a.side==='ally'?'Your turn':'Enemy turn'} · ${a.hp} / ${a.maxHp} HP</p></div>`;const names=abilityDescription(a.kind);$('#basic').innerHTML=`<img src="${icon(a.kind,false)}" alt=""><span><span class="key">A</span>${names[0]}<small>Basic attack · one target</small></span>`;$('#special').innerHTML=`<img src="${icon(a.kind,true)}" alt=""><span><span class="key">X</span>${names[1]}<small>${a.cooldown?`Ready in ${a.cooldown} turn${a.cooldown===1?'':'s'}`:names[2]}</small></span>`;}
 const can=a?.side==='ally'&&!busy&&!paused;$('#basic').disabled=!can;$('#special').disabled=!can||a?.cooldown>0;$('#prompt').textContent=busy?'Resolving attack…':a?.side==='enemy'?'Separatist turn':t?`Target: ${t.name}`:'';
 for(const [id,m] of units){const u=m.unit;if(!u)continue;m.label.classList.toggle('target',id===t?.id&&u.hp>0);m.label.classList.toggle('active',id===a?.id);m.label.querySelector('.hp i').style.width=(u.hp/u.maxHp*100)+'%';m.label.querySelector('.tm i').style.width=(u.meter/10)+'%';m.ring.visible=u.hp>0;m.ring.material.color.set(id===a?.id?'#f7d27a':u.side==='ally'?'#73cafa':'#d46757');}
}
function portrait(k){return asset('tex.charui_'+({anakin:'anakinknight',ahsoka:'ahsoka',ventress:'ventress',b1:'b1',droideka:'b1'}[k])+'_embedded.png');}
function icon(k,s){return asset(`tex.ability_${k==='ahsoka'?'ahsokatanopadawan':'anakinknight'}_${s?'special01':'basic'}_embedded.png`);}
function log(t){$('#log').textContent=t;}
function choose(delta){if(mode==='menu'){const unlocked=MISSIONS.map((_,i)=>i===0||progress[i-1]>0?i:-1).filter(i=>i>=0);selectedMission=unlocked[(unlocked.indexOf(selectedMission)+delta+unlocked.length)%unlocked.length];updateMenu();return;}if(!battle||busy||paused)return;const n=battle.alive('enemy').length;if(n)targetIndex=(targetIndex+delta+n)%n;updateHud();}
function perform(special=false){if(!battle?.actor||busy||paused||mode!=='battle')return;const a=battle.actor;if(special&&a.cooldown)return;const targets=battle.alive(a.side==='ally'?'enemy':'ally');const t=targets[a.side==='ally'?Math.min(targetIndex,targets.length-1):battle.turn%targets.length];if(!t)return;const actorId=a.id,kind=a.kind;let result;try{result=battle.act(t.id,special);}catch{return;}busy=true;const m=units.get(actorId),victim=units.get(t.id);if(!m||!victim)return;
 const clip=m.clips[special&&m.clips.length>4?2:1];m.play(clip,false);const duration=m.data.clips[m.clipName].duration;
 action={result,actorId,kind,from:m.base.clone(),to:victim.base.clone(),elapsed:0,duration:Math.max(1.1,duration),hit:false};log(`${a.name} uses ${a.side==='ally'?abilityDescription(kind)[special?1:0]:special?'a special attack':'a basic attack'}.`);updateHud();
}
function damageLabel(id,damage){const m=units.get(id);if(!m)return;const p=m.group.position.clone().add(new THREE.Vector3(0,1.6,0)).project(camera);const el=document.createElement('div');el.className='damage';el.textContent=damage;el.style.left=((p.x*.5+.5)*innerWidth)+'px';el.style.top=((-p.y*.5+.5)*innerHeight)+'px';$('#labels').append(el);setTimeout(()=>el.remove(),1100);}
function soundFx(kind,special){if(!sound||!ac)return;const now=ac.currentTime;const osc=ac.createOscillator(),gain=ac.createGain();osc.type=kind==='b1'||kind==='droideka'?'sawtooth':'triangle';osc.frequency.setValueAtTime(special?360:220,now);osc.frequency.exponentialRampToValueAtTime(55,now+.3);gain.gain.setValueAtTime(.065,now);gain.gain.exponentialRampToValueAtTime(.001,now+.35);osc.connect(gain).connect(ac.destination);osc.start();osc.stop(now+.36);}
function resumeAudio(){if(!ac){try{ac=new AudioContext();}catch{}}ac?.resume();}
function tickAction(dt){if(!action)return;const a=action;a.elapsed+=dt;const m=units.get(a.actorId),f=a.elapsed/a.duration;
 if(a.kind!=='b1'&&a.kind!=='droideka'&&m){const lunge=Math.sin(Math.min(1,f*1.25)*Math.PI);const destination=a.to.clone().sub(a.from).normalize().multiplyScalar(a.from.distanceTo(a.to)-1.2);m.group.position.copy(a.from).addScaledVector(destination,Math.max(0,lunge));}
 if(!a.hit&&f>.43){a.hit=true;soundFx(a.kind,a.result.special);shake=.1;for(const hit of a.result.hits){damageLabel(hit.id,hit.damage);const v=units.get(hit.id);if(v){v.play(hit.dead?v.clips.find(k=>/death|dth/.test(k)):v.clips.find(k=>/hit/.test(k)),false);if(hit.dead){v.ring.visible=false;v.label.hidden=true;}}}updateHud();}
 if(f>=1){if(m){m.group.position.copy(m.base);m.play(m.idle);}for(const v of units.values())if(v.unit?.hp>0)v.play(v.idle);action=null;nextTurn();}
}
function finish(){mode='result';busy=false;action=null;const win=battle.result==='victory';if(win){progress[battle.mission]=Math.max(progress[battle.mission]||0,battle.stars());try{localStorage.setItem('swgoh-opening-v1',JSON.stringify(progress));}catch{}}$('#overlay').hidden=false;$('#resulttag').textContent=`MISSION 0${battle.mission+1}`;$('#resulttitle').textContent=win?'Victory':'Defeat';$('#stars').textContent=win?'★'.repeat(battle.stars())+'☆'.repeat(3-battle.stars()):'';$('#resulttext').textContent=win?(battle.mission===2?'All three opening missions cleared. The holotable is yours.':'Mission complete. Your progress is saved on this browser.'):'The Separatists held their ground. Try your special abilities and Ahsoka’s team heal.';$('#continue').textContent=win&&battle.mission<2?'Next mission':'Mission selection';$('#retry').hidden=false;$('#continue').className='primary';}
function togglePause(){if(mode==='result')return;if(mode==='menu')return;paused=!paused;mode=paused?'pause':'battle';$('#overlay').hidden=!paused;if(paused){$('#resulttag').textContent='HOLOTABLE PAUSED';$('#resulttitle').textContent='Take a breath.';$('#stars').textContent='';$('#resulttext').textContent='The battle will wait for you.';$('#continue').textContent='Resume';$('#retry').hidden=false;$('#continue').className='primary';}updateHud();}
function advance(){if(mode==='menu')startMission(selectedMission);else if(mode==='pause')togglePause();else if(mode==='result'){const i=battle.mission;if(battle.result==='victory'&&i<2)startMission(i+1);else showMenu();}else perform(false);}
$('#basic').onclick=()=>{resumeAudio();perform(false);};$('#special').onclick=()=>{resumeAudio();perform(true);};$('#home').onclick=e=>{e.preventDefault();showMenu();};$('#back').onclick=showMenu;$('#continue').onclick=advance;$('#retry').onclick=()=>startMission(battle.mission);$('#pause').onclick=togglePause;$('#auto').onclick=()=>{auto=!auto;if(auto)timeline=.4;updateHud();};$('#speed').onclick=()=>{speed=speed===1?2:1;updateHud();};$('#sound').onclick=()=>{resumeAudio();sound=!sound;$('#sound').textContent=sound?'Sound on':'Sound off';};$('#fullscreen').onclick=()=>{if(document.fullscreenElement)document.exitFullscreen?.();else document.documentElement.requestFullscreen?.();};
addEventListener('keydown',e=>{if($('#accountdialog').open)return;if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown',' ','Enter','Escape','1','2','q','Q'].includes(e.key))e.preventDefault();if(e.repeat)return;resumeAudio();if(e.key==='ArrowLeft'||e.key==='ArrowUp')choose(-1);else if(e.key==='ArrowRight'||e.key==='ArrowDown')choose(1);else if(['Enter',' ','1'].includes(e.key))advance();else if(e.key==='2')perform(true);else if(e.key==='Escape')togglePause();else if(e.key.toLowerCase()==='q'){auto=!auto;timeline=.4;updateHud();}});
const previousButtons=new Map();let axisHeld=false;
function gamepad(){if($('#accountdialog').open)return;const p=Array.from(navigator.getGamepads?.()||[]).find(Boolean);if(!p){$('#pad').textContent='Keyboard / mouse';previousButtons.clear();return;}$('#pad').textContent=p.id.replace(/\(.*$/,'').slice(0,32);const down=i=>p.buttons[i]?.pressed;const edge=i=>down(i)&&!previousButtons.get(i);
 if(edge(0)){resumeAudio();advance();}if(edge(2)){resumeAudio();perform(true);}if(edge(3)&&battle&&mode==='battle'){auto=!auto;timeline=.4;updateHud();}if(edge(9)||edge(1)&&mode==='pause')togglePause();if(edge(4)||edge(14)||edge(12))choose(-1);if(edge(5)||edge(15)||edge(13))choose(1);const ax=Math.abs(p.axes[0]||0)>.55?p.axes[0]:p.axes[1]||0;if(Math.abs(ax)>.55&&!axisHeld)choose(ax>0?1:-1);axisHeld=Math.abs(ax)>.55;p.buttons.forEach((b,i)=>previousButtons.set(i,b.pressed));}
let animationFrame;
const orbit=createBattleCamera(camera,canvas,{active:()=>mode==='battle'&&!$('#accountdialog').open&&$('#overlay').hidden});
$('#resetcamera').onclick=()=>orbit.reset();
function render(now){animationFrame=requestAnimationFrame(render);let dt=Math.min(.05,(now-last)/1000);last=now;step(dt);}
function step(dt){gamepad();const modal=$('#accountdialog').open;const scale=paused||modal?0:dt*(mode==='battle'?speed:1);
 if(mode==='battle'&&!paused&&!modal){if(action)tickAction(scale);else if(battle?.actor&&(battle.actor.side==='enemy'||auto)){timeline-=scale;if(timeline<=0)perform(battle.actor.cooldown===0&&battle.turn%3===0);}}
 for(const m of units.values()){m.sample(scale);if(m.unit){m.label.hidden=m.unit.hp<=0;const p=m.group.position.clone().add(new THREE.Vector3(0,m.kind==='droideka'?1.7:2.25,0)).project(camera);m.label.style.left=((p.x*.5+.5)*innerWidth)+'px';m.label.style.top=((-p.y*.5+.5)*innerHeight)+'px';}}
 if(mode==='menu'){camera.position.lerp(new THREE.Vector3(10,5,12),Math.min(1,dt*3));camera.lookAt(2,.6,0);}else orbit.apply();if(shake>0){shake-=dt;camera.position.x+=(Math.random()-.5)*shake;}renderer.render(scene,camera);
}
function resizeView(){renderer.setSize(innerWidth,innerHeight);camera.aspect=innerWidth/innerHeight;camera.fov=innerWidth<750?75:36;camera.updateProjectionMatrix();}
addEventListener('resize',resizeView);
function disposeView(){orbit.dispose();cancelAnimationFrame(animationFrame);removeEventListener('resize',resizeView);clearUnits();renderer.dispose();}
addEventListener('pagehide',e=>{if(!e.persisted)disposeView();});
window.render_game_to_text=()=>JSON.stringify({mode,paused,target:battle?.alive('enemy')[targetIndex]?.id,camera:orbit.snapshot(),coordinates:'origin at battlefield center; Y up; X/Z ground plane',units:[...units.values()].filter(m=>m.unit).map(m=>({id:m.unit.id,hp:m.unit.hp,side:m.unit.side}))});
window.advanceTime=ms=>{for(let left=Math.max(0,Math.min(ms,10000));left>0;left-=1000/60)step(Math.min(left,1000/60)/1000);};
async function init(){try{const keys=['anakin','ahsoka','b1','droideka','ventress','geo_rock_03_mesh','geo_rock_04_mesh','geo_battleground_02_ground_mesh'];await Promise.all(keys.map(async k=>{const response=await fetch(asset(k+'.json'));if(!response.ok)throw Error(`${k}: ${response.status}`);models.set(k,await response.json());}));
 const groundTex=tex('geo_mountainside_dunes_ground_01_tex.png');groundTex.wrapS=groundTex.wrapT=THREE.RepeatWrapping;groundTex.repeat.set(10,10);const ground=new THREE.Mesh(new THREE.PlaneGeometry(150,150),new THREE.MeshStandardMaterial({map:groundTex,roughness:1}));ground.rotation.x=-Math.PI/2;ground.receiveShadow=true;scene.add(ground);
 for(let i=0;i<16;i++){const d=models.get(i%2?'geo_rock_03_mesh':'geo_rock_04_mesh'),g=geometry(d);g.computeBoundingBox();const size=g.boundingBox.getSize(new THREE.Vector3()),center=g.boundingBox.getCenter(new THREE.Vector3());g.translate(-center.x,-g.boundingBox.min.y,-center.z);g.scale(1/Math.max(size.x,size.y,size.z),1/Math.max(size.x,size.y,size.z),1/Math.max(size.x,size.y,size.z));const rock=new THREE.Mesh(g,material(d));rock.position.set(-25+i*3.3,-.2,-10-i%3*3);rock.scale.setScalar(6+i%4*2);rock.rotation.y=i*1.7;rock.castShadow=true;rock.receiveShadow=true;scene.add(rock);}
 const dustGeo=new THREE.BufferGeometry();const dust=[];for(let i=0;i<160;i++)dust.push((Math.random()-.5)*45,Math.random()*12,(Math.random()-.5)*45);dustGeo.setAttribute('position',new THREE.Float32BufferAttribute(dust,3));scene.add(new THREE.Points(dustGeo,new THREE.PointsMaterial({color:'#ffe4b2',size:.035,transparent:true,opacity:.35})));
 // Complete texture decoding before dismissing the load screen.
 await Promise.all([...textures.values()].map(t=>t.image?.complete?Promise.resolve():new Promise(resolve=>{const timer=setInterval(()=>{if(t.image?.complete){clearInterval(timer);resolve();}},30);setTimeout(()=>{clearInterval(timer);resolve();},10000);})));$('#loading').hidden=true;showMenu();requestAnimationFrame(render);
 }catch(e){console.error(e);$('#loadstatus').textContent=`Unable to load game: ${e.message}. Please reload.`;$('#loading .spinner').hidden=true;}}
window.__game={get battle(){return battle;},get mode(){return mode;},get units(){return units;},get renderer(){return renderer;},get scene(){return scene;},get camera(){return camera;},orbit,dispose:disposeView,startMission,perform,advance,choose,showMenu,get progress(){return progress;}};
init();
