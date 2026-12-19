const code=value=>String(value||'').replace(/\D/g,'');
const array=value=>Array.isArray(value)?value:[];
const number=value=>typeof value==='number'&&Number.isSafeInteger(value)&&value>=0?value:null;
const stamp=row=>Math.max(Number(row?.balanceSyncedAt)||0,Number(row?.syncedAt)||0);
const verified=row=>row&&!row.error&&/^\d{9}$/.test(code(row.allyCode))&&(stamp(row)>0||typeof row.balanceRevision==='string'&&row.balanceRevision.length>0||typeof row.snapshotRevision==='string'&&row.snapshotRevision.length>0);
export const CANTINA_RESOURCES=Object.freeze([
 {key:'regular',kind:'energy',id:1,label:'Regular energy',short:'REG',icon:'icon_energy_pve'},
 {key:'fleet',kind:'energy',id:3,label:'Fleet energy',short:'FLT',icon:'icon_energy_ship_pve'},
 {key:'cantina',kind:'energy',id:5,label:'Cantina energy',short:'CAN',icon:'icon_energy_cantina'},
 {key:'mod',kind:'energy',id:6,label:'Mod energy',short:'MOD',icon:'icon_energy_mod'},
 {key:'conquest',kind:'energy',id:7,label:'Conquest energy',short:'CON',icon:'icon_energy_pathofconquest'},
 {key:'tickets',kind:'currency',id:15,label:'Sim tickets',short:'SIM',icon:'grind_ticket'},
 {key:'crystals',kind:'currency',id:2,label:'Crystals',short:'CRY',icon:'crystals'},
 {key:'credits',kind:'currency',id:1,label:'Credits',short:'CR',icon:'goldcreditbar'},
 {key:'ship-materials',kind:'currency',id:19,label:'Ship building materials',short:'SHIP',icon:'icon_ship_currency_lg'},
]);

/** Pure projection of the existing status feed; no polling or state mutation. */
export function cantinaResourceModel(status={},options={}){
 const all=options.all??status.allAccounts??false;
 const selected=code(options.accountCode||status.viewAccountCode||options.selectedProfile?.allyCode||status.profile?.allyCode);
 const saved=[...new Set(array(status.savedAccounts).map(row=>code(row?.allyCode)).filter(value=>/^\d{9}$/.test(value)))];
 const expected=all?saved:selected?[selected]:[];
 const candidates=[status.profile,...array(status.accountBalances?.accounts),...array(status.multiRun?.accounts),options.selectedProfile].filter(verified);
 const accounts=new Map();
 for(const account of expected){const rows=candidates.filter(row=>code(row.allyCode)===account).map((row,index)=>({row,index})).sort((a,b)=>stamp(b.row)-stamp(a.row)||b.index-a.index);accounts.set(account,rows);}
 const resources=CANTINA_RESOURCES.map(definition=>{
  let total=0,cap=0,known=0,capCount=0;const missing=[],times=[];
  for(const account of expected){
   const field=definition.kind==='energy'?'energy':'currencies',source=accounts.get(account).find(({row})=>Array.isArray(row[field]))?.row;
   const item=source?.[field].find(row=>row&&Number(row.type)===definition.id),amount=number(definition.kind==='energy'?item?.current:item?.quantity);
   if(amount===null){missing.push(account);continue;}total+=amount;known++;times.push(stamp(source));
   const maximum=number(item?.maximum??item?.cap);if(maximum!==null){cap+=maximum;capCount++;}
  }
  const complete=expected.length>0&&known===expected.length,capKnown=complete&&capCount===expected.length;
  return {...definition,amount:known?total:null,maximum:capKnown?cap:null,knownAccounts:known,expectedAccounts:expected.length,complete,capKnown,capStatus:capKnown?'known':capCount?'mixed':definition.kind==='energy'?'unknown':'not-applicable',missingAccounts:missing,oldestSyncedAt:times.length?Math.min(...times):null};
 });
 return {all:Boolean(all),accountCode:all?'':selected,expectedAccounts:expected.length,resources};
}

/** Mount once; call update(status,{all,accountCode,selectedProfile}) from show(). */
export function mountCantinaResourceHud({host=document.body,iconFactory,eventTarget=window,eventName='swgoh:resource-status'}={}){
 const root=document.createElement('aside');root.className='cantina-resource-hud';root.setAttribute('aria-label','Cantina account resources');root.setAttribute('role','region');
 const scope=document.createElement('span');scope.className='cantina-resource-scope';root.append(scope);const grid=document.createElement('div');grid.className='cantina-resource-grid';root.append(grid);host.append(root);
 const nf=new Intl.NumberFormat('en-GB');let signature='',destroyed=false,available=false,visible=true;
 function update(status,options={}){
  if(destroyed)return;const model=cantinaResourceModel(status,options),next=JSON.stringify(model);if(next===signature)return;signature=next;
  scope.textContent=model.all?`All alts · ${model.expectedAccounts}`:'Selected account';grid.replaceChildren();
  for(const row of model.resources){
   const cell=document.createElement('div');cell.className='cantina-resource';cell.dataset.resource=row.key;cell.classList.toggle('is-partial',!row.complete);cell.setAttribute('role','group');
   const image=iconFactory?.(row.icon);if(image){image.classList.add('cantina-resource-icon');image.alt='';image.setAttribute('aria-hidden','true');cell.append(image);}else{const fallback=document.createElement('span');fallback.className='cantina-resource-fallback';fallback.textContent=row.short;fallback.setAttribute('aria-hidden','true');cell.append(fallback);}
   const value=document.createElement('strong');value.className='cantina-resource-value';value.textContent=row.amount===null?'—':nf.format(row.amount);cell.append(value);
   if(row.capKnown){const maximum=document.createElement('span');maximum.className='cantina-resource-cap';maximum.textContent=`/ ${nf.format(row.maximum)}`;cell.append(maximum);}
   const coverage=!row.complete?`${row.knownAccounts}/${row.expectedAccounts}`:!row.capKnown&&row.kind==='energy'?'cap ?':'';
   if(coverage){const badge=document.createElement('small');badge.className='cantina-resource-coverage';badge.textContent=coverage;cell.append(badge);}
   const notes=[row.label,row.amount===null?'No verified amount':`${nf.format(row.amount)}${row.capKnown?' / '+nf.format(row.maximum):''}`];
   if(!row.complete)notes.push(`Partial cached coverage: ${row.knownAccounts} of ${row.expectedAccounts} accounts`);
   if(row.kind==='energy'&&!row.capKnown)notes.push('Maximum unavailable or incomplete; no cap inferred');
   if(row.oldestSyncedAt)notes.push(`Oldest confirmed sample: ${new Date(row.oldestSyncedAt*1000).toLocaleString()}`);
   cell.title=notes.join(' · ');cell.setAttribute('aria-label',notes.join('. '));grid.append(cell);
  }
  available=model.expectedAccounts>0;root.hidden=!available||!visible;
 }
 const onStatus=event=>{const detail=event.detail||{};update(detail.status||{},detail);};eventTarget?.addEventListener(eventName,onStatus);root.hidden=true;
 return {element:root,update,setVisible(value){visible=Boolean(value);root.hidden=!visible||!available;},destroy(){if(destroyed)return;destroyed=true;eventTarget?.removeEventListener(eventName,onStatus);root.remove();}};
}
