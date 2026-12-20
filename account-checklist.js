import {companionEndpoint} from './companion-endpoint.js';
import {privacyEnabled,registerPrivateAccounts} from './privacy-mode.js';
import './account-checklist.css';

export function mountAccountChecklist(dashboard) {
  const panel=document.querySelector('.accounts-dashboard-connection');
  if(!panel || !companionEndpoint().local) return;
  const box=document.createElement('section');
  box.className='pc-list';
  box.setAttribute('aria-label','Transfer account list');
  box.innerHTML=`
    <div class="pc-heading"><h3>Transfer account list</h3><strong></strong></div>
    <p>Export names and ally codes on one PC, then import the file on another. Sign-ins stay on the original PC.</p>
    <div class="pc-tools">
      <button type="button" data-pc="export">Export list</button>
      <button type="button" data-pc="import">Import list</button>
      <input type="file" accept=".json,application/json" hidden>
      <button type="button" data-pc="clear">Clear checklist</button>
    </div>
    <p class="pc-message" role="status" aria-live="polite"></p>
    <ul></ul>
    <div class="pc-next"><p>Sign in to a missing account in the official game, then link it here. The list updates after each link.</p>
      <button type="button" data-pc="link">Link running game</button>
    </div>`;
  panel.append(box);
  const find=selector=>box.querySelector(selector);
  const tool=action=>find('[data-pc="'+action+'"]');
  const message=text=>{find('.pc-message').textContent=text;};
  const input=find('input'), link=document.querySelector('#accountlink');
  let known=[], pending=[], nonce='', loaded=false, working=false, last='', busy=true;
  function draw() {
    const hidden=privacyEnabled();
    const saved=new Set(known.map(row=>row.allyCode));
    const matched=pending.filter(row=>saved.has(row.allyCode)).length;
    tool('export').disabled=working||hidden||!known.length;
    tool('import').disabled=working||!loaded;
    tool('clear').hidden=!pending.length;
    tool('clear').disabled=working;
    tool('link').disabled=working||busy||!link||link.disabled;
    find('.pc-next').hidden=matched===pending.length;
    const key=JSON.stringify([pending,[...saved],hidden,loaded]);
    if(key===last)return;
    last=key;
    find('strong').textContent=loaded?(pending.length?matched+' of '+pending.length+' saved here':known.length+' saved here'):'Checking…';
    if(hidden)message('Privacy mode hides names and disables export.');
    else if(find('.pc-message').textContent.startsWith('Privacy mode'))message('');
    const list=find('ul'); list.replaceChildren();
    pending.forEach(({name,allyCode},i)=>{
      const item=document.createElement('li'),title=document.createElement('span'),state=document.createElement('b');
      const found=saved.has(allyCode);
      title.textContent=hidden?'Account '+(i+1):name+' · '+allyCode.match(/.{3}/g).join('-');
      state.textContent=found?'Saved here':'Needs sign-in';
      item.classList.toggle('saved',found);
      item.append(title,state);list.append(item);
    });
  }
  async function sync(action,list) {
    if(working||!nonce)return;
    working=true;draw();
    try {
      const response=await fetch('/api/account-checklist',{method:'POST',headers:{'Content-Type':'application/json','X-Companion-Nonce':nonce},body:JSON.stringify({action,list})});
      if(!response.ok)throw Error('Could not update the checklist. Check the file or reopen the Companion.');
      const result=await response.json();
      pending=result.accounts; loaded=true;
      registerPrivateAccounts(pending);
      if(action==='merge')message('List imported. Existing saved accounts are unchanged.');
      if(action==='clear')message('Checklist cleared. Your saved accounts are unchanged.');
    }catch(e){message(e.message);}
    finally{working=false;draw();}
  }
  let tried=false;
  window.addEventListener('swgoh:resource-status',({detail:{status}})=>{
    nonce=status.nonce||nonce;
    busy=status.busy||status.maintenance?.requested||status.linkStatus?.running;
    known=(status.savedAccounts||[]).filter(row=>/^\d{9}$/.test(row.allyCode)).map(row=>({name:String(row.name||row.allyCode),allyCode:String(row.allyCode)}));
    if(nonce&&!tried){tried=true;sync('read');}
    queueMicrotask(draw);
  });
  tool('export').onclick=()=>{
    if(privacyEnabled()||!known.length)return;
    const payload=JSON.stringify({format:'swgoh-account-list-v1',accounts:known});
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([payload],{type:'application/json'}));
    a.download='SWGOH-account-list.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
    message('Exported '+known.length+' accounts with ally codes. Keep the list private.');
  };
  tool('import').onclick=()=>input.click();
  input.onchange=async()=>{
    const file=input.files[0]; input.value='';
    if(!file)return;
    try {
      if(file.size>32768)throw Error();
      const data=JSON.parse(await file.text());
      await sync('merge',data);
    }catch{message('Choose a valid Companion account list under 32 KB.');}
  };
  tool('clear').onclick=()=>{if(confirm('Clear the imported checklist? Saved accounts will stay on this PC.'))sync('clear');};
  tool('link').onclick=()=>{if(!busy&&!link.disabled)link.click();};
  document.querySelector('#accountprivacymode')?.addEventListener('change',()=>queueMicrotask(draw));
  draw();
  if(location.hash==='#account-transfer'){
    history.replaceState(null,'',location.pathname+location.search);
    document.querySelector('#account').click();
    dashboard.showView('connection');
  }
}
