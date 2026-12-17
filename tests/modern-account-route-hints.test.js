import test from 'node:test';import assert from 'node:assert/strict';
import {createModernAccountRouteHints} from '../modern-account-route-hints.js';
test('route work coalesces per actor, caps the Worker inbox and releases it on disposal',()=>{
 const previous=globalThis.Worker,workers=[];class FakeWorker{constructor(){this.messages=[];this.terminated=0;workers.push(this);}postMessage(m){this.messages.push(m);}terminate(){this.terminated++;}}
 globalThis.Worker=FakeWorker;try{const hints=createModernAccountRouteHints({floors:[],obstacles:[]}),worker=workers[0],from=i=>({key:'actor-'+i,x:0,z:0,height:2}),goal={x:5,z:5},options={radius:.35,extraObstacles:[],allowPartial:true};
  for(let i=0;i<50;i++)hints.find({...from(0),x:i*.001},goal,options);for(let i=1;i<8;i++)hints.find(from(i),goal,options);assert.equal(worker.messages.filter(m=>m.type==='route').length,4);assert.equal(hints.diagnostics().maxPending,4);
  const request=worker.messages.find(m=>m.type==='route');worker.onmessage({data:{key:request.key,route:[{x:0,z:0},goal],partial:false}});assert(hints.find(from(0),goal,options));assert.equal(worker.messages.filter(m=>m.type==='route').length,4);
  hints.find(from(4),goal,options);assert.equal(hints.diagnostics().pending,4);hints.dispose();hints.dispose();assert.equal(worker.terminated,1);assert.equal(hints.diagnostics().pending,0);assert.equal(hints.find(from(5),goal,options),null);
 }finally{if(previous===undefined)delete globalThis.Worker;else globalThis.Worker=previous;}
});
