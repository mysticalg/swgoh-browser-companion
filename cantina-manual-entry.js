import {manualAccountChoices,createManualRosterProjector} from './cantina-manual-accounts.js';
import {privateText} from './privacy-mode.js';
import './cantina-manual-entry.css';

/** Full-app view boundary; existing automatic account jobs and status feed stay live. */
export function mountCantinaManualBattles({buttonHost,onActiveChange=()=>{}}={}){
 const doc=buttonHost.ownerDocument,win=doc.defaultView,button=doc.createElement('button'),dialog=doc.createElement('dialog');
 button.type='button';button.id='cantina-manual-battles';button.textContent='Manual battles';buttonHost.append(button);
 dialog.id='cantinamanualbattle';dialog.setAttribute('aria-label','Single-player manual battles');
 const header=doc.createElement('header'),heading=doc.createElement('strong'),label=doc.createElement('label'),select=doc.createElement('select'),closeButton=doc.createElement('button'),notice=doc.createElement('p'),controls=doc.createElement('div'),battleHost=doc.createElement('div');
 heading.textContent='Single-player battles';label.textContent='Account ';select.setAttribute('aria-label','Manual battle account');label.append(select);closeButton.type='button';closeButton.textContent='Return to Cantina';header.append(heading,label,closeButton);controls.hidden=true;notice.className='manualaccountnotice';dialog.append(header,notice,controls,battleHost);doc.body.append(dialog);
 const projector=createManualRosterProjector();let latest={},entry=null,active=false,disposed=false,generation=0,selected='',projectionKey='';
 function choices(){return manualAccountChoices(latest);}
 function populate(){const rows=choices(),wanted=selected||(!latest.all&&latest.accountCode)||latest.status?.profile?.allyCode;select.replaceChildren();for(const row of rows){const option=doc.createElement('option');option.value=row.allyCode;option.textContent=privateText(row.name||'Account');select.append(option);}selected=rows.some(r=>r.allyCode===wanted)?String(wanted):rows[0]?.allyCode||'';select.value=selected;select.disabled=rows.length<2;}
 function close(){if(!active)return;active=false;generation++;entry?.dispose();entry=null;if(dialog.open)dialog.close();battleHost.replaceChildren();onActiveChange(false);button.focus();}
 async function mount(){
  const serial=++generation,row=choices().find(r=>r.allyCode===selected),projection=projector.project(row);
  const old=entry;entry=null;old?.dispose();battleHost.replaceChildren();
  notice.textContent=projection?`${privateText(row.name||'Account')} · ${projection.units.length} confirmed owned units available for Light/Dark local roster training. Native campaign execution is still unavailable; training is labelled separately.`:row?`${privateText(row.name||'Account')} · this retained roster has no exact unit instance IDs yet. The next ordinary account update can supply them. Original opening practice remains available.`:'No confirmed account roster is available. Original opening practice remains available.';
  const {createCantinaManualBattleEntry}=await import('./manual-battle/cantina-entry.js');if(disposed||!active||serial!==generation)return;
  entry=createCantinaManualBattleEntry({buttonHost:controls,battleHost,rosterProjection:projection,onReturn:()=>{if(entry)close();}});entry.setAccount(projector.accountKey(selected));await entry.open();projectionKey=projection?`${projection.accountId}:${projection.revision}`:`${selected}:null`;
 }
 async function open(){if(active||disposed)return;populate();active=true;onActiveChange(true);dialog.showModal();try{await mount();closeButton.focus();}catch(error){notice.textContent=`Manual battle view could not load: ${error.message}`;}}
 const update=event=>{latest=event.detail||{};if(!entry||!active)return;const row=choices().find(r=>r.allyCode===selected),projection=projector.project(row),next=projection?`${projection.accountId}:${projection.revision}`:`${selected}:null`;if(next===projectionKey)return;projectionKey=next;const scope=row?projector.accountKey(selected):null;entry.setAccount(scope);void entry.updateRoster(projection,{expectedAccountId:scope}).catch(error=>{if(active)notice.textContent=`Manual roster update could not be applied: ${error.message}`;});};
 const switchAccount=()=>{if(entry&&entry.snapshot()?.phase!=='selection'){select.value=selected;notice.textContent='Return to mission selection before changing the manual battle account.';return;}selected=select.value;void mount().catch(error=>{notice.textContent=error.message;});};
 const cancel=event=>{event.preventDefault();close();};
 const state=()=>{select.disabled=choices().length<2||entry&&entry.snapshot()?.phase!=='selection';};
 button.addEventListener('click',open);select.addEventListener('change',switchAccount);closeButton.addEventListener('click',close);dialog.addEventListener('cancel',cancel);dialog.addEventListener('close',close);dialog.addEventListener('click',state);win.addEventListener('swgoh:resource-status',update);
 return {open,close,get active(){return active;},destroy(){close();disposed=true;win.removeEventListener('swgoh:resource-status',update);dialog.remove();button.remove();}};
}
