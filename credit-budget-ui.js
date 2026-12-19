const FULL='balance',KEY='swgoh-credit-budgets-v1';
let latestProfile;
export function preference(saved,current,defaultValue){
 if(saved?.mode===FULL)return {mode:FULL,limit:Number(saved.limit)||0};
 if(saved?.mode==='limit'&&Number.isFinite(saved.limit)&&saved.limit>=0)return saved;
 // Preserve any existing mounted input that differs from its original default.
 return String(current)!==String(defaultValue)?{mode:'limit',limit:Number(current)||0}:{mode:FULL,limit:0};
}
function saved(){try{return JSON.parse(localStorage.getItem(KEY)||'{}');}catch{return {};}}
function save(key,value){try{const all=saved();all[key]=value;localStorage.setItem(KEY,JSON.stringify(all));}catch{}}
export function bindCreditBudget(input,currency){
 if(!input||input.dataset.creditBound)return;input.dataset.creditBound='true';input.dataset.creditCurrency=currency;
 const key=input.id||`shop-${currency}`,p=preference(saved()[key],input.value,input.defaultValue);
 const mode=document.createElement('select');mode.setAttribute('aria-label',`${input.id||'Shop '+currency} spending mode`);mode.innerHTML='<option value="balance">Full available balance</option><option value="limit">Custom limit</option>';mode.value=p.mode;
 const note=document.createElement('span');note.className='credit-balance-note';input.before(mode);input.after(note);input.value=p.limit;
 const update=()=>{input.dataset.budgetMode=mode.value;input.disabled=mode.value===FULL;save(key,{mode:mode.value,limit:Number(input.value)});if(latestProfile)updateCreditBudgets(latestProfile);input.dispatchEvent(new Event('creditbudgetchange'));};
 mode.onchange=update;input.addEventListener('input',update);update();
}
export function budgetValue(selector){const input=typeof selector==='string'?document.querySelector(selector):selector;return input?.dataset.budgetMode===FULL?FULL:Number(input?.value||0);}
export function shopBudgetValues(){return Object.fromEntries([...document.querySelectorAll('#shopbudgets input[data-currency]')].map(n=>[n.dataset.currency,budgetValue(n)]));}
export function updateCreditBudgets(profile){
 latestProfile=profile;
 for(const input of document.querySelectorAll('input[data-credit-bound]')){
  const balance=profile.currencies?.find(c=>c.type===Number(input.dataset.creditCurrency))?.quantity||0;
  input.nextElementSibling.textContent=input.dataset.budgetMode===FULL?` Currently ${balance.toLocaleString()} available; rechecked while running.`:'';
 }
 if(!document.querySelector('#creditpolicynotice')){const note=document.createElement('p');note.id='creditpolicynotice';note.textContent='Credits and ship credits default to full available balance. Custom limits are saved in this browser. Earlier versions did not save these limits: review any previous unsaved choices before running. Crystals and other currencies keep their separate limits.';document.querySelector('#accountprofile')?.prepend(note);}
}
