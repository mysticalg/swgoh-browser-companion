const PREFIX='swgoh-ui-setting-v1:';
const SELECTOR='input[type="checkbox"],input[type="radio"],input[type="number"],input[type="range"],input[type="search"],select,textarea';
const SERVER_OWNED=new Set(['shipmentwatch']);

function keyFor(control){
 if(control.dataset.persistKey)return PREFIX+control.dataset.persistKey;
 if(control.type==='radio'&&control.name)return PREFIX+'radio-'+control.name;
 if(control.id)return PREFIX+control.id;
 if(control.dataset.currency)return PREFIX+'currency-'+control.dataset.currency;
 return '';
}

function eligible(control){
 if(!(control instanceof HTMLElement)||!control.matches(SELECTOR)||control.dataset.persist==='false')return false;
 if(control.closest('#operationdock')||SERVER_OWNED.has(control.id))return false;
 return Boolean(keyFor(control));
}

function restore(control){
 if(!eligible(control))return;
 try{
  const raw=localStorage.getItem(keyFor(control));
  if(raw===null)return;
  if(control.type==='checkbox')control.checked=raw==='true';
  else if(control.type==='radio')control.checked=control.value===raw;
  else if(control instanceof HTMLSelectElement&&control.multiple){
   const selected=new Set(JSON.parse(raw));
   for(const option of control.options)option.selected=selected.has(option.value);
  }else if(control instanceof HTMLSelectElement){
   if([...control.options].some(option=>option.value===raw))control.value=raw;
  }else{
   const previous=control.value;
   control.value=raw;
   if(control.validity&&!control.validity.valid)control.value=previous;
  }
 }catch{}
}

function save(control){
 if(!eligible(control))return;
 try{
  const value=control.type==='checkbox'?String(control.checked):control.type==='radio'?control.checked?control.value:null:control instanceof HTMLSelectElement&&control.multiple?JSON.stringify([...control.selectedOptions].map(option=>option.value)):control.value;
  if(value!==null)localStorage.setItem(keyFor(control),value);
 }catch{}
}

function restoreTree(node){
 if(!(node instanceof Element))return;
 if(node.matches(SELECTOR))restore(node);
 for(const control of node.querySelectorAll(SELECTOR))restore(control);
 const owner=node.closest('select');
 if(owner)restore(owner);
}

restoreTree(document.documentElement);
document.addEventListener('input',event=>save(event.target),true);
document.addEventListener('change',event=>save(event.target),true);
new MutationObserver(records=>{
 for(const record of records)for(const node of record.addedNodes)restoreTree(node);
}).observe(document.documentElement,{childList:true,subtree:true});
