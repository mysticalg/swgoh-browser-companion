import test from 'node:test';
import assert from 'node:assert/strict';
import {restartDecision,renderOperationControls} from '../operation-controls.js';
test('restart waits for same run to settle and refuses uncertain/stale runs',()=>{
 const pending={id:'one',button:'smartrun'};
 assert.equal(restartDecision(pending,{id:'one',status:'cancelling'},true),'wait');
 assert.equal(restartDecision(pending,{id:'one',status:'stopped'},false),'restart');
 assert.equal(restartDecision(pending,{id:'one',status:'finished'},false),'restart');
 assert.equal(restartDecision(pending,{id:'one',status:'stopped',uncertain:true},false),'discard');
 assert.equal(restartDecision(pending,{id:'two',status:'stopped'},false),'discard');
 assert.equal(restartDecision(pending,{id:'one',status:'failed'},false),'discard');
});
test('restart invokes latest settings handler only after settling and once',()=>{
 let budget=0,calls=[];const controls={};
 const start={disabled:true,after(){},onclick(){calls.push(budget);}};
 const mk=()=>({dataset:{},append(){},setAttribute(){},querySelector(key){return controls[key]??={};}});
 const boxes={smartrun:start};globalThis.document={getElementById(id){return boxes[id];},createElement(){const b=mk();Object.defineProperty(b,'id',{set(id){boxes[id]=b;}});return b;}};
 try{
  const op={id:'one',action:'smart.run',status:'running'};
  renderOperationControls({busy:true,operation:op},()=>{});
  controls['[data-restart]'].onclick();budget=75;
  renderOperationControls({busy:true,operation:{...op,status:'cancelling'}},()=>{});assert.deepEqual(calls,[]);
  start.disabled=false;renderOperationControls({busy:false,operation:{...op,status:'stopped'}},()=>{});assert.deepEqual(calls,[75]);
  renderOperationControls({busy:false,operation:{...op,status:'stopped'}},()=>{});assert.deepEqual(calls,[75]);
 }finally{delete globalThis.document;}
});
