export const NPC_LIMIT_KEY='swgoh-cantina-npc-limit-v1';
export const DEFAULT_NPC_LIMIT=8;
export const MAX_NPC_LIMIT=32;
const presets=Object.freeze([0,4,8,12,16,24,32]);
const validLimit=value=>Number.isInteger(value)&&value>=0&&value<=MAX_NPC_LIMIT;
function browserStorage(){try{return globalThis.localStorage??null;}catch{return null;}}
function storedLimit(value){
 if(typeof value!=='string'||!/^(?:0|[1-9]\d*)$/.test(value))return null;
 const limit=Number(value);return validLimit(limit)?limit:null;
}

export function readCantinaPopulationLimit({storage=browserStorage()}={}){
 try{return storedLimit(storage?.getItem(NPC_LIMIT_KEY))??DEFAULT_NPC_LIMIT;}catch{return DEFAULT_NPC_LIMIT;}
}

/** Stable round-robin prefixes retain exact confirmed rows and their order
 * within each account. Increasing the cap only adds rows to that prefix. */
export function limitCantinaCohort(cohort,limit=DEFAULT_NPC_LIMIT){
 if(!Array.isArray(cohort))throw TypeError('A confirmed Cantina cohort is required');
 if(!validLimit(limit))throw RangeError('Choose an integer NPC limit from 0 to 32');
 const accounts=new Map();
 for(const row of cohort){
  if(!row||typeof row!=='object'||typeof row.accountKey!=='string'||!row.accountKey)throw TypeError('Confirmed cohort rows require an accountKey');
  if(!accounts.has(row.accountKey))accounts.set(row.accountKey,[]);
  accounts.get(row.accountKey).push(row);
 }
 const groups=[...accounts.values()],selected=[];
 for(let round=0;selected.length<limit;round++){
  let found=false;
  for(const group of groups){if(round>=group.length)continue;found=true;selected.push(group[round]);if(selected.length===limit)break;}
  if(!found)break;
 }
 return selected;
}

let nextId=0;
export function createCantinaPopulationLimitControl({host,initialLimit,onChange=()=>{},storage=browserStorage()}={}){
 if(!host?.ownerDocument||typeof onChange!=='function')throw TypeError('A scene-control host and change callback are required');
 let limit=initialLimit===undefined?readCantinaPopulationLimit({storage}):validLimit(initialLimit)?initialLimit:DEFAULT_NPC_LIMIT;
 const document=host.ownerDocument,row=document.createElement('label'),caption=document.createElement('span'),select=document.createElement('select');
 const id='swgoh-cantina-npc-limit-'+(++nextId),title='Maximum roster characters across saved accounts';
 row.className='swgoh-scene-controls__row';row.htmlFor=id;row.title=title;
 caption.textContent='NPCs';select.id=id;select.title=title;select.dataset.persist='false';select.setAttribute('aria-label',title);
 // A valid restored integer need not be one of the normal menu presets.
 const choices=presets.includes(limit)?presets:[...presets,limit].sort((a,b)=>a-b);
 for(const value of choices){const option=document.createElement('option');option.value=String(value);option.textContent=String(value);select.append(option);}
 select.value=String(limit);row.append(caption,select);host.append(row);let dead=false;
 function change(){
  const next=storedLimit(select.value);
  if(dead||select.disabled||next===null||!choices.includes(next)){select.value=String(limit);return;}
  if(next===limit)return;
  limit=next;
  try{storage?.setItem(NPC_LIMIT_KEY,String(limit));}catch{}
  onChange(limit);
 }
 select.addEventListener('change',change);
 return Object.freeze({getLimit:()=>limit,setDisabled(value){if(typeof value!=='boolean')throw TypeError('An explicit disabled state is required');if(!dead)select.disabled=value;},destroy(){if(dead)return;dead=true;select.removeEventListener('change',change);row.remove();}});
}
