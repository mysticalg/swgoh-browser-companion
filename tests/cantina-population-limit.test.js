import test from 'node:test';
import assert from 'node:assert/strict';
import {NPC_LIMIT_KEY,DEFAULT_NPC_LIMIT,MAX_NPC_LIMIT,readCantinaPopulationLimit,limitCantinaCohort,createCantinaPopulationLimitControl} from '../cantina-population-limit.js';

const memory=initial=>{const values=new Map(Object.entries(initial||{})),writes=[];return {values,writes,getItem:key=>values.get(key)??null,setItem(key,value){writes.push([key,value]);values.set(key,value);}};};
function cohort(accounts=8,perAccount=4){return Object.freeze(Array.from({length:accounts},(_,a)=>Array.from({length:perAccount},(_,i)=>Object.freeze({accountKey:'account-'+a,id:a+':'+i}))).flat());}
class Element{
 constructor(document,tag){this.ownerDocument=document;this.tagName=tag;this.children=[];this.dataset={};this.attributes=new Map();this.listeners=new Map();this.disabled=false;}
 append(...nodes){for(const node of nodes){node.parent=this;this.children.push(node);}}
 setAttribute(key,value){this.attributes.set(key,String(value));}
 addEventListener(type,handler){if(!this.listeners.has(type))this.listeners.set(type,new Set());this.listeners.get(type).add(handler);}
 removeEventListener(type,handler){this.listeners.get(type)?.delete(handler);}
 change(){for(const handler of this.listeners.get('change')||[])handler({target:this});}
 remove(){if(this.parent)this.parent.children=this.parent.children.filter(node=>node!==this);this.parent=null;}
}
function host(){const document={createElement:tag=>new Element(document,tag)};return new Element(document,'div');}
const selectFor=host=>host.children[0].children.find(node=>node.tagName==='select');

test('dedicated preference defaults safely and accepts every canonical integer from zero through 32',()=>{
 assert.equal(NPC_LIMIT_KEY,'swgoh-cantina-npc-limit-v1');assert.equal(DEFAULT_NPC_LIMIT,8);assert.equal(MAX_NPC_LIMIT,32);
 assert.equal(readCantinaPopulationLimit({storage:null}),8);
 for(let limit=0;limit<=32;limit++)assert.equal(readCantinaPopulationLimit({storage:memory({[NPC_LIMIT_KEY]:String(limit)})}),limit);
 for(const value of [null,undefined,'','-1','33','1.5','+5',' 5','5 ','05','5e0','0x8','NaN','Infinity',8,{toString(){throw Error('must not coerce');}}])assert.equal(readCantinaPopulationLimit({storage:{getItem:()=>value}}),8);
 assert.equal(readCantinaPopulationLimit({storage:{getItem(){throw Error('blocked');}}}),8);
 assert.equal(readCantinaPopulationLimit({storage:{}}),8);
});

test('browser storage access errors use the default without requiring injected storage',()=>{
 const descriptor=Object.getOwnPropertyDescriptor(globalThis,'localStorage');
 Object.defineProperty(globalThis,'localStorage',{configurable:true,get(){throw Error('denied');}});
 try{assert.equal(readCantinaPopulationLimit(),8);}finally{if(descriptor)Object.defineProperty(globalThis,'localStorage',descriptor);else delete globalThis.localStorage;}
});

test('eight and sixteen caps allocate one and two exact rows to each of eight accounts',()=>{
 const source=cohort(),snapshot=[...source];
 for(const cap of [8,16]){
  const limited=limitCantinaCohort(source,cap),counts=new Map();
  assert.equal(limited.length,cap);
  for(const row of limited){assert.equal(row,source.find(item=>item.id===row.id));counts.set(row.accountKey,(counts.get(row.accountKey)||0)+1);}
  assert.deepEqual([...counts.values()],Array(8).fill(cap/8));
 }
 assert.deepEqual(source,snapshot);
 assert.deepEqual(limitCantinaCohort(source,0),[]);
 assert.equal(limitCantinaCohort(source).length,8);
});

test('all integer caps select stable nested prefixes while uneven accounts exhaust fairly',()=>{
 const source=cohort(),full=limitCantinaCohort(source,32);
 for(let cap=0;cap<=32;cap++)assert.deepEqual(limitCantinaCohort(source,cap),full.slice(0,cap));
 const uneven=[{accountKey:'b',id:'b0'},{accountKey:'b',id:'b1'},{accountKey:'b',id:'b2'},{accountKey:'a',id:'a0'},{accountKey:'c',id:'c0'},{accountKey:'c',id:'c1'}];
 assert.deepEqual(limitCantinaCohort(uneven,32).map(row=>row.id),['b0','a0','c0','b1','c1','b2']);
 assert.deepEqual(limitCantinaCohort([],32),[]);
});

test('limiter rejects out-of-range, fractional and coercible caps without modifying the cohort',()=>{
 const source=cohort(1,1);
 for(const cap of [-1,33,.5,NaN,Infinity,'8',null,true,{valueOf(){throw Error('must not coerce');}}])assert.throws(()=>limitCantinaCohort(source,cap),RangeError);
 assert.throws(()=>limitCantinaCohort(null,8),TypeError);
 assert.throws(()=>limitCantinaCohort([{}],8),TypeError);
 assert.throws(()=>limitCantinaCohort([{accountKey:123}],8),TypeError);
});

test('control presents compact accessible presets and restores the dedicated preference without callbacks',()=>{
 const root=host(),storage=memory({[NPC_LIMIT_KEY]:'16'}),changes=[];
 const control=createCantinaPopulationLimitControl({host:root,storage,onChange:value=>changes.push(value)}),select=selectFor(root),row=root.children[0];
 assert.equal(row.className,'swgoh-scene-controls__row');assert.equal(row.children[0].textContent,'NPCs');assert.equal(row.htmlFor,select.id);
 assert.equal(select.attributes.get('aria-label'),'Maximum roster characters across saved accounts');assert.equal(select.title,'Maximum roster characters across saved accounts');assert.equal(select.dataset.persist,'false');
 assert.deepEqual(select.children.map(option=>option.value),['0','4','8','12','16','24','32']);
 assert.equal(select.value,'16');assert.equal(control.getLimit(),16);assert.deepEqual(changes,[]);assert.deepEqual(storage.writes,[]);
 control.destroy();assert.equal(root.children.length,0);
});

test('valid nonpreset integers are restored as a sorted transient menu option',()=>{
 for(const options of [{initialLimit:5},{storage:memory({[NPC_LIMIT_KEY]:'5'})}]){
  const root=host(),control=createCantinaPopulationLimitControl({host:root,...options}),select=selectFor(root);
  assert.equal(control.getLimit(),5);assert.equal(select.value,'5');assert.deepEqual(select.children.map(option=>option.value),['0','4','5','8','12','16','24','32']);control.destroy();
 }
 const root=host(),control=createCantinaPopulationLimitControl({host:root,initialLimit:{valueOf(){throw Error('must not coerce');}}});
 assert.equal(control.getLimit(),8);control.destroy();
});

test('valid changed selections persist only the local key and notify once; invalid and disabled selections restore',()=>{
 const root=host(),storage=memory(),changes=[],control=createCantinaPopulationLimitControl({host:root,initialLimit:8,storage,onChange:value=>changes.push(value)}),select=selectFor(root);
 select.value='8';select.change();assert.deepEqual(changes,[]);
 select.value='0';select.change();assert.equal(control.getLimit(),0);assert.deepEqual(changes,[0]);assert.deepEqual(storage.writes,[[NPC_LIMIT_KEY,'0']]);
 for(const value of ['','-1','33','1.5','+4',' 4','5','4e0']){select.value=value;select.change();assert.equal(control.getLimit(),0);assert.equal(select.value,'0');}
 control.setDisabled(true);assert.equal(select.disabled,true);select.value='16';select.change();assert.equal(select.value,'0');assert.deepEqual(changes,[0]);
 control.setDisabled(false);select.value='32';select.change();assert.equal(control.getLimit(),32);assert.deepEqual(changes,[0,32]);
 control.destroy();control.destroy();select.value='4';select.change();assert.equal(control.getLimit(),32);assert.deepEqual(changes,[0,32]);assert.equal(root.children.length,0);
});

test('storage failure does not prevent a crowd change, while parent callback errors are not swallowed',()=>{
 const root=host(),changes=[],storage={getItem(){throw Error('blocked');},setItem(){throw Error('quota');}};
 const control=createCantinaPopulationLimitControl({host:root,storage,onChange:value=>changes.push(value)}),select=selectFor(root);
 assert.equal(control.getLimit(),8);select.value='4';select.change();assert.equal(control.getLimit(),4);assert.deepEqual(changes,[4]);control.destroy();
 const other=host(),error=Error('owner failed'),parent=createCantinaPopulationLimitControl({host:other,initialLimit:8,storage,onChange(){throw error;}}),choice=selectFor(other);
 choice.value='12';assert.throws(()=>choice.change(),value=>value===error);assert.equal(parent.getLimit(),12);parent.destroy();
});
