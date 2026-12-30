import test from 'node:test';
import assert from 'node:assert/strict';
import {currentConquestQuote} from '../conquest-ui.js';
test('old Conquest quotes cannot hide fresh feat progress while star/keycard totals stay unchanged',()=>{
 const base={event:'event',difficulty:8,completedNodes:20,totalKeycards:50,feats:[{id:'feat',current:2,target:5,claimed:false,ready:false}]};
 const old={...base,feats:[{...base.feats[0],current:0}],featPlan:[{id:'feat',available:true}]};
 assert.equal(currentConquestQuote(base,[{quote:old}]),base);
 const fresh={...base,featPlan:[{id:'feat',available:false,reason:'Paused'}]};
 assert.equal(currentConquestQuote(base,[{quote:old},{quote:fresh}]),fresh);
 assert.equal(currentConquestQuote(base,[{quote:{...fresh,difficulty:10}}]),base);
});

test('cached quotes cannot hide updated full-keycard targets',()=>{
 const base={event:'current',difficulty:8,completedNodes:155,totalKeycards:495,maximumKeycards:555,fullKeycardsComplete:false,feats:[]};
 assert.equal(currentConquestQuote(base,[{quote:{...base,maximumKeycards:495,fullKeycardsComplete:true}}]),base);
});
