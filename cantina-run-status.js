const code=value=>String(value||'').replace(/\D/g,'');
function accountProgress(row,active){
 const attention=Boolean(row.error)||/needs attention|unconfirmed|stopped|^failed|cancelled/i.test(row.current||''),done=/^(?:finished|completed)(?:$|\s*[·:])/i.test(row.current||'');
 const stage=row.operationProgress?.stage||row.stage||row.progress?.stage;
 const percent=stage&&Number.isFinite(stage.completed)&&Number.isFinite(stage.total)&&stage.total>0?Math.max(0,Math.min(100,stage.completed/stage.total*100)):null;
 return row.waitingForFreeAttempts?{text:row.current||'Waiting for free Coliseum attempts',state:'waiting',percent:null}:{text:attention?`Needs attention · ${row.error||row.current}`:row.current||'Waiting',state:attention?'attention':done?'complete':active?'running':'idle',percent};
}
export function cantinaRunView(status){
 const run=status.multiRun,rows=Array.isArray(run?.accounts)?run.accounts:[],frame=status.operationProgress||{},active=Boolean(status.busy||run?.running),accounts=new Map();
 for(const row of rows){const key=code(row.allyCode);if(key.length!==9)continue;accounts.set(key,accountProgress(row,Boolean(run.running)));}
 const selected=Object.entries(status.accountRuns||{}).filter(([,owner])=>owner?.running===true);
 for(const [ownerCode,owner] of selected){
  const key=code(ownerCode);if(key.length!==9)continue;
  const ownedRows=Array.isArray(owner.accounts)&&owner.accounts.length?owner.accounts:[{}];
  for(const row of ownedRows){
   if(!row||typeof row!=='object'||Array.isArray(row))continue;
   if(row.allyCode&&code(row.allyCode)!==key)continue;
   const owned={...row,current:row.current||owner.current,error:row.error||owner.error,operationProgress:row.operationProgress||owner.operationProgress,stage:row.stage||owner.stage};
   accounts.set(key,{...accountProgress(owned,true),source:'account-run'});
  }
 }
 // The foreground profile is a display selection, not the owner of a saved-
 // account job. A malformed active owner also blocks this legacy fallback.
 if(!rows.length&&!selected.length&&status.profile?.allyCode){const stage=frame.stage,percent=stage&&Number.isFinite(stage.completed)&&Number.isFinite(stage.total)&&stage.total>0?Math.max(0,Math.min(100,stage.completed/stage.total*100)):null;const held=status.accountRuns?.[code(status.profile.allyCode)]?.accounts?.[0],pending=(status.profile.dailies||[]).some(q=>q.id?.startsWith('daily_coliseum_battle_')&&!q.claimed&&q.current<q.target);accounts.set(code(status.profile.allyCode),held?.waitingForFreeAttempts&&pending?{text:held.current,state:'waiting',percent:null}:{text:frame.error?`Needs attention · ${frame.error}`:frame.current||'Working',state:frame.error?'attention':active?'running':'idle',percent});}
 const completed=[...accounts.values()].filter(row=>row.state==='complete').length,total=rows.length;
 const denominator=frame.stage&&Number.isFinite(frame.stage.completed)&&Number.isFinite(frame.stage.total)&&frame.stage.total>0?frame.stage:null;
 const percent=total?completed/total*100:denominator?Math.max(0,Math.min(100,denominator.completed/denominator.total*100)):null;
 const waiting=[...accounts.values()].some(row=>row.state==='waiting');
 const attention=[...accounts.values()].some(row=>row.state==='attention')||Boolean(frame.error)&&!waiting,complete=!active&&!waiting&&(total?completed===total:frame.percent===100);
 const text=total?`${completed}/${total} accounts finished${percent!==null?` (${Math.round(percent)}%)`:''}`:denominator?`Planned stages ${denominator.completed}/${denominator.total} (${Math.round(percent)}%)`:'Working · total not known';
 return {accounts,visible:active||attention||complete||waiting,state:attention?'attention':waiting&&!active?'waiting':complete?'complete':active?'running':'idle',percent:waiting&&!active?null:complete?100:percent,text:waiting&&!active?'Waiting for free Coliseum reset':text,current:frame.current||frame.path?.at(-1)||''};
}
export function mountCantinaRunStatus(root=document){
 const panel=document.createElement('aside');panel.id='cantinarunstatus';panel.hidden=true;panel.setAttribute('aria-label','Companion run progress');const label=document.createElement('strong'),task=document.createElement('span'),bar=document.createElement('progress');bar.max=100;panel.append(label,task,bar);root.body.append(panel);let latest=null;
 function paint(){if(!latest)return;const view=cantinaRunView(latest);panel.hidden=!view.visible;panel.dataset.state=view.state;label.textContent=view.state==='attention'?`Needs attention · ${view.text}`:view.state==='complete'?'Run completed':view.text;task.textContent=view.current;bar.setAttribute('aria-label',view.text);if(view.percent===null)bar.removeAttribute('value');else bar.value=view.percent;
  for(const anchor of root.querySelectorAll('[data-cantina-account]')){const row=view.accounts.get(anchor.dataset.cantinaAccount);let node=anchor.querySelector('.cantinaaccounttask');if(!row||row.state==='idle'){node?.remove();continue;}if(!node){node=document.createElement('span');node.className='cantinaaccounttask';anchor.append(node);}node.dataset.state=row.state;const text=row.text+(row.percent!==null?` · planned stages ${Math.round(row.percent)}%`:'');node.title=text;node.setAttribute('aria-label',text);const caption=document.createElement('span');caption.className='cantinaaccounttasklabel';caption.textContent=row.state==='attention'?'Needs attention':text;node.replaceChildren(caption);const smallBar=document.createElement('progress');smallBar.max=100;smallBar.setAttribute('aria-label',row.percent===null?'Account task progress: total not known':`Account planned stages ${Math.round(row.percent)}%`);if(row.state==='complete')smallBar.value=100;else if(row.percent!==null)smallBar.value=row.percent;node.append(smallBar);}
 }
 const listener=event=>{latest=event.detail?.status;paint();};window.addEventListener('swgoh:resource-status',listener);const observer=new MutationObserver(paint);const labels=root.querySelector('#labels');if(labels)observer.observe(labels,{childList:true});return {destroy(){observer.disconnect();window.removeEventListener('swgoh:resource-status',listener);panel.remove();}};
}
