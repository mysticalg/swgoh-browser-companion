const owners=new WeakMap();
const code=row=>String(row?.allyCode||'');
const label=row=>row.alias?`${row.name} · ${row.alias}`:row.name||'Saved account';

export function selectedAltRequest(data,codes,payload){
 const saved=new Set((data.savedAccounts||[]).map(code));
 if(!Array.isArray(codes)||!codes.length||codes.some(value=>!saved.has(value)))return null;
 return {path:'/api/accounts/selected',payload:{path:'/api/action/smart.run',payload,allyCodes:[...new Set(codes)]}};
}

export function renderSmartAltSelection(box,data,changed){
 let owner=owners.get(box);
 if(!owner){
  const doc=box.ownerDocument,root=doc.createElement('fieldset');root.id='smartaltselection';root.className='smartaltselection';
  const legend=doc.createElement('legend');legend.textContent='Smart Complete accounts';
  const mode=doc.createElement('select');mode.setAttribute('aria-label','Smart Complete accounts');mode.dataset.persist='false';
  for(const [value,text] of [['page','Current view'],['selected','Selected alts'],['all','All saved accounts']]){const option=doc.createElement('option');option.value=value;option.textContent=text;mode.append(option);}
  const list=doc.createElement('div');list.className='smartaltchoices';list.setAttribute('aria-label','Select alts');
  const status=doc.createElement('p');status.className='inboxnote';status.setAttribute('role','status');
  root.append(legend,mode,list,status);box.querySelector('#smartactionscope').after(root);
  owner={root,mode,list,status,selected:new Set(),view:null,key:null,changed};owners.set(box,owner);
  mode.onchange=()=>owner.changed();
 }
 owner.changed=changed;
 const view=data.allAccounts?'all':data.viewAccountCode||data.profile?.allyCode||'';
 if(owner.view!==null&&owner.view!==view)owner.mode.value='page';
 owner.view=view;
 const rows=data.savedAccounts||[],known=new Set(rows.map(code));
 owner.selected=new Set([...owner.selected].filter(value=>known.has(value)));
 const key=JSON.stringify(rows.map(row=>[code(row),row.name,row.alias]));
 if(owner.key!==key){
  owner.list.replaceChildren();
  for(const row of rows){
   const node=box.ownerDocument.createElement('label'),input=box.ownerDocument.createElement('input'),text=box.ownerDocument.createElement('span');
   input.type='checkbox';input.value=code(row);input.checked=owner.selected.has(input.value);input.dataset.persist='false';
   input.onchange=()=>{input.checked?owner.selected.add(input.value):owner.selected.delete(input.value);owner.changed();};
   text.textContent=label(row);node.append(input,text);owner.list.append(node);
  }
  owner.key=key;
 }
 const selected=owner.mode.value==='selected',all=owner.mode.value==='all';
 owner.root.hidden=rows.length<2&&owner.mode.value==='page';owner.list.hidden=!selected;
 owner.status.hidden=!selected;
 const codes=selected?[...owner.selected]:all?rows.map(code):null;
 const names=rows.filter(row=>codes?.includes(code(row))).map(label);
 owner.status.textContent=codes?.length?`${codes.length} selected · ${names.join(', ')}`:'Choose at least one alt.';
 owner.mode.options[0].textContent=data.allAccounts?'Current view · all saved accounts':`Current account · ${data.profile?.name||'select an account'}`;
 return {active:selected||all,codes,valid:Boolean(codes?.length),name:all?'all saved accounts':`${codes?.length||0} selected alts`,names};
}

export function smartAltRequest(box,data,payload){
 const owner=owners.get(box);
 if(!owner||owner.mode.value==='page')return undefined;
 const codes=owner.mode.value==='all'?(data.savedAccounts||[]).map(code):[...owner.selected];
 return selectedAltRequest(data,codes,payload);
}
