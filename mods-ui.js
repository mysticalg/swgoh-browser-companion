const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
let lastPreview,lastSale,current,send;
const selected=new Set();
export function renderMods(data,request){
 current=data;send=request;let box=document.querySelector('#modcontrols');
 if(!box){
  box=el('section');box.id='modcontrols';box.className='activitycard';
  box.innerHTML='<h3>Smart mod review</h3><p>Review first. No automatic sales. Equipped, locked, six-dot, unknown and unfinished mods are always protected. Low-speed specialist builds can still be valuable.</p><details class="helperdrawer"><summary>Editable quality rules</summary><label>Keep speed secondary at or above <input id="modspeed" type="number" min="0" max="100" value="10"></label><label>Keep offense % secondary at or above <input id="modoffense" type="number" min="0" max="100" step="0.1" value="3"></label><label>Keep health / protection / defense % secondary at or above <input id="modsurvival" type="number" min="0" max="100" step="0.1" value="3"></label><label><input id="modspecialist" type="checkbox" checked> Protect specialist primaries and coherent low-speed roles</label><p>Five-dot speed mods with slicing potential are kept. Damage, survival, potency and tenacity synergies also qualify for keeping. Changing rules requires a new review.</p></details><button id="modreview">Review mod quality</button><p id="modsummary"></p><label>Show <select id="modfilter"><option value="candidate">Sale candidates</option><option value="all">All mods and reasons</option><option value="protected">Protected mods</option><option value="keep">Quality / specialist keeps</option></select></label><button id="modselect">Select up to 50 visible candidates</button><button id="modclear">Clear selection</button><div id="modlist"></div><p id="modselection"></p><label><input type="checkbox" id="modconfirm"> I reviewed the selected mods and understand sales cannot be undone.</label><button id="modsell" disabled>Sell selected reviewed mods</button><div id="modresult" role="status"></div>';
  document.querySelector('#activities').append(box);
  box.querySelector('#modreview').onclick=()=>request('/api/action/mods.preview',{minSpeed:Number(box.querySelector('#modspeed').value),offensePercent:Number(box.querySelector('#modoffense').value),survivalPercent:Number(box.querySelector('#modsurvival').value),protectSpecialists:box.querySelector('#modspecialist').checked});
  box.querySelector('#modfilter').onchange=draw;
  box.querySelector('#modselect').onclick=()=>{for(const m of visible())if(m.status==='candidate'&&selected.size<50)selected.add(m.id);draw();};
  box.querySelector('#modclear').onclick=()=>{selected.clear();draw();};
  box.querySelector('#modconfirm').onchange=controls;
  for(const input of box.querySelectorAll('details input'))input.onchange=()=>{lastPreview=null;selected.clear();box.querySelector('#modconfirm').checked=false;draw();};
  box.querySelector('#modsell').onclick=()=>{
   if(!lastPreview||!selected.size||!box.querySelector('#modconfirm').checked)return;
   if(!window.confirm(`Permanently sell ${selected.size} reviewed mods? This cannot be undone.`))return;
   const payload={token:lastPreview.token,ids:[...selected],confirm:'SELL REVIEWED MODS'};
   selected.clear();box.querySelector('#modconfirm').checked=false;lastPreview=null;send('/api/action/mods.sell',payload);draw();
  };
 }
 const preview=data.actionResults?.['mods.preview'];
 if(preview?.token&&preview.token!==box._seenPreviewToken){box._seenPreviewToken=preview.token;lastPreview=preview;selected.clear();box.querySelector('#modconfirm').checked=false;draw();}
 const sale=data.actionResults?.['mods.sell'];
 if(JSON.stringify(sale)!==lastSale){lastSale=JSON.stringify(sale);if(sale){const result=box.querySelector('#modresult');result.replaceChildren();if(sale.error)result.append(el('p',sale.error));for(const r of sale.results||[])result.append(el('p',`${r.id}: ${r.status} — ${r.reason}`));if(sale.soldCount!==undefined)result.append(el('p',`${sale.soldCount} sales verified. Review again before another batch.`));}}
 controls();
}
function visible(){const filter=document.querySelector('#modfilter').value;return (lastPreview?.mods||[]).filter(m=>filter==='all'||m.status===filter);}
function controls(){const box=document.querySelector('#modcontrols');if(!box)return;const valid=lastPreview&&Date.now()/1000<lastPreview.expiresAt&&!current.busy;box.querySelector('#modreview').disabled=current.busy;box.querySelector('#modselect').disabled=!valid;box.querySelector('#modsell').disabled=!valid||!selected.size||!box.querySelector('#modconfirm').checked;box.querySelector('#modselection').textContent=`${selected.size} selected · ${Math.trunc((lastPreview?.mods||[]).filter(m=>selected.has(m.id)).reduce((n,m)=>n+m.sellCredits,0)).toLocaleString()} quoted credits${lastPreview&&!valid&&!current.busy?' · Preview expired: review again':''}`;}
function draw(){const box=document.querySelector('#modcontrols');if(!box)return;box.querySelector('#modsummary').textContent=lastPreview?`${lastPreview.mods.length} total mods · ${lastPreview.candidateCount} sale candidates. ${lastPreview.note}`:'Choose your rules, then review. No mods have been sold by a review.';const list=box.querySelector('#modlist');list.replaceChildren();for(const m of visible()){
 const row=el('details');row.className='helperdrawer';const summary=el('summary',`${m.status.toUpperCase()} · ${m.dots}-dot ${m.set} ${m.slot} · L${m.level} tier ${m.tier} · speed +${m.speed}`);row.append(summary);
 if(m.status==='candidate'){const label=el('label','Select for sale '),check=el('input');check.type='checkbox';check.checked=selected.has(m.id);check.disabled=current.busy;check.onchange=()=>{if(check.checked&&selected.size>=50){check.checked=false;return;}check.checked?selected.add(m.id):selected.delete(m.id);box.querySelector('#modconfirm').checked=false;controls();};label.append(check);row.append(label);}
 row.append(el('p',`ID ${m.id} · Primary ${m.primary.name}: ${m.primary.value} · ${m.sellCredits.toLocaleString()} quoted credits`),el('p',m.secondary.map(s=>`${s.name}: ${s.value} (${s.rolls} rolls)`).join(' · ')));
 for(const reason of m.reasons)row.append(el('p',reason));list.append(row);
 }controls();}
