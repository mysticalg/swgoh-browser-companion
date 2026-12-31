import {companionEndpoint} from './companion-endpoint.js';
import {privacyEnabled,registerPrivateAccounts} from './privacy-mode.js';
import {mountAccountAliasEditor,destroyAccountAliasEditor} from './account-aliases.js';
import './account-aliases.css';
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
    const key=JSON.stringify([pending,known,hidden,loaded]);
    if(key===last)return;
    last=key;
    find('strong').textContent=loaded?(pending.length?matched+' of '+pending.length+' saved here':known.length+' saved here'):'Checking…';
    if(hidden)message('Privacy mode hides names and disables export.');
    else if(find('.pc-message').textContent.startsWith('Privacy mode'))message('');
    const list=find('ul'),existing=new Map([...list.children].map(item=>[item.dataset.allyCode,item]));
    for(const [code,item] of existing)if(!pending.some(row=>row.allyCode===code)){destroyAccountAliasEditor(item);item.remove();}
    pending.forEach(({name,allyCode},i)=>{
      let item=existing.get(allyCode);
      if(!item){
        item=document.createElement('li');item.dataset.allyCode=allyCode;
        const identity=document.createElement('div');identity.className='pc-identity';
        const title=document.createElement('span');title.className='pc-name';
        const alias=document.createElement('span');alias.className='pc-alias';
        const code=document.createElement('small');code.className='pc-code';identity.append(title,alias,code);
        const state=document.createElement('b');state.className='pc-saved';item.append(identity,state);list.append(item);
      }
      const title=item.querySelector('.pc-name'),state=item.querySelector('.pc-saved'),alias=item.querySelector('.pc-alias');
      const found=saved.has(allyCode);
      const account=known.find(row=>row.allyCode===allyCode)||{name,allyCode};
      title.textContent=hidden?'Account '+(i+1):account.name||name;
      // Aliases are displayed beside player names only in the all-alts summary.
      // The settings editor still retains the saved value and any active draft.
      alias.textContent='';alias.hidden=true;
      const code=item.querySelector('.pc-code');code.textContent=hidden?'':allyCode.match(/.{3}/g).join('-');code.hidden=hidden;
      state.textContent=found?'Saved here':'Needs sign-in';
      item.classList.toggle('saved',found);
      mountAccountAliasEditor(item,{account,save:saveAlias,onSaved:({allyCode,alias})=>{
        const row=known.find(row=>row.allyCode===allyCode);if(row)row.alias=alias;
        registerPrivateAccounts(known);last='';draw();message('Alias saved.');
      }});
    });
  }
  async function saveAlias(allyCode,alias){
    const response=await fetch('/api/account-aliases',{method:'POST',headers:{'Content-Type':'application/json','X-Companion-Nonce':nonce},body:JSON.stringify({allyCode,alias})});
    const result=await response.json();if(!response.ok||result.allyCode!==allyCode||typeof result.alias!=='string')throw Error('Alias could not be saved');
    return result;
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
    known=(status.savedAccounts||[]).filter(row=>/^\d{9}$/.test(row.allyCode)).map(row=>({name:String(row.name||row.allyCode),allyCode:String(row.allyCode),...(Object.hasOwn(row,'alias')?{alias:row.alias}:{})}));
    if(nonce&&!tried){tried=true;sync('read');}
    queueMicrotask(draw);
  });
  tool('export').onclick=()=>{
    if(privacyEnabled()||!known.length)return;
    const payload=JSON.stringify({format:'swgoh-account-list-v1',accounts:known.map(({name,allyCode})=>({name,allyCode}))});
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
  window.addEventListener('swgoh:privacy-mode',()=>queueMicrotask(draw));
  draw();
  if(location.hash==='#account-transfer'){
    history.replaceState(null,'',location.pathname+location.search);
    document.querySelector('#account').click();
    dashboard.showView('connection');
  }
}
