import {companionEndpoint} from './companion-endpoint.js';
import {privacyEnabled} from './privacy-mode.js';
import './daily-reset-sync.css';

const ACTION='/api/action/dailyReset.';
export const validResetTime=value=>typeof value==='string'&&/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(value);

export function createDailyResetClient({fetcher=globalThis.fetch,apiBase=companionEndpoint().apiBase}={}){
 async function request(path,options){
  const response=await fetcher(apiBase+path,{cache:'no-store',...options});
  const value=await response.json();
  if(!response.ok)throw Error(value.error||'Daily reset settings could not be read.');
  return value;
 }
 const status=()=>request('/api/status?view=compact-v1');
 const settings=()=>request('/api/daily-reset/settings');
 async function post(path,body,{idle=false}={}){
  const state=await status();
  if(idle&&state.busy)throw Error('The current run is still active. You can save the default now, then preview or apply when it finishes.');
  return request(path,{method:'POST',headers:{'Content-Type':'application/json','X-Companion-Nonce':state.nonce},body:JSON.stringify(body)});
 }
 return {settings,save:value=>post('/api/daily-reset/settings',value),
  submit:(kind,targetTime)=>{
   if(!['preview','sync'].includes(kind)||!validResetTime(targetTime))throw Error('Choose a valid daily reset time.');
   return post('/api/accounts/run',{path:ACTION+kind,payload:{targetTime}},{idle:true});
  }};
}

export function resetPreviewRows(job){
 return (job?.accounts||[]).map(account=>({...account.result,allyCode:String(account.allyCode||''),name:account.name||'Saved account',error:account.result?.error||account.error||null}));
}

export function mountDailyResetSync({dialog=document.querySelector('#accountdialog'),client=createDailyResetClient(),win=window,sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms))}={}){
 if(!dialog||!companionEndpoint().supported)return;
 const doc=dialog.ownerDocument,node=(tag,text,cls)=>{const n=doc.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
 const opener=node('button','Daily reset time','daily-reset-open');opener.type='button';opener.setAttribute('aria-label','Set a shared daily reset time');
 const modal=node('dialog',undefined,'daily-reset-dialog');modal.setAttribute('aria-label','Shared daily reset time');
 const head=node('header'),title=node('h2','Shared daily reset time'),close=node('button','Close');close.type='button';head.append(title,close);
 const intro=node('p','Choose one reset time for your saved accounts. Matching accounts are skipped, so they do not use another time change.');
 const form=node('div',undefined,'daily-reset-form'),label=node('label','Daily reset time (UTC)'),time=doc.createElement('input');time.type='time';time.step='60';time.required=true;time.dataset.persist='false';label.append(time);
 const futureLabel=node('label',undefined,'daily-reset-future'),future=doc.createElement('input');future.type='checkbox';future.checked=true;future.dataset.persist='false';futureLabel.append(future,doc.createTextNode('Automatically sync future linked accounts'));
 form.append(label,futureLabel);
 const note=node('p','Changing this also shifts arena payouts and free-energy times. The game limits how often it can be changed. It may sign out accounts after accepting a change. Reopen each affected account in the official game and use Link running game, then Preview to confirm without using another change.','daily-reset-note');
 const controls=node('div',undefined,'daily-reset-actions'),preview=node('button','Preview accounts'),save=node('button','Save default'),apply=node('button','Apply to differing accounts'),disable=node('button','Turn off automatic sync');
 for(const button of [preview,save,apply,disable])button.type='button';controls.append(preview,save,apply,disable);
 const policy=node('p',undefined,'daily-reset-policy'),message=node('p',undefined,'daily-reset-message');message.setAttribute('role','status');message.setAttribute('aria-live','polite');
 const recovery=node('p',undefined,'daily-reset-recovery');recovery.hidden=true;
 const tableWrap=node('div',undefined,'daily-reset-table-wrap'),table=node('table');table.setAttribute('aria-label','Daily reset account preview');
 const thead=node('thead'),tr=node('tr');for(const name of ['Player','Current (UTC)','Target (UTC)','Changes left','Result'])tr.append(node('th',name));thead.append(tr);const tbody=node('tbody');table.append(thead,tbody);tableWrap.append(table);
 modal.append(head,intro,form,note,controls,policy,message,recovery,tableWrap);doc.body.append(modal);
 let snapshot=null,rows=[],previewTarget='',working=false,busy=false,loaded=false,dirty=false,destroyed=false,polling=0;
 const validatedTimes=new Set();
 const awaitingRelink=row=>row.status==='awaiting-relink',awaitingProof=row=>row.status==='verification-required';
 function withPending(checked){
  const pending=resetPreviewRows({accounts:snapshot?.pendingAccounts||[]}),byCode=new Map(pending.map(row=>[row.allyCode,row])),seen=new Set();
  const combined=checked.map(row=>{
   seen.add(row.allyCode);const fallback=byCode.get(row.allyCode);if(!fallback)return row;
   const specific=awaitingRelink(row)||row.status==='blocked'&&row.reconciliationNeeded;
   const fallbackWins=!specific&&(['change-ready','changed','already-correct'].includes(row.status)||awaitingProof(row)&&awaitingRelink(fallback));
   const merged=fallbackWins?{...row,...fallback}:{...fallback,...row};
   return {...merged,reason:fallbackWins?(fallback.reason||row.reason||row.error):(row.reason||row.error||fallback.reason),error:row.error||fallback.error||null};
  });
  return [...combined,...pending.filter(row=>!seen.has(row.allyCode))];
 }
 function summary(kind){
  const matching=rows.filter(r=>r.status==='already-correct').length,blocked=rows.filter(r=>!awaitingRelink(r)&&!awaitingProof(r)&&(r.status==='blocked'||r.error)).length,confirmed=rows.filter(r=>r.status==='changed').length;
  const relink=rows.filter(awaitingRelink).length,verify=rows.filter(awaitingProof).length;
  const waiting=[...(relink?[`${relink} need relinking`]:[]),...(verify?[`${verify} need verification`]:[])];
  return kind==='preview'?`Checked ${rows.length} accounts · ${matching} already match${waiting.length?' · '+waiting.join(' · '):''} · ${blocked} blocked. Only ready accounts will change.`:`${confirmed} confirmed · ${matching} already matched and were skipped${waiting.length?' · '+waiting.join(' · '):''} · ${blocked} blocked.`;
 }
 function attach(){const target=dialog.querySelector('#accountviewcontrols');if(target&&!opener.isConnected)target.append(opener);}
 const observer=new MutationObserver(attach);observer.observe(dialog,{childList:true,subtree:true});attach();
 function draw(){
  const settings=snapshot?.settings||{};
  policy.textContent=settings.enabled&&settings.targetTime?`Saved default: ${settings.targetTime} UTC · ${settings.applyToNewAccounts?'Future linked accounts will sync automatically.':'Automatic sync for future accounts is off.'}`:'No automatic daily reset default is enabled.';
  const valid=validResetTime(time.value),jobActive=Boolean(snapshot?.job?.running),ready=previewTarget===time.value&&rows.some(r=>r.status==='change-ready');
  preview.disabled=working||busy||!valid;save.disabled=working||!loaded||!valid||!validatedTimes.has(time.value);apply.disabled=working||busy||!valid||!ready;disable.hidden=!settings.enabled;disable.disabled=working;
  time.disabled=working;future.disabled=working;
  preview.textContent=jobActive&&snapshot.job.path===ACTION+'preview'?'Checking accounts…':'Preview accounts';
  apply.textContent=jobActive&&snapshot.job.path===ACTION+'sync'?'Applying changes…':`Apply to differing accounts${ready?' ('+rows.filter(r=>r.status==='change-ready').length+')':''}`;
  const needsRelink=rows.some(awaitingRelink),needsProof=rows.some(awaitingProof);
  recovery.hidden=!needsRelink&&!needsProof;
  recovery.textContent=needsRelink?'Reopen each affected account in the official game, then use Link running game. Preview accounts verifies the saved change without using another time change.':needsProof?'Some saved requests still need verification. Preview accounts checks their saved results without sending another time change.':'';
  tableWrap.hidden=!rows.length;tbody.replaceChildren();
  rows.forEach((row,index)=>{
   const line=node('tr'),who=node('td'),name=privacyEnabled()?'Account '+(index+1):row.name;
   who.append(node('strong',name));if(!privacyEnabled()&&row.allyCode)who.append(node('small',row.allyCode));
   const status=row.status==='already-correct'?'Already correct · skipped':row.status==='change-ready'?'Ready to change':row.status==='changed'?'Changed and confirmed':awaitingRelink(row)?'Needs relinking · '+(row.reason||'Reopen this account in the official game, then Link running game and Preview.'):awaitingProof(row)?'Needs verification · '+(row.reason||'Preview the saved result before making another change.'):row.reason||row.error||row.status||'Not checked';
   line.dataset.state=row.status||'unknown';line.append(who,node('td',row.currentTime||'Not verified'),node('td',row.targetTime||time.value||'—'),node('td',Number.isInteger(row.changesRemaining)?String(row.changesRemaining):'—'),node('td',status));tbody.append(line);
  });
 }
 async function read({hydrate=false}={}){
  snapshot=await client.settings();loaded=true;
  if(hydrate&&!dirty){time.value=snapshot.settings?.targetTime||'';future.checked=snapshot.settings?.applyToNewAccounts!==false;if(snapshot.settings?.enabled&&validResetTime(time.value))validatedTimes.add(time.value);}
  if(hydrate){rows=withPending(resetPreviewRows(snapshot.job));previewTarget='';}
  draw();return snapshot;
 }
 function changed(){dirty=true;previewTarget='';rows=withPending([]);message.textContent='Preview accounts before applying this time. No game settings have changed.';draw();}
 time.addEventListener('input',changed);future.addEventListener('change',()=>{dirty=true;draw();});
 async function savePolicy(enabled=true){
  if(enabled&&(!validResetTime(time.value)||!validatedTimes.has(time.value)))throw Error('Preview a supported daily reset time before saving it as the default.');
  snapshot=await client.save({enabled,targetTime:time.value||snapshot?.settings?.targetTime||null,applyToNewAccounts:future.checked});
  loaded=true;dirty=false;draw();
 }
 async function waitForJob(kind,target){
  const ticket=++polling;
  for(let i=0;i<900;i++){
   await sleep(1000);if(destroyed||ticket!==polling)return;
   const current=await read();const job=current.job;
   if(!job||job.path!==ACTION+kind){
    if(i<2)continue;
    throw Error('Another activity is now showing in the run view. Preview again to read current account times before applying anything else.');
   }
   const checked=withPending(resetPreviewRows(job).filter(r=>r.targetTime===target||!r.targetTime&&r.error).map(r=>r.targetTime?r:{...r,targetTime:target}));
   if(checked.length){rows=checked;draw();}
   if(job.running)continue;
   rows=checked;previewTarget=kind==='preview'?target:'';
   if(rows.some(r=>['already-correct','change-ready','changed'].includes(r.status)||Number.isInteger(r.targetOffsetMinutes)))validatedTimes.add(target);
   message.textContent=summary(kind)+(job.error?' '+job.error:'');
   if(!rows.length)message.textContent=job.error||'No account results were returned. Refresh the preview before trying again.';
   return;
  }
  throw Error('The account check is still running. Its request will not be sent again automatically.');
 }
 async function run(kind){
  if(working)return;const target=time.value;
  if(!validResetTime(target)){message.textContent='Choose a daily reset time.';return;}
  if(kind==='sync'&&(previewTarget!==target||!rows.some(r=>r.status==='change-ready'))){message.textContent='Preview this time before applying it.';return;}
  working=true;message.textContent=kind==='preview'?'Reading each account’s native reset time and available changes…':'Saving the default, then updating only accounts with a different reset time…';draw();
  try{
   if(kind==='sync'){await savePolicy();previewTarget='';}
   await client.submit(kind,target);await waitForJob(kind,target);
  }catch(error){message.textContent=error.message||'The request could not be confirmed. Check its saved result before trying again.';}
  finally{working=false;draw();}
 }
 preview.onclick=()=>run('preview');apply.onclick=()=>run('sync');
 save.onclick=async()=>{if(working)return;working=true;draw();try{await savePolicy();message.textContent='Default saved. Existing accounts have not been changed; use Preview and Apply to update them.';}catch(error){message.textContent=error.message;}finally{working=false;draw();}};
 disable.onclick=async()=>{if(working)return;working=true;draw();try{await savePolicy(false);message.textContent='Automatic sync is off. Existing account times are unchanged.';}catch(error){message.textContent=error.message;}finally{working=false;draw();}};
 opener.onclick=async()=>{if(!modal.open)modal.showModal();message.textContent='Loading saved reset settings…';try{await read({hydrate:true});message.textContent=busy?'A run is active. You can edit and save the default now; preview and account changes wait until it finishes.':rows.length?summary(snapshot.job?.path===ACTION+'preview'?'preview':'sync'):'Choose a time, then preview which accounts need an update.';}catch(error){message.textContent=error.message;}};
 close.onclick=()=>modal.close();
 const onStatus=event=>{busy=Boolean(event.detail?.status?.busy||event.detail?.status?.maintenance?.requested);if(modal.open)draw();};
 const onPrivacy=()=>{if(modal.open)draw();};
 win.addEventListener('swgoh:resource-status',onStatus);win.addEventListener('swgoh:privacy-mode',onPrivacy);
 return {open:()=>opener.click(),destroy(){destroyed=true;polling++;observer.disconnect();win.removeEventListener('swgoh:resource-status',onStatus);win.removeEventListener('swgoh:privacy-mode',onPrivacy);opener.remove();modal.remove();}};
}
