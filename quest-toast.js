import {createQuestToastQueue,confirmedQuestFrames} from './quest-toast-state.js';
import {privateText} from './privacy-mode.js';
import manifest from './assets/quest-toast-native/manifest.json';
import prefab from './assets/quest-toast-native/prefab.json';
import animation from './assets/quest-toast-native/animation-curves.json';
import soundCues from './assets/quest-toast-native/sound-cues.json';
import {compileNativeToastPresentation,createNativeToastNode,renderNativeToast} from './quest-toast-native-presentation.js';

const native=compileNativeToastPresentation({manifest,prefab,animation,soundCues});
/** Original pixels/fonts/serialized curves. Delivery order and readable hold remain local policy. */
export function mountQuestToasts({host=document.body,now=()=>Date.now(),readableHoldMs=2400,onNativeCue}={}){
 const doc=host.ownerDocument,win=doc.defaultView,queue=createQuestToastQueue({now}),root=doc.createElement('aside');
 root.id='cantinaquesttoasts';root.dataset.presentation='native-extracted';root.dataset.holdPolicy='local-readable-hold';root.setAttribute('aria-label','Confirmed quest updates');root.setAttribute('aria-live','polite');host.append(root);
 const holdMs=Math.max(0,Math.min(10000,Number(readableHoldMs)||0)),active=new Map();let timer=null,raf=null,destroyed=false,holdAt=null;
 const reduced=win.matchMedia('(prefers-reduced-motion: reduce)');
 function cancel(){win.clearTimeout(timer);if(raf!==null)win.cancelAnimationFrame(raf);timer=null;raf=null;}
 function emit(value,elapsed){
  for(const stage of value.stages)for(const cue of native.programs.get(stage.name)?.cues||[]){
   const key=`${stage.name}:${cue.id}:${cue.offset}`,at=stage.start+cue.offset*1000;
   if(elapsed<at||value.cues.has(key))continue;value.cues.add(key);
   const detail={...cue,accountCode:value.event.allyCode,eventKey:value.event.key,kind:value.event.kind,phase:stage.phase,scheduledAt:value.started+at,lateByMs:Math.max(0,elapsed-at),source:'native-serialized-timeline',mediaAvailable:false};
   if(onNativeCue){try{onNativeCue(detail);}catch{/* A sound consumer cannot change confirmed delivery. */}}
   else win.dispatchEvent(new CustomEvent('swgoh:quest-toast-cue',{detail}));
  }
 }
 function paint(){
  cancel();if(destroyed)return;
  const held=doc.hidden||Boolean(doc.querySelector('dialog[open]'))||Boolean(win.__game?.mode&&win.__game.mode!=='menu');root.hidden=held;
  if(held){holdAt??=now();return;}
  if(holdAt!==null){const pause=now()-holdAt;if(pause>120000){for(const value of active.values())value.slot.remove();active.clear();}else for(const value of active.values())value.started+=pause;holdAt=null;}
  const hud=doc.querySelector('.cantina-resource-hud');root.style.top=`${Math.max(100,(hud?.getBoundingClientRect().bottom||84)+12)}px`;
  const scale=Math.min(1,root.getBoundingClientRect().width/410);root.style.setProperty('--quest-toast-scale',String(scale));
  const slots=Math.max(1,Math.min(3,Math.floor((win.innerHeight-root.getBoundingClientRect().top-18)/(150*scale))));
  for(const [key,value] of active)if(now()-value.started>=value.total){value.slot.remove();active.delete(key);}
  let index=0;
  for(const event of queue.take(Math.max(0,slots-active.size))){
   const parts=createNativeToastNode(event,native,{document:doc,accountLabel:privateText(event.accountName||'Quest update')}),slot=doc.createElement('div');slot.className='questtoastslot';slot.append(parts.node);root.append(slot);
   const intro=native.duration('Toast_Intro')*1000,action=event.kind==='claimed'?null:event.kind==='progress'?'Toast_Progress':event.kind==='claim-unmet'?'Toast_Complete_Claim_Unmet':'Toast_Complete';
   const actionDuration=action?native.duration(action)*1000:0,outroStart=intro+actionDuration+holdMs,total=outroStart+native.duration('Toast_Outro')*1000;
   const stages=[{name:'Toast_Intro',phase:'intro',start:0},...(action?[{name:action,phase:'action',start:intro}]:[]),{name:'Toast_Outro',phase:'outro',start:outroStart}];
   // Stagger is read from the serialized multi-toast graph, not an invented per-account delay.
   const started=now()+(native.staggers[index++]||0)*1000;
   active.set(event.key,{event,parts,slot,started,total,intro,actionDuration,outroStart,stages,cues:new Set()});
   doc.fonts?.ready.then(()=>{if(destroyed||!parts.node.isConnected)return;let size=24;parts.heading.style.fontSize='24px';while(size>12&&(parts.heading.scrollHeight>parts.heading.clientHeight+1||parts.heading.scrollWidth>parts.heading.clientWidth+1))parts.heading.style.fontSize=`${--size}px`;});
  }
  root.dataset.queued=String(queue.pending());let animated=false,next=Infinity;
  for(const value of active.values()){
   const elapsed=now()-value.started;if(elapsed<0){value.parts.node.style.visibility='hidden';next=Math.min(next,-elapsed);continue;}value.parts.node.style.visibility='';
   const phase=elapsed<value.intro?'intro':elapsed<value.intro+value.actionDuration?'action':elapsed<value.outroStart?'hold':'outro';
   const phaseStart=phase==='action'?value.intro:phase==='outro'?value.outroStart:0;
   renderNativeToast(value.parts,native,value.event,{phase,seconds:Math.max(0,(elapsed-phaseStart)/1000),reducedMotion:reduced.matches});emit(value,elapsed);
   if(phase==='hold')next=Math.min(next,value.outroStart-elapsed);else animated=true;
  }
  if(animated)raf=win.requestAnimationFrame(()=>{raf=null;paint();});else if(next<Infinity)timer=win.setTimeout(paint,Math.max(1,next));
 }
 const update=event=>{for(const frame of confirmedQuestFrames(event.detail?.status||{}))queue.ingest(frame);paint();};
 const wake=()=>paint();win.addEventListener('swgoh:resource-status',update);doc.addEventListener('visibilitychange',wake);win.addEventListener('swgoh:cantina-mode',wake);win.addEventListener('resize',wake);reduced.addEventListener?.('change',wake);
 const modalObserver=new MutationObserver(wake);modalObserver.observe(doc.body,{subtree:true,attributes:true,attributeFilter:['open']});
 const hud=doc.querySelector('.cantina-resource-hud'),resize=typeof ResizeObserver==='function'?new ResizeObserver(wake):null;if(hud)resize?.observe(hud);
 paint();
 return {refresh:paint,element:root,destroy(){destroyed=true;cancel();queue.clear();for(const value of active.values())value.slot.remove();active.clear();resize?.disconnect();modalObserver.disconnect();win.removeEventListener('swgoh:resource-status',update);win.removeEventListener('swgoh:cantina-mode',wake);win.removeEventListener('resize',wake);doc.removeEventListener('visibilitychange',wake);reduced.removeEventListener?.('change',wake);root.remove();}};
}
