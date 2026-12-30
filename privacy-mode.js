const KEY='swgoh-privacy-mode',ALIASES='swgoh-private-account-aliases';
let enabled=false,aliases={},replacements=[],pattern=null,replacementMap=new Map();
try{enabled=localStorage.getItem(KEY)==='true';aliases=JSON.parse(localStorage.getItem(ALIASES)||'{}');}catch{}
if(!aliases||typeof aliases!=='object'||Array.isArray(aliases))aliases={};
const codeFor=value=>value==='legacy'?'legacy':String(value||'').replace(/\D/g,'');
const originals=new WeakMap(),attributes=new WeakMap();
const escape=value=>value.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
export const privacyEnabled=()=>enabled;
export function registerPrivateAccounts(accounts=[],guilds=[]){
 const previous=JSON.stringify(replacements);let aliasesChanged=false;
 const names=new Map(replacements),codes=[...new Set(accounts.map(row=>codeFor(row?.allyCode)).filter(Boolean))].sort();
 let next=Math.max(0,...Object.values(aliases).map(value=>Number(String(value).match(/\d+$/)?.[0])||0));
 for(const code of codes)if(!aliases[code]){aliases[code]=`Account ${++next}`;aliasesChanged=true;}
 for(const account of accounts){
  if(!account)continue;const code=codeFor(account.allyCode),alias=aliases[code];if(!alias)continue;
  if(account.name&&account.name!==alias)names.set(String(account.name),alias);
  if(account.alias&&account.alias!==alias)names.set(String(account.alias),alias);
  names.set(code,'Hidden');names.set(code.replace(/(\d{3})(\d{3})(\d{3})/,'$1-$2-$3'),'Hidden');
 }
 for(const guild of guilds)if(typeof guild==='string'&&guild)names.set(guild,'Guild hidden');
 replacements=[...names].sort((a,b)=>b[0].length-a[0].length);
 const changed=JSON.stringify(replacements)!==previous;
 if(changed){replacementMap=new Map(replacements);pattern=replacements.length?new RegExp(replacements.map(([name])=>escape(name)).join('|'),'g'):null;}
 if(aliasesChanged)try{localStorage.setItem(ALIASES,JSON.stringify(aliases));}catch{}
 if(changed&&enabled&&typeof document!=='undefined')sanitizePrivateView(document.body);
}
export function privateText(value){
 const text=String(value??'');if(!enabled||!pattern)return text;
 return text.replace(pattern,match=>replacementMap.get(match));
}
function textNode(node){
 const old=originals.get(node),current=node.nodeValue;
 if(!enabled){if(old&&current===old.redacted)node.nodeValue=old.raw;originals.delete(node);return;}
 const raw=old&&current===old.redacted?old.raw:current,redacted=privateText(raw);
 if(raw!==redacted){originals.set(node,{raw,redacted});if(current!==redacted)node.nodeValue=redacted;}
}
function element(node){
 for(const key of ['title','alt','aria-label']){
  const current=node.getAttribute(key);if(current===null)continue;
  const stored=attributes.get(node)||{},old=stored[key];
  if(!enabled){if(old&&current===old.redacted)node.setAttribute(key,old.raw);delete stored[key];continue;}
  const raw=old&&current===old.redacted?old.raw:current,redacted=privateText(raw);
  if(raw!==redacted){stored[key]={raw,redacted};attributes.set(node,stored);if(current!==redacted)node.setAttribute(key,redacted);}
 }
}
export function sanitizePrivateView(root){
 if(!root)return;
 if(root.nodeType===3){textNode(root);return;}
 if(root.nodeType!==1)return;
 element(root);
 const walker=document.createTreeWalker(root,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT);
 for(let node=walker.nextNode();node;node=walker.nextNode()){
  if(node.nodeType===3&&!['SCRIPT','STYLE'].includes(node.parentElement?.tagName))textNode(node);
  else if(node.nodeType===1)element(node);
 }
}
export function setPrivacyMode(value){
 const changed=enabled!==Boolean(value);enabled=Boolean(value);try{localStorage.setItem(KEY,String(enabled));}catch{}
 if(typeof document!=='undefined'){
  for(const toggle of document.querySelectorAll('[data-privacy-toggle]'))toggle.checked=enabled;
  document.body.classList.toggle('privacy-mode',enabled);sanitizePrivateView(document.body);
 }
 if(changed&&globalThis.window?.dispatchEvent&&typeof globalThis.CustomEvent==='function')window.dispatchEvent(new CustomEvent('swgoh:privacy-mode',{detail:{enabled}}));
}
if(typeof document!=='undefined'){
 const control=id=>{
  const label=document.createElement('label');label.className='privacytoggle';label.title='Hide player names, ally codes and guild names on screen';
  const toggle=document.createElement('input');toggle.id=id;toggle.type='checkbox';toggle.dataset.persist='false';toggle.dataset.privacyToggle='';toggle.checked=enabled;toggle.onchange=()=>setPrivacyMode(toggle.checked);label.append(toggle,document.createTextNode('Privacy mode'));return label;
 };
 document.querySelector('#sound')?.before(control('privacymode'));
 document.querySelector('.accounthead')?.after(control('accountprivacymode'));
 const observer=new MutationObserver(records=>{
  for(const record of records){
   if(record.type==='childList')for(const node of record.addedNodes)sanitizePrivateView(node);
   else if(record.type==='characterData')textNode(record.target);
   else element(record.target);
  }
 });
 observer.observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['title','alt','aria-label']});
 setPrivacyMode(enabled);
 window.addEventListener('storage',event=>{if(event.key===KEY)setPrivacyMode(event.newValue==='true');});
}
