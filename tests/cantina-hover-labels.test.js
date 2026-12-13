import test from 'node:test';
import assert from 'node:assert/strict';
import {createCantinaHoverLabels,placeCantinaHeadLabel} from '../cantina-custom-interactions/hover-labels.js';
const record=(account,actor,representative=false)=>({element:{hidden:true,dataset:representative?{cantinaAccount:account}:{}},anchor:{userData:{allyCode:account,actorId:actor}},line:{hidden:false}});
test('account plates survive hover and clear; only the matching collected unit reveals its name',()=>{
 const account=record('A','one',true),extra=record('A','two'),other=record('B','two'),gate=createCantinaHoverLabels({records:[account,extra,other]});
 gate.clear();assert.equal(account.element.hidden,false);assert.equal(extra.element.hidden,true);
 gate.setHovered(extra);assert.equal(account.element.hidden,false);assert.equal(extra.element.hidden,false);assert.equal(other.element.hidden,true);
 gate.clear();assert.equal(account.element.hidden,false);assert.equal(extra.element.hidden,true);assert.equal(gate.shouldShow(account,false),false);
 assert([account,extra,other].every(r=>r.line.hidden));
});
test('head labels do not drift sideways when clustered; invalid/offscreen actors stay hidden',()=>{
 const size={width:1280,height:720},head={x:700,y:400,width:180,height:64};
 assert.deepEqual(placeCantinaHeadLabel(head,size),{hidden:false,x:700,y:392});
 assert.equal(placeCantinaHeadLabel({...head,offscreen:true},size).hidden,true);
 assert.equal(placeCantinaHeadLabel({...head,x:NaN},size).hidden,true);
 const edge=placeCantinaHeadLabel({...head,x:2,y:2},size);assert.equal(edge.x,98);assert.equal(edge.y,72);
});
