import {activityViewScope,viewActivityRequest} from './account-scope.js';
function submit(path,payload){
 const scope=activityViewScope(current);
 if(current.busy||scope.all||!scope.valid)return;
 const bound=viewActivityRequest(path,payload,current);
 if(bound)send(bound.path,bound.payload,false);
}
const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
let lastPreview,lastSale,current,send;
const selected=new Set();
export function renderMods(data,request){
 current=data;send=request;let box=document.querySelector('#modcontrols');
 if(!box){
  box=el('section');box.id='modcontrols';box.className='activitycard';
  box.innerHTML='<h3>Smart mod review</h3><p>These rules also apply to Smart Complete. Sales require level 12 and four revealed stats. Locked, equipped and six-dot mods stay protected.</p><details class="helperdrawer"><summary>Editable quality rules</summary><div class="modkeepgrid"><label>Minimum speed <input id="modspeed" type="number" min="0" max="100" value="10"></label><label>Minimum offense % <input id="modoffense" type="number" min="0" max="100" step="0.1" value="3"></label><label>Minimum survival % <input id="modsurvival" type="number" min="0" max="100" step="0.1" value="3"></label><label class="specialist"><input id="modspecialist" type="checkbox" checked> Protect specialist primaries and coherent low-speed roles</label></div><p>Thresholds apply to secondary stats. Survival includes health, protection and defense. Five-dot mods with speed that can improve through slicing are kept. Review again after changing rules.</p></details><button id="modreview">Review mod quality</button><p id="modsummary"></p><div class="modreviewactions"><label>Show <select id="modfilter"><option value="candidate">Sale candidates</option><option value="all">All mods and reasons</option><option value="protected">Protected mods</option><option value="keep">Quality / specialist keeps</option></select></label><button id="modselect">Select up to 50 visible candidates</button><button id="modclear">Clear selection</button></div><div id="modlist"></div><p id="modselection"></p><label class="modsalecheck"><input type="checkbox" id="modconfirm" data-persist="false"> I reviewed the selected mods and understand sales cannot be undone.</label><button id="modsell" disabled>Sell selected reviewed mods</button><div id="modresult" role="status"></div>';
  // Mods opens the inventory panel. Keeping its review under Activities
  // made the buttons invisible whenever this shortcut was selected.
  (document.querySelector('#inventorypanel')||document.querySelector('#activities')).append(box);
  box.querySelector('#modreview').onclick=()=>submit('/api/action/mods.preview',{minSpeed:Number(box.querySelector('#modspeed').value),offensePercent:Number(box.querySelector('#modoffense').value),survivalPercent:Number(box.querySelector('#modsurvival').value),protectSpecialists:box.querySelector('#modspecialist').checked});
  box.querySelector('#modfilter').onchange=draw;
  box.querySelector('#modselect').onclick=()=>{for(const m of visible())if(m.status==='candidate'&&selected.size<50)selected.add(m.id);box.querySelector('#modconfirm').checked=false;draw();};
  box.querySelector('#modclear').onclick=()=>{selected.clear();box.querySelector('#modconfirm').checked=false;draw();};
  box.querySelector('#modconfirm').onchange=controls;
  for(const input of box.querySelectorAll('details input'))input.onchange=()=>{lastPreview=null;selected.clear();box.querySelector('#modconfirm').checked=false;draw();};
  box.querySelector('#modsell').onclick=()=>{
   if(!lastPreview||!selected.size||!box.querySelector('#modconfirm').checked)return;
   if(!window.confirm(`Permanently sell ${selected.size} reviewed mods? This cannot be undone.`))return;
   const payload={token:lastPreview.token,ids:[...selected],confirm:'SELL REVIEWED MODS'};
   selected.clear();box.querySelector('#modconfirm').checked=false;lastPreview=null;submit('/api/action/mods.sell',payload);draw();
  };
 }
 const scope=activityViewScope(data);
 if(box._modAccount!==scope.code){
  lastSale=lastPreview=null;selected.clear();box._modAccount=scope.code;box._seenPreviewToken=null;
  box.querySelector('#modconfirm').checked=false;box.querySelector('#modresult').replaceChildren();draw();
 }
 if(scope.all||!scope.valid)box.querySelector('#modsummary').textContent='Choose one saved account to review its mods.';
 const preview=scope.all?null:data.actionResults?.['mods.preview'];
 if(preview?.error)box.querySelector('#modsummary').textContent=preview.error;
 if(preview?.token&&preview.token!==box._seenPreviewToken){box._seenPreviewToken=preview.token;lastPreview=preview;selected.clear();box.querySelector('#modconfirm').checked=false;draw();}
 const sale=data.actionResults?.['mods.sell'];
 if(JSON.stringify(sale)!==lastSale){lastSale=JSON.stringify(sale);if(sale){const result=box.querySelector('#modresult');result.replaceChildren();if(sale.error)result.append(el('p',sale.error));for(const r of sale.results||[])result.append(el('p',`${r.id}: ${r.status} — ${r.reason}`));if(sale.soldCount!==undefined)result.append(el('p',`${sale.soldCount} sales verified. Review again before another batch.`));}}
 controls();
}
function visible(){const filter=document.querySelector('#modfilter').value;return (lastPreview?.mods||[]).filter(m=>filter==='all'||m.status===filter);}
function controls(){const box=document.querySelector('#modcontrols');if(!box)return;const valid=lastPreview&&Date.now()/1000<lastPreview.expiresAt&&!current.busy;const scope=activityViewScope(current);box.querySelector('#modreview').disabled=current.busy||scope.all||!scope.valid;box.querySelector('#modconfirm').disabled=!valid||!selected.size;box.querySelector('#modselect').disabled=!valid;box.querySelector('#modsell').disabled=!valid||!selected.size||!box.querySelector('#modconfirm').checked;box.querySelector('#modselection').textContent=`${selected.size} selected · ${Math.trunc((lastPreview?.mods||[]).filter(m=>selected.has(m.id)).reduce((n,m)=>n+m.sellCredits,0)).toLocaleString()} quoted credits${lastPreview&&!valid&&!current.busy?' · Preview expired: review again':''}`;}
function draw(){const box=document.querySelector('#modcontrols');if(!box)return;box.querySelector('#modsummary').textContent=lastPreview?`${lastPreview.mods.length} total mods · ${lastPreview.candidateCount} sale candidates. ${lastPreview.note}`:'Review quality to see keep and sale reasons. This step only reads your inventory.';const list=box.querySelector('#modlist');list.replaceChildren();for(const m of visible()){
 const row=el('details');row.className='helperdrawer';const summary=el('summary',`${m.status.toUpperCase()} · ${m.dots}-dot ${m.set} ${m.slot} · L${m.level} tier ${m.tier} · speed +${m.speed}`);row.append(summary);
 if(m.status==='candidate'){const label=el('label','Select for sale '),check=el('input');check.type='checkbox';check.checked=selected.has(m.id);check.disabled=current.busy;check.onchange=()=>{if(check.checked&&selected.size>=50){check.checked=false;return;}check.checked?selected.add(m.id):selected.delete(m.id);box.querySelector('#modconfirm').checked=false;controls();};label.append(check);row.append(label);}
 row.append(el('p',`Primary ${m.primary.name} ${m.primary.value} · ${m.sellCredits.toLocaleString()} quoted credits`),el('p',m.secondary.map(s=>`${s.name} ${s.value} (${s.rolls} rolls)`).join(' · ')));
 if(m.secondary.length<4)row.append(el('p',`${4-m.secondary.length} hidden · next reveal at level ${Math.min(12,(Math.floor(m.level/3)+1)*3)}`));
 for(const reason of m.reasons)row.append(el('p',reason));list.append(row);
 }controls();}
