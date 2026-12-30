import catalogue from './assets/cantina-event-tables/catalogue.json';
import {newCantinaEventStore,readCantinaEventStore,ingestCantinaActivity,eventTableView} from './cantina-event-data.js';
import {privateText} from './privacy-mode.js';
import {companionEndpoint} from './companion-endpoint.js';
import './cantina-event-tables.css';

/** Native prop/title-marker bridge and read-only account result drill-down. */
export function mountCantinaEventTables({THREE:T,canvas,getScene,getCamera,getSelection,isVisible,buttonHost,storage}={}){
 const KEY='swgoh-cantina-event-history-v1',doc=canvas.ownerDocument;
 let store=newCantinaEventStore();try{storage??=doc.defaultView.localStorage;store=readCantinaEventStore(storage.getItem(KEY));}catch{}
 let persistent=true,sceneKey='',nodes=new Map(),pickRoots=[],pickOwners=new Map(),visibility=[],lastFrame=0,view={tableId:null,code:null,playedOnly:false,choices:null},down=null;
 let lastStatus={},historyCursor=0,historyFlight=null,lastHistoryAt=0,dead=false;
 const overlay=doc.createElement('div');overlay.className='cantina-event-labels';overlay.hidden=true;overlay.setAttribute('aria-label','Native Cantina event tables');doc.body.append(overlay);
 const dialog=doc.createElement('dialog');dialog.className='cantina-event-dialog';dialog.setAttribute('aria-label','Cantina event activity');doc.body.append(dialog);
 const openButton=doc.createElement('button');openButton.type='button';openButton.hidden=true;openButton.textContent='Event tables';openButton.title='Native Cantina tables and recorded account results';buttonHost?.append(openButton);
 const buttons=new Map(),ray=new T.Raycaster();ray.layers.enableAll();
 const vector=new T.Vector3(),pointer=new T.Vector2();
 const el=(tag,text,className)=>{const node=doc.createElement(tag);if(text!==undefined)node.textContent=text;if(className)node.className=className;return node;};
 const action=(label,callback)=>{const node=el('button',label);node.type='button';node.onclick=callback;return node;};
 const when=time=>time?new Date(time).toLocaleString():'No recorded updates yet';
 const accountName=row=>privateText(`${row.name}${row.alias?' · '+row.alias:''}`);
 function metrics(activity){const dl=el('dl',undefined,'cantina-event-metrics'),latest=new Map(activity.metrics.map(row=>[row.key,row]));for(const metric of [...latest.values()].slice(-8)){dl.append(el('dt',metric.name),el('dd',metric.value.toLocaleString('en-GB')));}return dl;}
 function details(record){
  const card=el('article',undefined,'cantina-event-record');card.append(el('p',`Recorded ${when(record.recordedAt)} · ${record.status}`,'cantina-event-meta'));
  for(const activity of record.activities){const block=el('section');block.append(el('h3',activity.label));
   if(activity.error)block.append(el('p',activity.error,'cantina-event-attention'));
   if(activity.metrics.length)block.append(metrics(activity));
   const list=el('ul');for(const row of activity.rows){const message=[row.title,row.status,row.reason].filter(Boolean).join(' · ');if(message)list.append(el('li',privateText(message)));}
   if(list.children.length){const disclosure=el('details');disclosure.append(el('summary','Activity details'),list);block.append(disclosure);}
   card.append(block);
  }return card;
 }
 function render(){
  const scroll=dialog.scrollTop,station=catalogue.stations.find(row=>row.id===view.tableId);dialog.replaceChildren();
  const header=el('header'),title=el('h2',station?.title||(view.choices?'Table activities':'Cantina event tables'));header.append(title,action('Close',()=>dialog.close()));dialog.append(header);
  if(!station){
   dialog.append(el('p','Choose a table to see recent account updates and recorded scores.','cantina-event-meta'));
   if(view.choices)dialog.append(action('All event tables',()=>open(null)));
   const grid=el('div',undefined,'cantina-event-grid');for(const row of catalogue.stations.filter(row=>!view.choices||view.choices.includes(row.id))){const data=eventTableView(store,row.id),button=action(row.title,()=>open(row.id));
    button.append(el('small',`${data.playedAccounts.length} accounts with recorded participation · ${data.accounts.length} updates`));grid.append(button);}
   dialog.append(grid);
  }else{
   const data=eventTableView(store,station.id),nav=el('nav',undefined,'cantina-event-nav');nav.append(action('All event tables',()=>open(null)));
   if(view.code)nav.append(action('Account overview',()=>{view.code=null;render();}));dialog.append(nav);
   if(view.code){
    const records=data.records.filter(row=>row.code===view.code),account=records[0];
    if(account){dialog.append(el('h3',accountName(account)),action('Inspect account',()=>{dialog.close();window.dispatchEvent(new CustomEvent('swgoh:inspect-account',{detail:{allyCode:account.code}}));}));
     for(const record of records.slice(0,12))dialog.append(details(record));}
   }else{
    dialog.append(el('p',`${data.playedAccounts.length} accounts with recorded participation · Last update ${when(data.latestAt)}`,'cantina-event-meta'));
    const toggle=el('label'),check=doc.createElement('input');check.type='checkbox';check.checked=view.playedOnly;check.onchange=()=>{view.playedOnly=check.checked;render();};toggle.append(check,doc.createTextNode(' Only accounts with recorded participation'));dialog.append(toggle);
    const accounts=view.playedOnly?data.playedAccounts:data.accounts;
    if(!accounts.length)dialog.append(el('p','No matching account results have been recorded yet. Smart Complete updates this view as accounts finish.'));
    const list=el('div',undefined,'cantina-event-accounts');for(const account of accounts){const card=el('article',undefined,'cantina-event-account');
     card.append(el('h3',accountName(account)),el('p',`${account.status} · ${account.played?'Recorded participation':'Activity checked'}`,'cantina-event-meta'));
     const scoreRecord=data.records.find(row=>row.code===account.code&&row.activities.some(item=>item.metrics.some(m=>['score','scoreAfter','earnedScore','bestScore','dailyScore','banners','earnedBanners','keycards','deployedGP'].includes(m.key))));
     const activity=scoreRecord?.activities.findLast(row=>row.metrics.some(m=>['score','scoreAfter','earnedScore','bestScore','dailyScore','banners','earnedBanners','keycards','deployedGP'].includes(m.key)))||account.activities.findLast(row=>row.metrics.length);
     if(activity){card.append(metrics(activity));if(scoreRecord&&scoreRecord.id!==account.id)card.append(el('p',`Latest score recorded ${when(scoreRecord.recordedAt)}`,'cantina-event-meta'));}else card.append(el('p','No score was included in this saved result.','cantina-event-meta'));
     card.append(action(`View ${privateText(account.name)} details`,()=>{view.code=account.code;render();}));list.append(card);}
    dialog.append(list);
   }
  }
  dialog.append(el('p',persistent?'Recent Companion activity is retained in this browser. Times show when results were recorded.':'History is available for this session; browser storage is unavailable.','cantina-event-meta'));
  dialog.scrollTop=scroll;
 }
 function open(tableId,choices=null){view={tableId,code:null,playedOnly:false,choices};render();if(!dialog.open)dialog.showModal();window.dispatchEvent(new Event('swgoh:cantina-mode'));frame(performance.now(),true);void syncHistory(true);}
 openButton.onclick=()=>open(null);
 for(const station of catalogue.stations){const button=action(station.title,()=>open(station.id));button.className='cantina-event-label';button.hidden=true;button.dataset.eventTable=station.id;
  button.setAttribute('aria-label',`${station.title} event table`);button.append(el('small','View account activity'));overlay.append(button);buttons.set(station.id,button);}
 function save(){try{storage.setItem(KEY,JSON.stringify(store));persistent=true;}catch{persistent=false;}}
 async function syncHistory(force=false){
  if(dead||historyFlight||!force&&performance.now()-lastHistoryAt<15000)return;lastHistoryAt=performance.now();
  historyFlight=(async()=>{let changed=false;
   try{for(let page=0;page<10;page++){
    const response=await fetch(companionEndpoint().apiBase+`/api/cantina-activity?after=${historyCursor}&limit=100`,{cache:'no-store'});if(!response.ok)break;
    const value=await response.json();if(dead||value.schema!==1||!Array.isArray(value.events))break;
    for(const event of value.events){if(event.source!=='saved-companion-activity'||!event.activity)continue;
     changed=ingestCantinaActivity(store,{savedAccounts:lastStatus.savedAccounts||[],multiRun:{path:event.path,accounts:[event.activity]}},Number(event.occurredAt)*1000)||changed;
    }
    historyCursor=value.cursor||historyCursor;if(!value.hasMore)break;
   }}catch{}finally{historyFlight=null;if(changed){save();if(dialog.open)render();}}
  })();return historyFlight;
 }
 function observe(event){const status=event.detail?.status||event.detail||{};lastStatus=status;void syncHistory();if(!ingestCantinaActivity(store,status))return;
  try{storage.setItem(KEY,JSON.stringify(store));persistent=true;}catch{persistent=false;}
  if(dialog.open)render();
 }
 function restore(){for(const [node,visible] of visibility)node.visible=visible;visibility=[];}
 function bind(scene){
  restore();nodes=new Map();pickRoots=[];pickOwners=new Map();sceneKey=scene?.uuid||'';
  scene?.traverse(node=>{if(node.userData.nativeNodeId&&node.userData.nativeTransformId)nodes.set(String(node.userData.nativeNodeId),node);});
  const roots=new Map();for(const station of catalogue.stations){
   const prop=nodes.get(station.nodeId);if(prop){visibility.push([prop,prop.visible]);prop.visible=true;}
   for(const [ids,visible] of [[[station.unlockedNodeId,...(station.presentationUnlockedNodeIds||[])],true],[[station.lockedNodeId,...(station.presentationLockedNodeIds||[])],false]])for(const identity of new Set(ids)){const node=identity!=='0'&&nodes.get(identity);if(node){visibility.push([node,node.visible]);node.visible=visible;}}
   const root=nodes.get(station.pickRootNodeId);if(root)roots.set(station.pickRootNodeId,root);
  }
  scene?.traverse(object=>{if(!object.isMesh||!object.userData.nativeNodeId)return;let source=nodes.get(String(object.userData.nativeNodeId));
   while(source&&!roots.has(String(source.userData.nativeNodeId)))source=source.parent;
   if(source){pickRoots.push(object);pickOwners.set(object,String(source.userData.nativeNodeId));}
  });
 }
 function frame(now,force=false){
  if(!force&&now-lastFrame<120)return;lastFrame=now;
  const active=!doc.hidden&&isVisible()&&getSelection()?.view==='cantina';overlay.hidden=!active||dialog.open;openButton.hidden=!active||dialog.open;if(!active||dialog.open)return;
  const scene=getScene(),camera=getCamera();if(!scene||!camera)return;if(scene.uuid!==sceneKey)bind(scene);
  const rect=canvas.getBoundingClientRect(),placed=[];
  for(const station of catalogue.stations){const button=buttons.get(station.id),anchor=nodes.get(station.titleMarkerNodeId);button.hidden=!anchor;if(!anchor)continue;
   vector.setFromMatrixPosition(anchor.matrixWorld).project(camera);
   const off=vector.z< -1||vector.z>1||Math.abs(vector.x)>1||Math.abs(vector.y)>1;button.hidden=off;if(off)continue;
   const x=rect.left+(vector.x*.5+.5)*rect.width;let y=rect.top+(-vector.y*.5+.5)*rect.height;
   for(let attempt=0;attempt<12;attempt++){const other=placed.find(row=>Math.abs(x-row.x)<140&&Math.abs(y-row.y)<48);if(!other)break;y=other.y-52;}
   if(y<80)y=80;placed.push({x,y});button.style.left=`${x}px`;button.style.top=`${y}px`;
  }
 }
 const onDown=event=>{down={x:event.clientX,y:event.clientY};};
 function onClick(event){
  if(!down||Math.hypot(event.clientX-down.x,event.clientY-down.y)>6||!isVisible()||dialog.open||getSelection()?.view!=='cantina')return;
  const camera=getCamera(),rect=canvas.getBoundingClientRect();if(!camera||!pickRoots.length)return;
  pointer.set((event.clientX-rect.left)/rect.width*2-1,-(event.clientY-rect.top)/rect.height*2+1);ray.setFromCamera(pointer,camera);
  const visible=object=>{for(let node=object;node;node=node.parent)if(!node.visible)return false;return true;};
  const hit=ray.intersectObjects(pickRoots,false).find(row=>visible(row.object)&&visible(nodes.get(String(row.object.userData.nativeNodeId))));if(!hit)return;
  const owner=pickOwners.get(hit.object);if(!owner)return;
  const stations=catalogue.stations.filter(row=>row.pickRootNodeId===owner);
  if(stations.length===1)open(stations[0].id);else open(null,stations.map(row=>row.id));
 }
 const sync=()=>frame(performance.now(),true);
 doc.defaultView.addEventListener('swgoh:resource-status',observe);doc.defaultView.addEventListener('swgoh:cantina-mode',sync);canvas.addEventListener('pointerdown',onDown);canvas.addEventListener('click',onClick);
 const privacy=()=>{if(dialog.open)render();};doc.defaultView.addEventListener('swgoh:privacy-mode',privacy);
 dialog.addEventListener('close',()=>{window.dispatchEvent(new Event('swgoh:cantina-mode'));frame(performance.now(),true);});
 return {frame,observe:status=>observe({detail:{status}}),open,
  destroy(){dead=true;restore();overlay.remove();dialog.remove();openButton.remove();doc.defaultView.removeEventListener('swgoh:resource-status',observe);doc.defaultView.removeEventListener('swgoh:cantina-mode',sync);doc.defaultView.removeEventListener('swgoh:privacy-mode',privacy);canvas.removeEventListener('pointerdown',onDown);canvas.removeEventListener('click',onClick);}};
}
