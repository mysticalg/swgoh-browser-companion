import {privacyEnabled} from './privacy-mode.js';

const mounted=new WeakMap();
export const accountLabel=(account,{alias:showAlias=false}={})=>{
 const name=account?.name||'SWGoH account',alias=typeof account?.alias==='string'?account.alias.trim():'';
 return showAlias&&alias&&alias!==name?`${name} · ${alias}`:name;
};
export const summaryAccountLabel=account=>accountLabel(account,{alias:true});

/** This owner survives resource polling and keeps an in-progress edit intact. */
export function mountAccountAliasEditor(parent,options){
 let owner=mounted.get(parent);
 if(owner){owner.update(options);return owner;}
 const doc=parent.ownerDocument,root=doc.createElement('div');root.className='accountalias';
 const edit=doc.createElement('button');edit.type='button';edit.className='accountaliasedit';edit.textContent='Edit alias';
 const form=doc.createElement('form');form.hidden=true;
 const label=doc.createElement('label');label.textContent='Alias (Gmail or label)';
 const input=doc.createElement('input');input.type='text';input.maxLength=256;input.autocomplete='off';input.spellcheck=false;input.dataset.persist='false';label.append(input);
 const save=doc.createElement('button');save.type='submit';save.textContent='Save';
 const cancel=doc.createElement('button');cancel.type='button';cancel.textContent='Cancel';
 const note=doc.createElement('span');note.setAttribute('role','status');
 form.append(label,save,cancel,note);root.append(edit,form);
 const anchor=parent.querySelector(':scope > .altbalancecardhead');if(anchor)anchor.after(root);else parent.append(root);
 let current=options,code='',saving=false;
 const close=()=>{form.hidden=true;edit.hidden=false;input.value='';note.textContent='';};
 const privacy=()=>{root.hidden=privacyEnabled()||!Object.hasOwn(current.account||{},'alias');if(privacyEnabled())close();};
 owner={update(next){
  const changed=code!==next.account?.allyCode;current=next;code=next.account?.allyCode||'';
  if(changed)close();
  edit.setAttribute('aria-label','Edit account alias');privacy();
 }};
 edit.onclick=()=>{if(privacyEnabled())return;input.value=current.account?.alias||'';form.hidden=false;edit.hidden=true;note.textContent='';input.focus();input.select();};
 cancel.onclick=close;
 form.onsubmit=async event=>{
  event.preventDefault();if(saving||privacyEnabled())return;
  const target=code;saving=true;save.disabled=true;cancel.disabled=true;note.textContent='Saving…';
  try{
   const value=await current.save(target,input.value);
   if(code!==target)return;
   current.account.alias=value.alias;close();current.onSaved?.(value);
  }catch{if(code===target)note.textContent='Could not save. Please try again.';}
  finally{saving=false;save.disabled=false;cancel.disabled=false;}
 };
 const privacyListener=()=>privacy();window.addEventListener('swgoh:privacy-mode',privacyListener);
 owner.destroy=()=>{window.removeEventListener('swgoh:privacy-mode',privacyListener);root.remove();mounted.delete(parent);};
 mounted.set(parent,owner);owner.update(options);return owner;
}

export function destroyAccountAliasEditor(parent){mounted.get(parent)?.destroy();}
