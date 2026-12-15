import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {mountAccountsDashboard,dashboardTaskTarget} from '../accounts-dashboard.js';
import {renderGrandArena} from '../grand-arena-ui.js';

// A small DOM fixture executes the actual layout/dashboard owners without
// starting a browser, loading game assets, or contacting an account service.
class Node {
 constructor(doc,tag='',type=1){this.ownerDocument=doc;this.tagName=tag.toUpperCase();this.nodeType=type;this.childNodes=[];this.parentNode=null;this.attributes=new Map();this.dataset={};this.listeners=new Map();this.text='';this.hidden=false;this.style={setProperty(){}};}
 get children(){return this.childNodes.filter(n=>n.nodeType===1);}
 get parentElement(){return this.parentNode?.nodeType===1?this.parentNode:null;}
 get firstChild(){return this.childNodes[0]||null;}
 get firstElementChild(){return this.children[0]||null;}
 get nextElementSibling(){const siblings=this.parentElement?.children||[];return siblings[siblings.indexOf(this)+1]||null;}
 get textContent(){return this.text+this.childNodes.map(n=>n.textContent).join('');}
 set textContent(value){this.replaceChildren();this.text=String(value);}
 get classList(){const self=this;return {contains:value=>self.className?.split(/\s+/).includes(value)||false,add(...values){self.className=[...new Set([...(self.className||'').split(/\s+/).filter(Boolean),...values])].join(' ');},remove(value){self.className=(self.className||'').split(/\s+/).filter(v=>v!==value).join(' ');}};}
 append(...nodes){for(const node of nodes){node.remove();node.parentNode=this;this.childNodes.push(node);}}
 prepend(node){this.insertBefore(node,this.firstChild);}
 insertBefore(node,reference){node.remove();node.parentNode=this;const index=this.childNodes.indexOf(reference);if(index<0)this.childNodes.push(node);else this.childNodes.splice(index,0,node);}
 before(node){this.parentNode?.insertBefore(node,this);}
 after(node){const parent=this.parentNode;if(!parent)return;const index=parent.childNodes.indexOf(this);parent.insertBefore(node,parent.childNodes[index+1]);}
 remove(){if(this.parentNode)this.parentNode.childNodes=this.parentNode.childNodes.filter(n=>n!==this);this.parentNode=null;}
 replaceChildren(...nodes){for(const node of [...this.childNodes])node.remove();this.text='';this.append(...nodes);}
 contains(node){return node===this||this.childNodes.some(child=>child.contains(node));}
 setAttribute(name,value){this.attributes.set(name,String(value));if(name==='id')this.id=String(value);if(name==='class')this.className=String(value);if(name.startsWith('data-'))this.dataset[name.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=String(value);}
 getAttribute(name){return name==='id'?this.id||null:name==='class'?this.className||null:this.attributes.get(name)??null;}
 hasAttribute(name){return this.getAttribute(name)!==null;}
 removeAttribute(name){this.attributes.delete(name);if(name.startsWith('data-'))delete this.dataset[name.slice(5).replace(/-([a-z])/g,(_,c)=>c.toUpperCase())];}
 matches(selector){return selector.split(',').some(part=>{
  const direct=part.trim().split('>');if(direct.length>1)return this.matches(direct.at(-1))&&this.parentElement?.matches(direct.slice(0,-1).join('>'));
  const words=part.trim().split(/\s+/);if(words.length>1){if(!this.matches(words.at(-1)))return false;for(let parent=this.parentElement;parent;parent=parent.parentElement)if(parent.matches(words.slice(0,-1).join(' ')))return true;return false;}
  const simple=words[0];return simple.startsWith('#')?this.id===simple.slice(1):simple.startsWith('.')?this.classList.contains(simple.slice(1)):this.tagName===simple.toUpperCase();
 });}
 querySelectorAll(selector){const found=[];for(const child of this.children){if(child.matches(selector))found.push(child);found.push(...child.querySelectorAll(selector));}return found;}
 querySelector(selector){return this.querySelectorAll(selector)[0]||null;}
 closest(selector){for(let node=this;node;node=node.parentElement)if(node.matches(selector))return node;return null;}
 addEventListener(name,listener){if(!this.listeners.has(name))this.listeners.set(name,[]);this.listeners.get(name).push(listener);}
 removeEventListener(name,listener){this.listeners.set(name,(this.listeners.get(name)||[]).filter(value=>value!==listener));}
 click(){const event={target:this};this.onclick?.(event);for(let node=this;node;node=node.parentElement)for(const listener of node.listeners.get('click')||[])listener(event);}
 scrollIntoView(){this.scrolled=true;}
}

function fixture(){
 const win={requestAnimationFrame:()=>1,cancelAnimationFrame(){},queueMicrotask:fn=>fn(),MutationObserver:class {observe(){}disconnect(){}}};
 const doc={defaultView:win,createElement:tag=>new Node(doc,tag),createTextNode:text=>{const node=new Node(doc,'',3);node.text=text;return node;},createComment:()=>new Node(doc,'',8)};
 doc.body=new Node(doc,'body');doc.querySelector=selector=>doc.body.querySelector(selector);doc.getElementById=id=>doc.querySelector('#'+id);
 const add=(tag,id,parent,cls)=>{const node=doc.createElement(tag);if(id)node.id=id;if(cls)node.className=cls;parent.append(node);return node;};
 const dialog=add('dialog','accountdialog',doc.body),profile=add('section','accountprofile',dialog),activities=add('section','activities',profile);
 add('h3',null,activities).textContent='Daily activities';add('button','rundailies',activities);add('button','eventrun',activities);
 for(const id of ['smartcontrols','conquestcontrols','farmcontrols','shopcontrols','territorycontrols','questscontrols','shipcontrols'])add('section',id,activities);
 add('div','shopbudgets',doc.getElementById('shopcontrols'));
 add('section','freeclaims',profile);add('section','inboxsection',profile);add('section','inventorypanel',profile);add('section','statisticspanel',profile);
 add('span','rostercount',add('h3',null,profile));add('section',null,dialog,'accountactions');
 return {doc,win,dialog,profile,activities};
}

test('Grand Arena shortcut keeps its card standalone, opens dashboard tasks, and preserves selected-account action ownership',()=>{
 assert.equal(dashboardTaskTarget(' Grand Arena '),'grandarenacontrols');
 const {doc,dialog,profile,activities}=fixture(),previous=globalThis.document,calls=[];globalThis.document=doc;
 try{
  renderGrandArena({busy:false,viewAccountCode:'129887768',profile:{allyCode:'129887768',name:'Brill Adrien'},savedAccounts:[],actionResults:{}},(...args)=>calls.push(args));
  const card=doc.getElementById('grandarenacontrols'),run=card.children.find(node=>node.tagName==='BUTTON'&&node.textContent.startsWith('Run current phase'));
  const source=readFileSync(new URL('../companion-layout.js',import.meta.url),'utf8').replace(/^import .*;\r?$/gm,'').replaceAll('export function ','function ');
  const context=vm.createContext({document:doc,matchMedia:()=>({matches:true}),ResizeObserver:class {observe(){}},showQuests:show=>{doc.getElementById('questscontrols').hidden=!show;},iconForText:(label,key)=>{const icon=doc.createElement('img');icon.dataset.iconKey=key;return icon;},renderStatistics(){}});
  vm.runInContext(source+'\nglobalThis.simplify=simplifyCompanion;',context);context.simplify({});
  assert.equal(card.parentElement,activities,'GAC must not be wrapped inside an unrelated activity drawer');
  assert.equal(card.closest('details'),null);
  const shortcut=profile.querySelectorAll('.helpernav button').find(node=>node.textContent==='Grand Arena');
  assert.ok(shortcut,'Grand Arena must be discoverable in account shortcuts');
  assert.equal(shortcut.querySelector('img').dataset.iconKey,'events_icon_territory_tournament');
  const dashboard=mountAccountsDashboard({dialog});
  shortcut.click();
  assert.equal(dialog.getAttribute('data-dashboard-view'),'tasks');
  assert.equal(activities.getAttribute('data-dashboard-current'),'true');
  assert.equal(card.getAttribute('data-dashboard-current'),'true');
  assert.equal(doc.getElementById('smartcontrols').getAttribute('data-dashboard-current'),null);
  assert.equal(shortcut.getAttribute('data-dashboard-selected'),'true');
  assert.equal(activities.hidden,false);
  assert.equal(card.children.find(node=>node===run),run,'Navigation must retain the owner action node');
  assert.deepEqual(calls,[],'Opening Grand Arena must not run an account action');
  run.click();
  assert.deepEqual(calls,[['/api/accounts/action',{allyCode:'129887768',path:'/api/action/grandArena.auto',payload:{}},false]]);
  dashboard.refresh();
  assert.equal(card.getAttribute('data-dashboard-current'),'true');
 }finally{if(previous===undefined)delete globalThis.document;else globalThis.document=previous;}
});
