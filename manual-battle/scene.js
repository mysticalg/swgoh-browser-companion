import * as THREE from 'three';
import { PracticeCharacter } from './character.js';
import { nativePortraitUrl } from './roster-data.js';
const asset = name => new URL(`../assets/${name}`, import.meta.url);
const MODEL_KINDS = new Set(['anakin','ahsoka','b1','droideka','ventress']);
const portrait = nativePortraitUrl;
// No account/application imports. Fetch only the kinds present in the practice snapshot.
export function createManualBattleScene(container, { onTarget=()=>{}, onStatus=()=>{} }={}) {
  const canvas=document.createElement('canvas'); canvas.tabIndex=0;
  canvas.setAttribute('aria-label','3D practice battlefield. Drag to orbit, scroll to zoom; arrow keys orbit, plus/minus zoom, Home resets. Click an opponent to target.');
  canvas.style.cssText='display:block;width:100%;height:360px;touch-action:none;outline-offset:-4px';
  container.style.position='relative';
  const labels=document.createElement('div');labels.style.cssText='position:absolute;inset:0;pointer-events:none;overflow:hidden';
  const renderer=new THREE.WebGLRenderer({canvas,antialias:true});
  renderer.setPixelRatio(Math.min(devicePixelRatio,1.5)); container.append(canvas,labels);
  const scene=new THREE.Scene(); scene.background=new THREE.Color('#b8916e');
  scene.add(new THREE.HemisphereLight('#fff0d6','#584333',2.8));
  const light=new THREE.DirectionalLight('#fff3e0',2.3); light.position.set(-4,8,5); scene.add(light);
  const ground=new THREE.Mesh(new THREE.CircleGeometry(14,48),new THREE.MeshStandardMaterial({color:'#b8794f',roughness:1}));
  ground.rotation.x=-Math.PI/2; ground.position.y=-.02; scene.add(ground);
  const camera=new THREE.PerspectiveCamera(40,1,.1,80);
  const abort=new AbortController(), units=new Map(), resources=new Map(), pending=new Map();
  const motion=matchMedia('(prefers-reduced-motion: reduce)');
  let disposed=false, visible=true, enabled=true, frame=0, last=0, draws=0, snapshot=null, actionSerial=0;
  let transition=null;
  let loadQueue=Promise.resolve();
  let theta=.58, elevation=.46, distance=14, pointer=null, dirty=true;
  const listeners=[];
  function listen(node,type,fn,options) {node.addEventListener(type,fn,options); listeners.push(()=>node.removeEventListener(type,fn,options));}
  function active(){return !disposed && enabled && visible && !document.hidden && container.isConnected && !container.hidden;}
  function schedule(){if(active() && !frame && (!motion.matches || dirty)) frame=requestAnimationFrame(tick);}
  function invalidate(){dirty=true; schedule();}
  function reconcileActivity(){if(!active() || motion.matches){cancelAnimationFrame(frame); frame=0;} last=0; invalidate();}
  function resize(){if(disposed)return; const width=Math.max(1,container.clientWidth); renderer.setSize(width,360,false);camera.aspect=width/360;camera.fov=width<500?60:40;camera.updateProjectionMatrix();invalidate();}
  const resizeObserver=new ResizeObserver(resize); resizeObserver.observe(container);
  const intersection=new IntersectionObserver(entries=>{if(!container.isConnected){dispose();return;}visible=entries[0].isIntersecting;reconcileActivity();}); intersection.observe(container);
  listen(document,'visibilitychange',reconcileActivity); listen(motion,'change',()=>{for(const m of units.values())m.play(m.unit.hp?'idle':'death');reconcileActivity();});
  const mutation=new MutationObserver(records=>{
    if(!container.isConnected)dispose();
    else if(records.some(r=>r.type==='attributes'))reconcileActivity();
  });
  mutation.observe(document.documentElement,{childList:true,subtree:true});
  for(let ancestor=container;ancestor;ancestor=ancestor.parentElement ?? ancestor.getRootNode().host)
    mutation.observe(ancestor,{attributes:true,attributeFilter:['hidden','style','class']});
  async function load(kind) {
    if(resources.has(kind))return resources.get(kind);
    if(pending.has(kind))return pending.get(kind);
    // Serialize heavy model JSON/image decode across rapid snapshot updates.
    const promise=loadQueue.then(async()=>{
      if(disposed)return null;
      const response=await fetch(asset(`${kind}.json`),{signal:abort.signal}); if(!response.ok)throw Error(`${kind}: ${response.status}`);
      const data=await response.json(); if(disposed)return null;
      // Abortable image transfer; ImageBitmap explicitly closed during teardown.
      const imageResponse=await fetch(asset(data.texture),{signal:abort.signal}); if(!imageResponse.ok)throw Error(`${data.texture}: ${imageResponse.status}`);
      const bitmap=await createImageBitmap(await imageResponse.blob(),{imageOrientation:'flipY'});
      if(disposed){bitmap.close();return null;}
      const texture=new THREE.Texture(bitmap);texture.colorSpace=THREE.SRGBColorSpace;texture.needsUpdate=true;
      const resource={data,texture,bitmap};resources.set(kind,resource);return resource;
    });pending.set(kind,promise);loadQueue=promise.catch(()=>{});return promise;
  }
  function fallbackCharacter() {
    const group=new THREE.Group();
    const ring=new THREE.Mesh(new THREE.RingGeometry(.65,.74,24),new THREE.MeshBasicMaterial({color:'#7799bb',side:THREE.DoubleSide}));
    ring.rotation.x=-Math.PI/2;ring.position.y=.025;group.add(ring);
    return {group,ring,mesh:null,role:'idle',name:null,time:0,modelFallback:true,
      play(role){this.role=role;this.time=0;},sample(dt){this.time+=dt;},
      dispose(){group.removeFromParent();ring.geometry.dispose();ring.material.dispose();}};
  }
  const duration=m=>m.data?.clips[m.name]?.duration ?? 0;
  function apply(s) {
    const rows=[...s.allies,...s.enemies]; const ids=new Set(rows.map(u=>u.id));
    for(const [id,m] of units) if(!ids.has(id)){
      if(s.action?.hits.some(h=>h.id===id && h.dead) && !motion.matches){if(!m.retiring){m.unit={...m.unit,hp:0};m.play('death');m.retiring=true;}}
      else {m.label.remove();m.dispose();units.delete(id);}
    }
    for(const side of ['ally','enemy']) rows.filter(u=>u.side===side).forEach((u,i)=>{
      const exact=MODEL_KINDS.has(u.kind),resource=exact?resources.get(u.kind):null;if(exact && !resource)return;
      let m=units.get(u.id);if(!m){m=resource?new PracticeCharacter(resource.data,resource.texture):fallbackCharacter();units.set(u.id,m);scene.add(m.group);
        m.label=document.createElement('span');m.label.setAttribute('aria-hidden','true');m.label.style.cssText='position:absolute;left:0;top:0;font:600 12px var(--game-ui-font, sans-serif);padding:3px 6px;border-radius:5px;background:#152236e8;color:white;white-space:nowrap';labels.append(m.label);
        if(m.modelFallback){
          m.label.style.whiteSpace='normal';m.label.style.maxWidth='155px';
          const url=portrait(u.portrait);if(url){m.portrait=document.createElement('img');m.portrait.src=url;m.portrait.alt='';m.portrait.style.cssText='width:48px;height:48px;object-fit:contain;display:block;margin:auto';m.portrait.onerror=()=>{m.portrait?.remove();m.portrait=null;m.portraitMissing=true;invalidate();};m.label.append(m.portrait);}
          m.caption=document.createElement('span');m.label.append(m.caption);
        }
      }
      const previous=m.unit; m.unit=u;
      const text=`${u.name} | ${u.hp}/${u.maxHp} HP${m.modelFallback?' · exact model missing':''}`;
      if(m.caption)m.caption.textContent=text;else m.label.textContent=text;
      m.label.hidden=!u.hp;
      const count=rows.filter(v=>v.side===side).length;
      m.group.position.set(side==='ally'?-2.7:2.7,0,(i-(count-1)/2)*1.8);
      m.base=m.group.position.clone();
      m.group.rotation.y=side==='ally'?Math.PI/2:-Math.PI/2;
      m.ring.visible=u.hp>0; m.ring.material.color.set(s.actor?.id===u.id?'#ffe26a':s.target===u.id?'#ff604f':side==='ally'?'#55d9ff':'#b93d32');
      m.ring.scale.setScalar(s.target===u.id?1.3:1);
      if(previous?.hp>0 && u.hp===0)m.play('death');
      else if(previous && previous.hp>u.hp)m.play('hit');
      else if(!previous && !u.hp)m.play('death');
    });
    if(s.action && s.action.serial!==actionSerial){
      actionSerial=s.action.serial;
      const actor=units.get(s.action.actor); if(actor?.unit.hp){
        actor.play(s.action.special?'special':'attack');
        const victim=units.get(s.action.target);
        transition=victim && actor.mesh?{actor,from:actor.base.clone(),to:victim.base.clone(),elapsed:0,duration:duration(actor)}:null;
      }
      for(const hit of s.action.hits){const m=units.get(hit.id);if(m && !('healed' in hit))m.play(hit.dead?'death':'hit');}
    }
    if(motion.matches)for(const m of units.values()){m.play(m.unit.hp?'idle':'death');if(!m.unit.hp)m.sample(10);}
    invalidate();
  }
  async function update(s) {
    if(disposed)return;snapshot=s;
    try {
      for(const kind of new Set([...s.allies,...s.enemies].map(u=>u.kind).filter(k=>MODEL_KINDS.has(k))))await load(kind);
      if(disposed || snapshot!==s)return;
      apply(s);onStatus('3D ready · gold ring: acting · red wide ring: target. Missing exact models use labelled portrait markers. HP and actions below.');
    } catch(error){if(!disposed && error.name!=='AbortError'){dispose();onStatus(`3D unavailable: ${error.message}. Use the battle controls below.`);}}
  }
  function draw(dt){
    if(transition && !motion.matches){
      const t=transition;t.elapsed+=dt;const f=Math.min(1,t.elapsed/t.duration);
      // Reconstructed staging only; timing is not a native combat event timeline.
      if(!['b1','droideka'].includes(t.actor.unit.kind)){
        const travel=t.to.clone().sub(t.from);travel.setLength(Math.max(0,travel.length()-1.3));
        t.actor.group.position.copy(t.from).addScaledVector(travel,Math.sin(f*Math.PI));
      }
      if(f===1){t.actor.group.position.copy(t.from);transition=null;}
    }
    for(const [id,m] of units){m.sample(motion.matches?0:dt);if(m.retiring && m.time>=duration(m)){m.label.remove();m.dispose();units.delete(id);}}
    camera.position.set(Math.sin(theta)*Math.cos(elevation)*distance,Math.sin(elevation)*distance,Math.cos(theta)*Math.cos(elevation)*distance);
    camera.lookAt(0,.8,0);camera.updateMatrixWorld();
    for(const m of units.values()){
      const p=m.group.position.clone().add(new THREE.Vector3(0,2.3,0)).project(camera);
      m.label.hidden=!m.unit.hp || Math.abs(p.x)>1 || Math.abs(p.y)>1;
      const width=container.clientWidth;
      if(snapshot?.mode==='owned-practice'){
        const peers=[...units.values()].filter(v=>v.unit.side===m.unit.side&&!v.retiring&&v.unit.hp>0);
        const column=Math.min(195,(width-24)/2),text=`${m.unit.name} · ${m.unit.hp}/${m.unit.maxHp}${m.modelFallback?' · no exact 3D':''}${m.portraitMissing?' · portrait unavailable':''}`;
        if(m.caption)m.caption.textContent=text;else m.label.textContent=text;
        m.label.style.cssText=`position:absolute;left:0;top:0;font:600 11px/1.3 var(--game-ui-font, sans-serif);padding:5px;border-radius:5px;background:#152236ed;color:white;white-space:normal;overflow-wrap:anywhere;width:${column}px;max-width:${column}px;transform:translate(${m.unit.side==='ally'?8:width-column-8}px,${8+peers.indexOf(m)*60}px)`;
        if(m.portrait)m.portrait.style.cssText=`width:32px;height:32px;object-fit:contain;float:left;margin-right:5px;display:${width<700?'none':'block'}`;
        continue;
      }
      if(width<500){
        const peers=[...units.values()].filter(v=>v.unit.side===m.unit.side && !v.retiring);
        const name={anakin:'Anakin',ahsoka:'Ahsoka',b1:'B1',droideka:'Droideka',ventress:'Ventress'}[m.unit.kind] ?? m.unit.name;
        const text=`${name} ${m.unit.hp}/${m.unit.maxHp}${m.modelFallback?' · portrait/text':''}`;if(m.caption)m.caption.textContent=text;else if(m.label.textContent!==text)m.label.textContent=text;
        if(m.portrait)m.portrait.style.display='none';
        m.label.style.fontSize='10px';
        m.label.style.transform=`translate(${m.unit.side==='ally'?6:width/2+3}px,${8+peers.indexOf(m)*23}px)`;
      }else{
        const text=`${m.unit.name} | ${m.unit.hp}/${m.unit.maxHp} HP${m.modelFallback?' · exact model missing':''}`;if(m.caption)m.caption.textContent=text;else if(m.label.textContent!==text)m.label.textContent=text;
        if(m.portrait)m.portrait.style.display='block';
        m.label.style.fontSize='12px';
        m.label.style.transform=`translate(${(p.x*.5+.5)*width}px,${(-p.y*.5+.5)*360}px) translate(-50%,-100%)`;
      }
    }
    renderer.render(scene,camera);draws++;dirty=false;
  }
  function tick(now){frame=0;if(!active())return; if(!last || now-last>=1000/30){draw(last?Math.min(.05,(now-last)/1000):0);last=now;}schedule();}
  function reset(){theta=.58;elevation=.46;distance=14;invalidate();}
  function orbit(dx,dy){theta-=dx*.008;elevation=THREE.MathUtils.clamp(elevation+dy*.006,.15,1.2);invalidate();}
  function zoom(d){distance=THREE.MathUtils.clamp(distance+d,8,22);invalidate();}
  listen(canvas,'pointerdown',e=>{if(e.button!==0)return;pointer={id:e.pointerId,x:e.clientX,y:e.clientY,startX:e.clientX,startY:e.clientY};canvas.setPointerCapture(e.pointerId);});
  listen(canvas,'pointermove',e=>{if(pointer?.id!==e.pointerId)return;orbit(e.clientX-pointer.x,e.clientY-pointer.y);pointer.x=e.clientX;pointer.y=e.clientY;});
  function release(e,select){
    if(pointer?.id!==e.pointerId)return;const p=pointer;pointer=null;
    if(canvas.hasPointerCapture(e.pointerId))canvas.releasePointerCapture(e.pointerId);
    if(!select || Math.hypot(e.clientX-p.startX,e.clientY-p.startY)>5 || snapshot?.phase!=='player')return;
    const rect=canvas.getBoundingClientRect(),ray=new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2((e.clientX-rect.left)/rect.width*2-1,-(e.clientY-rect.top)/rect.height*2+1),camera);
    const candidates=[...units.values()].filter(m=>m.mesh && m.unit.side===(snapshot.targetSide ?? 'enemy') && m.unit.hp>0);
    const hits=ray.intersectObjects(candidates.map(m=>m.mesh),false);if(hits[0])onTarget(candidates.find(m=>m.mesh===hits[0].object).unit.id);
  }
  listen(canvas,'pointerup',e=>release(e,true));listen(canvas,'pointercancel',e=>release(e,false));
  listen(canvas,'lostpointercapture',()=>{pointer=null;});
  listen(canvas,'wheel',e=>{e.preventDefault();zoom(e.deltaY*.01);},{passive:false});
  listen(canvas,'keydown',e=>{
    const actions={ArrowLeft:()=>orbit(-12,0),ArrowRight:()=>orbit(12,0),ArrowUp:()=>orbit(0,-12),ArrowDown:()=>orbit(0,12),'+':()=>zoom(-1),'-':()=>zoom(1),Home:reset};
    if(actions[e.key]){e.preventDefault();e.stopPropagation();actions[e.key]();}
  });
  listen(canvas,'webglcontextlost',e=>{e.preventDefault();enabled=false;reconcileActivity();onStatus('3D context lost. Use the battle controls below or return and restart practice.');});
  function dispose(){
    if(disposed)return;disposed=true;abort.abort();cancelAnimationFrame(frame);frame=0;
    resizeObserver.disconnect();intersection.disconnect();mutation.disconnect();listeners.forEach(remove=>remove());
    if(pointer && canvas.hasPointerCapture(pointer.id))canvas.releasePointerCapture(pointer.id);pointer=null;
    for(const m of units.values())m.dispose();units.clear();
    for(const r of resources.values()){r.texture.dispose();r.bitmap.close();}resources.clear();pending.clear();
    ground.geometry.dispose();ground.material.dispose();scene.clear();renderer.dispose();renderer.forceContextLoss();canvas.remove();labels.remove();transition=null;
  }
  resize();
  return {update,dispose,reset,setVisible(value){enabled=value;reconcileActivity();},
    diagnostics:()=>({disposed,draws,scheduled:!!frame,active:active(),reducedMotion:motion.matches,units:units.size,resources:resources.size,
      roles:[...units.values()].map(m=>({id:m.unit.id,role:m.role,clip:m.name,fallback:!!m.modelFallback})),camera:[theta,elevation,distance],size:[canvas.width,canvas.height]})};
}
