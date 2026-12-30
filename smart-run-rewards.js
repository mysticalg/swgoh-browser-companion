import {createSmartRunRewardsTracker} from './smart-run-rewards-state.js';
import {createSmartRunRewardsAudio} from './smart-run-rewards-audio.js';
import {nativeMusicDucker} from './native-music-duck.js';
import {privateText} from './privacy-mode.js';

/** An end-of-run presentation only. Continue never submits a game command. */
export function mountSmartRunRewards({window:win=window,document:doc=win.document,storage,
 icon,getContext,enabled,effectsVolume,unlock,loadAssets,
 reportError=()=>{},onDiagnostic=()=>{}}={}){
 if(typeof loadAssets!=='function')throw TypeError('A native reward presentation loader is required');
 const tracker=createSmartRunRewardsTracker({storage}),queue=[];
 const dialog=doc.createElement('dialog');dialog.className='smart-run-rewards-dialog';dialog.setAttribute('aria-label','Smart Complete mission results');
 const plane=doc.createElement('div');plane.className='smart-run-rewards-plane';dialog.append(plane);doc.body.append(dialog);
 let assets=null,loading=null,current=null,stage=null,frame=null,epoch=0,started=0,destroyed=false,rewardScreen=null,victory=null,title=null,description=null,button=null,grid=null,cellNodes=[],sentEvents=new Set(),errorReported=false;
 const numberFormat=new Intl.NumberFormat('en-GB');
 const musicVolume=()=>{try{return Number(win.localStorage.getItem('swgoh-cantina-music-volume')??'.25');}catch{return .25;}};
 const audio=createSmartRunRewardsAudio({getContext,enabled:()=>!destroyed&&!doc.hidden&&Boolean(enabled?.()),volume:bus=>bus==='music'?musicVolume():effectsVolume?.()??.45,
  fetchBuffer:async url=>{const r=await fetch(url);if(!r.ok)throw Error('Native reward audio unavailable');return r.arrayBuffer();},
  onMusic:active=>nativeMusicDucker.set('smart-run-rewards',active),onDiagnostic});
 function report(error){if(!errorReported){errorReported=true;reportError('The native mission-complete window could not be loaded. Rewards remain in the run report.');}onDiagnostic({status:'unavailable',message:String(error?.message||error)});}
 async function prepare(){if(assets)return assets;if(!loading)loading=Promise.resolve().then(loadAssets).then(value=>{
  assets=value;
  const cues=new Set([value.continueEventId,...value.presentation.rewardEvents.map(e=>e.eventId),...value.presentation.victoryEvents.map(e=>e.eventId)]);
  for(const id of cues){const program=value.programs.get(Number(id));if(program?.tracks.length)void audio.prepare(program);}
  if(value.successMusic)void audio.prepare(value.successMusic);
  return value;
 }).catch(error=>{loading=null;report(error);return null;});return loading;}
 function place(node,rect){Object.assign(node.style,{left:rect[0]+'px',top:rect[1]+'px',width:rect[2]+'px',height:rect[3]+'px'});}
 function sprite(node,name,screen='rewards'){
  const s=assets.presentation.sprite(name,screen);if(!s)return;
  const [l,r,t,b]=s.bordersLTRB,url=new URL(s.path,assets.baseURL).href;
  if(l||r||t||b){node.style.borderStyle='solid';node.style.borderWidth=`${t}px ${r}px ${b}px ${l}px`;node.style.borderImage=`url("${url}") ${t} ${r} ${b} ${l} fill / ${t}px ${r}px ${b}px ${l}px / 0 stretch`;}
  else{node.style.backgroundImage=`url("${url}")`;node.style.backgroundSize='100% 100%';}
 }
 function widget(parent,row,screen='rewards'){
  const node=doc.createElement(row.class?.includes('Label')?'div':'span');node.className='smart-native-widget';place(node,row.authoredRectTopLeft);
  if(row.sprite)sprite(node,row.sprite,screen);
  if(row.class?.includes('Label')){node.classList.add('smart-native-label');node.textContent=row.text||'';node.style.fontSize=(row.fontSize||24)+'px';if(row.fontSize>=48)node.classList.add('smart-native-heading');}
  if(row.color){node.style.opacity=row.color.a;node.style.color=`rgb(${[row.color.r,row.color.g,row.color.b].map(v=>Math.round(v*255)).join(' ')})`;}
  node.dataset.nativePathId=row.pathId;parent.append(node);return node;
 }
 function resize(){if(!assets)return;const p=assets.presentation,[, ,w,h]=p.roles.window.authoredRectTopLeft;
  const scale=Math.min(win.innerHeight/p.viewport.height,(win.innerWidth-20)/w,(win.innerHeight-20)/h);
  plane.style.setProperty('--native-rewards-scale',String(Math.max(.1,scale)));}
 function describe(){if(!current||!description)return;const names=current.scope==='group'?`${current.accounts.length} accounts`:privateText(current.accounts[0]?.name||'Selected account');
  description.textContent=current.dailyContinuationQueued?`Smart Complete waiting · ${names}\nRemaining dailies will resume automatically. Keep Companion running.`:current.success?`Smart Complete finished · ${names}`:current.tasksSuccessful?`Smart Complete finished · ${names}\nSome reward details could not be summarized; confirmed rewards shown.`:current.rewardsComplete?`Smart Complete finished with issues · ${names}\nSee live output for task errors.`:`Smart Complete · ${names} · needs attention\nConfirmed rewards only; see live output for details.`;
 }
 function makeRewards(){
  const p=assets.presentation;rewardScreen=doc.createElement('div');rewardScreen.className='smart-native-reward-screen';rewardScreen.hidden=true;rewardScreen.style.opacity=0;plane.append(rewardScreen);
  widget(rewardScreen,p.roles.window);widget(rewardScreen,p.roles.header);title=widget(rewardScreen,p.roles.title);title.setAttribute('role','heading');title.setAttribute('aria-level','1');
  description=widget(rewardScreen,p.roles.description);describe();
  const viewport=doc.createElement('div');viewport.className='smart-native-reward-viewport';viewport.setAttribute('aria-label','Collected rewards');viewport.tabIndex=0;place(viewport,p.clip);rewardScreen.append(viewport);
  grid=doc.createElement('div');grid.className='smart-native-reward-grid';grid.setAttribute('role','list');viewport.append(grid);
  const cellBase=p.cellWidgets.find(w=>w.name==='Tile Background'),imageRow=p.cellWidgets.find(w=>w.name==='Thumbnail Sprite'),countRow=p.cellWidgets.find(w=>w.name==='Information Label'),
   geometry=p.manifest.rewardCell.grid,columns=geometry.maxPerLine;
  Object.assign(grid.style,{gridTemplateColumns:`repeat(${columns},${geometry.cellWidth}px)`,gridAutoRows:geometry.cellHeight+'px',marginLeft:Math.max(0,p.roles.rewardGrid.authoredPositionUI[0]+p.viewport.width/2-cellBase.size[0]/2-p.clip[0])+'px'});
  cellNodes=[];
  for(const item of current.rewards){const cell=doc.createElement('div');cell.className='smart-native-reward-cell';cell.style.opacity=0;cell.setAttribute('role','listitem');cell.title=`${item.name||item.id} × ${numberFormat.format(item.quantity)}`;cell.setAttribute('aria-label',cell.title);cell.dataset.rewardId=item.id;cell.style.width=cellBase.size[0]+'px';cell.style.height=cellBase.size[1]+'px';
   const bg=doc.createElement('span');bg.className='smart-native-widget';place(bg,[0,0,...cellBase.size]);sprite(bg,cellBase.sprite,'currencyCell');cell.append(bg);
   const image=icon?.(item);const local=row=>[row.authoredRectTopLeft[0]-cellBase.authoredRectTopLeft[0],row.authoredRectTopLeft[1]-cellBase.authoredRectTopLeft[1],...row.size];
   if(image){image.classList.add('rewardimage');image.alt='';place(image,local(imageRow));cell.append(image);}else{const missing=doc.createElement('span');missing.className='smart-native-reward-fallback';missing.textContent=item.name||item.id;place(missing,[8,10,cellBase.size[0]-16,82]);cell.append(missing);}
   const quantity=doc.createElement('span');quantity.className='smart-native-reward-quantity';quantity.textContent=numberFormat.format(item.quantity);quantity.style.fontSize=countRow.fontSize+'px';place(quantity,local(countRow));cell.append(quantity);grid.append(cell);cellNodes.push(cell);
  }
  if(!cellNodes.length){const empty=doc.createElement('p');empty.className='smart-native-empty';empty.textContent=current.rewardsComplete?'No rewards were collected in this run.':'No reward totals were confirmed for this run.';viewport.replaceChildren(empty);}
  button=doc.createElement('button');button.type='button';button.className='smart-native-button';place(button,p.roles.continueButton.authoredRectTopLeft);
  const bg=doc.createElement('span');bg.className='smart-native-widget';button.append(bg);const label=doc.createElement('span');label.className='smart-native-widget smart-native-label';label.textContent=p.buttonLabel?.text||'CONTINUE';button.append(label);rewardScreen.append(button);
  const paintButton=name=>sprite(bg,name);paintButton(p.buttonState._normalSprite);
  button.addEventListener('pointerenter',()=>paintButton(p.buttonState._hoverSprite));button.addEventListener('pointerleave',()=>paintButton(p.buttonState._normalSprite));button.addEventListener('pointerdown',()=>paintButton(p.buttonState._pressedSprite));button.addEventListener('pointerup',()=>paintButton(p.buttonState._hoverSprite));
  button.onclick=event=>{void dismiss(event);};
 }
 function cue(id,key){const program=assets?.programs.get(Number(id));if(program)void audio.play(program,current.runKey+':'+key);}
 function events(events,time,prefix){for(const event of events){const key=prefix+':'+event.pathId;if(sentEvents.has(key)||event.time!==null&&event.time>time)continue;sentEvents.add(key);cue(event.eventId,key);}}
 function revealRewards(){stage='rewards';started=win.performance.now();victory.hidden=true;rewardScreen.hidden=false;button.focus({preventScroll:true});
  for(const event of assets.presentation.rewardEvents)if(event.triggerName==='ON_ENABLED')cue(event.eventId,'rewards:'+event.pathId);
 }
 function draw(now){frame=null;if(!current||destroyed)return;const p=assets.presentation,reduced=win.matchMedia?.('(prefers-reduced-motion: reduce)').matches===true,time=(now-started)/1000;
  if(stage==='victory'){
   events(p.victoryEvents,time,'victory');const value=p.sampleVictory(Math.min(time,p.victoryDuration));victory.style.opacity=value.alpha;victory.style.transform=`translate(${value.x}px,${value.y}px)`;
   if(time>=p.victoryDuration||reduced)revealRewards();
  }else if(stage==='rewards'){
   const at=reduced?5:time,value=p.sampleRewards(at);rewardScreen.style.opacity=value.alpha;title.style.opacity=value.titleAlpha;title.style.transform=`scale(${value.titleScale[0]},${value.titleScale[1]})`;description.style.opacity=value.descriptionAlpha;
   const cell=p.sampleCell(at);for(const node of cellNodes){node.style.opacity=cell.alpha;node.style.transform=`scale(${cell.scale})`;}
   if(time>Math.max(1,p.showDuration)&&!reduced)return;
  }else if(stage==='closing'){
   rewardScreen.style.opacity=reduced?0:p.sampleHide(time);if(time>=p.hideDuration||reduced){finishClose();return;}
  }
  frame=win.requestAnimationFrame(draw);
 }
 function beginDraw(){if(frame!==null)win.cancelAnimationFrame(frame);frame=win.requestAnimationFrame(draw);}
 async function present(){if(current||destroyed||!queue.length)return;const ready=await prepare();if(!ready||current||destroyed)return;
  current=queue.shift();epoch++;plane.replaceChildren();sentEvents=new Set();victory=doc.createElement('div');victory.className='smart-native-celebration';victory.style.opacity=0;plane.append(victory);
  for(const row of assets.presentation.victoryWidgets)widget(victory,row,'victory');makeRewards();resize();
  stage=current.success?'victory':'rewards';started=win.performance.now();dialog.showModal();win.dispatchEvent(new Event('swgoh:cantina-mode'));
  onDiagnostic({status:'shown',runKey:current.runKey,success:current.success,rewards:current.rewards.length});
  if(current.success&&assets.successMusic)void audio.play(assets.successMusic,current.runKey+':success-music');
  if(stage==='rewards')revealRewards();beginDraw();
 }
 function finishClose(){dialog.close();current=null;stage=null;plane.replaceChildren();win.dispatchEvent(new Event('swgoh:cantina-mode'));void present();}
 async function dismiss(event){if(!current||stage==='closing')return;const own=epoch;audio.stop();if(event?.isTrusted)await unlock?.(event);if(own!==epoch||destroyed||!current)return;
  cue(assets.continueEventId,'continue');for(const e of assets.presentation.rewardEvents)if(e.triggerName==='ON_DISABLED')cue(e.eventId,'disabled:'+e.pathId);
  if(stage==='victory'){finishClose();return;}stage='closing';started=win.performance.now();beginDraw();
 }
 function ingest(event){const status=event.detail?.status;
  // Warm only during a real Smart run, after the page's room/assets startup.
  // Unused star-tier sounds and random music branches are never downloaded.
  if(status?.actionResults?.['smart.run']?.running===true||status?.multiRun?.path==='/api/action/smart.run'&&status.multiRun.running===true)void prepare();
  const summary=tracker.ingest(status);if(!summary)return;queue.push(summary);if(queue.length>8)queue.shift();void present();}
 const sync=()=>audio.sync(),visibility=()=>{audio.sync();if(!doc.hidden&&current)beginDraw();},privacy=()=>describe();
 dialog.addEventListener('cancel',event=>{event.preventDefault();void dismiss(event);});win.addEventListener('swgoh:resource-status',ingest);win.addEventListener('resize',resize);win.addEventListener('swgoh:sound-settings',sync);win.addEventListener('swgoh:privacy-mode',privacy);doc.addEventListener('visibilitychange',visibility);
 return {prepare,ingest:status=>ingest({detail:{status}}),snapshot:()=>({open:dialog.open,stage,runKey:current?.runKey||null,queued:queue.length,audio:audio.snapshot()}),
  destroy(){if(destroyed)return;destroyed=true;epoch++;if(frame!==null)win.cancelAnimationFrame(frame);audio.destroy();nativeMusicDucker.set('smart-run-rewards',false);dialog.close();dialog.remove();queue.length=0;win.removeEventListener('swgoh:resource-status',ingest);win.removeEventListener('resize',resize);win.removeEventListener('swgoh:sound-settings',sync);win.removeEventListener('swgoh:privacy-mode',privacy);doc.removeEventListener('visibilitychange',visibility);}};
}
