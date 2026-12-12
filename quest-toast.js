import {createQuestToastQueue,confirmedQuestFrames} from './quest-toast-state.js';
import {privateText} from './privacy-mode.js';

/** Three slots informed by native prefab geometry. Procedural art and local dwell. */
export function mountQuestToasts({host=document.body,now=()=>Date.now()}={}){
 const queue=createQuestToastQueue({now}),root=document.createElement('aside');root.id='cantinaquesttoasts';root.setAttribute('aria-label','Confirmed quest updates');root.setAttribute('aria-live','polite');host.append(root);
 const active=new Map();let timer=null,destroyed=false,holdAt=null;
 function paint(){
  clearTimeout(timer);timer=null;if(destroyed)return;
  const held=document.hidden||Boolean(document.querySelector('dialog[open]'))||Boolean(window.__game?.mode&&window.__game.mode!=='menu');root.hidden=held;
  if(held){holdAt??=now();return;}
  if(holdAt!==null){if(now()-holdAt>120000){for(const value of active.values())value.node.remove();active.clear();}else for(const value of active.values())value.until+=now()-holdAt;holdAt=null;}
  for(const [key,value] of active){if(value.until<=now()){value.node.remove();active.delete(key);}else if(value.until-now()<=583)value.node.classList.add('questtoastoutro');}
  const slots=Math.max(1,Math.min(3,Math.floor((innerHeight-root.getBoundingClientRect().top-16)/(innerWidth<=600?123:149))));
  for(const event of queue.take(Math.max(0,slots-active.size))){
   const row=event.quest,node=document.createElement('section');node.className='questtoast';node.dataset.state=event.kind;node.dataset.account=event.allyCode;
   const corner=document.createElement('span');corner.className='questtoastcorner';corner.textContent=privateText(event.accountName||'Quest update');
   const check=document.createElement('span');check.className='questtoastcheck';check.textContent=['claimed','claim-unmet','complete'].includes(event.kind)?'✓':'';check.setAttribute('aria-hidden','true');
   const heading=document.createElement('strong');heading.textContent=event.kind==='claimed'?'Reward claimed':event.kind==='claim-unmet'?'Objective complete · claim locked':event.kind==='complete'?'Quest complete':row.name;
   const description=document.createElement('p');description.textContent=row.description;description.title=row.description;
   const track=document.createElement('div');track.className='questtoasttrack';track.setAttribute('role','progressbar');track.setAttribute('aria-valuemin','0');track.setAttribute('aria-valuemax',String(row.target));track.setAttribute('aria-valuenow',String(Math.min(row.current,row.target)));track.setAttribute('aria-label',row.description);
   const fill=document.createElement('i');fill.style.width=`${Math.min(100,event.previous/row.target*100)}%`;track.append(fill);
   const count=document.createElement('span');count.className='questtoastcount';count.textContent=`${row.current.toLocaleString('en-GB')} / ${row.target.toLocaleString('en-GB')}`;
   node.append(corner,check,heading,description,track,count);if(event.kind==='claim-unmet')node.title=row.blockReason;
   root.append(node);requestAnimationFrame(()=>{if(node.isConnected)fill.style.width=`${Math.min(100,row.current/row.target*100)}%`;});
   active.set(event.key,{node,until:now()+3600});
  }
  if(active.size)timer=setTimeout(paint,Math.max(20,Math.min(...[...active.values()].map(v=>(v.node.classList.contains('questtoastoutro')?v.until:v.until-583)-now()))+10));
 }
 const update=event=>{for(const frame of confirmedQuestFrames(event.detail?.status||{}))queue.ingest(frame);paint();};
 window.addEventListener('swgoh:resource-status',update);const wake=()=>paint();document.addEventListener('visibilitychange',wake);window.addEventListener('swgoh:cantina-mode',wake);window.addEventListener('resize',wake);const dialog=document.querySelector('#accountdialog');dialog?.addEventListener('toggle',wake);dialog?.addEventListener('close',wake);
 const hud=document.querySelector('.cantina-resource-hud'),resize=typeof ResizeObserver==='function'?new ResizeObserver(()=>{root.style.top=`${Math.max(100,(hud?.getBoundingClientRect().bottom||84)+12)}px`;paint();}):null;if(hud)resize?.observe(hud);
 return {destroy(){destroyed=true;clearTimeout(timer);queue.clear();active.clear();resize?.disconnect();window.removeEventListener('swgoh:resource-status',update);window.removeEventListener('swgoh:cantina-mode',wake);window.removeEventListener('resize',wake);document.removeEventListener('visibilitychange',wake);dialog?.removeEventListener('toggle',wake);dialog?.removeEventListener('close',wake);root.remove();}};
}
