import test from 'node:test';
import assert from 'node:assert/strict';
import {createRewardChip,groupRewardRows} from '../reward-chip.js';

// Minimal DOM surface for this text/icon-only component; no network or app mount.
function withDocument(t){
 const previous=globalThis.document;
 const node=(tagName='',text='')=>({
  tagName,children:[],attributes:{},className:'',
  get textContent(){return text+this.children.map(child=>child.textContent).join('');},
  set textContent(value){text=value;this.children=[];},
  append(...children){this.children.push(...children);},
  setAttribute(key,value){this.attributes[key]=value;},
  classList:{add(...classes){this.values.push(...classes);},values:[]},
 });
 globalThis.document={createElement:tag=>node(tag),createTextNode:text=>node('',text)};
 t.after(()=>{if(previous===undefined)delete globalThis.document;else globalThis.document=previous;});
 return node;
}

test('spent credits use the existing red semantic class and explicit minus, never multiplication',t=>{
 const node=withDocument(t),image=node('img');
 const reward=Object.freeze({name:'Credits',quantity:149105,direction:'spent',balance:200000});
 const chip=createRewardChip(reward,()=>image);
 assert.equal(chip.className,'operationreward spent');
 assert.equal(chip.textContent,'−149,105');
 assert.equal(chip.children[0],image);
 assert.deepEqual(image.classList.values,['operationrewardicon']);
 assert.equal(image.alt,'');
 assert.equal(chip.title,'Credits: spent 149,105; balance 200,000');
 assert.equal(chip.attributes['aria-label'],chip.title);
 assert.equal(reward.quantity,149105);
});

test('gained icons retain multiplication, quantities, bonuses and accessible names',t=>{
 const node=withDocument(t),image=node('img');
 const chip=createRewardChip({name:'Ship blueprints',quantity:10,bonus:5,direction:'gained'},()=>image);
 assert.equal(chip.className,'operationreward');
 assert.equal(chip.textContent,'× 15');
 assert.equal(chip.children[0],image);
 assert.equal(chip.title,'Ship blueprints: 15');
 assert.equal(chip.attributes['aria-label'],'Ship blueprints: 15');
 assert.equal(createRewardChip({name:'Credits',quantity:149105},()=>node('img')).textContent,'× 149,105');
});

test('missing icons keep the deduction sign and honest icon-unavailable description',t=>{
 withDocument(t);
 const chip=createRewardChip({name:'Credits',quantity:149105,direction:'spent'},()=>null);
 assert.equal(chip.className,'operationreward spent');
 assert.equal(chip.children[0].className,'rewardiconfallback');
 assert.equal(chip.children[1].textContent,'−149,105');
 assert.equal(chip.title,'Credits: spent 149,105; icon unavailable');
});

test('grouping keeps gains and deductions separate and does not double signed quantities',t=>{
 const node=withDocument(t);
 const rows=groupRewardRows([
  {category:'Currencies',id:'1',name:'Credits',direction:'spent',quantity:100000},
  {category:'Currencies',id:'1',name:'Credits',direction:'spent',quantity:49105},
  {category:'Currencies',id:'1',name:'Credits',direction:'gained',quantity:50},
 ]);
 assert.equal(rows.length,2);
 assert.equal(createRewardChip(rows[0],()=>node('img')).textContent,'−149,105');
 assert.equal(createRewardChip(rows[1],()=>node('img')).textContent,'× 50');
});
