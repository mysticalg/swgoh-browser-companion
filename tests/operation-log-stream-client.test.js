import test from 'node:test';
import assert from 'node:assert/strict';
import {createOperationLogStream} from '../operation-log-stream-client.js';

const generation='a'.repeat(32),cap={schema:1,supported:true,path:'/api/operation-log/stream',generation};
const row=id=>({id,time:1700000000+id,message:`Event ${id}`,accountName:'Fixture',level:'info'});
const rows=(ids,extra={})=>({schema:1,generation,rows:ids.map(row),afterSequence:ids.at(-1)??0,latestSequence:ids.at(-1)??0,...extra});

function fixture(options={}){
 const sources=[],callbacks=[],progress=[],resets=[],states=[],fallbacks=[],listeners=new Map(),scheduled=new Map();let ticket=0;
 const page={addEventListener(type,fn){listeners.set(type,fn);},removeEventListener(type,fn){if(listeners.get(type)===fn)listeners.delete(type);}};
 class Source{
  constructor(url){this.url=url;this.listeners=new Map();this.closed=0;sources.push(this);}
  addEventListener(type,fn){this.listeners.set(type,fn);}
  close(){this.closed++;}
  fire(type,value){if(type==='open')this.onopen?.({});else if(type==='error')this.onerror?.({});else this.listeners.get(type)?.({data:typeof value==='string'?value:JSON.stringify(value)});}
 }
 const scheduler={request(fn){const id=++ticket;scheduled.set(id,fn);return id;},cancel(id){scheduled.delete(id);}};
 const client=createOperationLogStream({EventSource:Source,scheduler,lifecycleTarget:page,
  location:{href:'https://fixture.invalid/starwars/'},apiBase:'/starwars',onRows:(...args)=>callbacks.push(args),
  onProgress:(...args)=>progress.push(args),onReset:v=>resets.push(v),onState:v=>states.push(v),onFallback:v=>fallbacks.push(v),...options});
 return {client,sources,Source,page,scheduler,callbacks,progress,resets,states,fallbacks,listeners,scheduled,
  flush(){const work=[...scheduled.values()];scheduled.clear();for(const fn of work)fn();},
  emit(type){listeners.get(type)?.({});},start(){client.start();client.observe({operationLogStream:cap});return sources.at(-1);}};
}

test('export/dynamic import contract is inert until explicit start AND advertised capability',async()=>{
 const module=await import('../operation-log-stream-client.js');assert.equal(typeof module.createOperationLogStream,'function');
 const f=fixture();assert.equal(f.sources.length,0);assert.equal(f.listeners.size,0);
 f.client.observe({});f.client.start();assert.equal(f.sources.length,0);assert.equal(f.client.snapshot().state,'polling');
 f.client.observe({operationLogStream:cap});assert.equal(f.sources.length,1);
 assert.equal(f.sources[0].url,`https://fixture.invalid/starwars/api/operation-log/stream?after=0&generation=${generation}`);
 f.sources[0].fire('open');assert.equal(f.states.at(-1).state,'streaming');
 for(let i=0;i<20;i++){f.client.start();f.client.observe({operationLogStream:cap});}
 assert.equal(f.sources.length,1);f.client.destroy();assert.equal(f.listeners.size,0);
});

test('rows and compact progress coalesce into one scheduled callback, native IDs/time/rewards remain intact',()=>{
 const f=fixture(),source=f.start(),frame=rows([1,2]);
 frame.rows[0].rewardItems=[{id:'credits',quantity:3,bonus:2,loggedClaims:[{id:'proof',quantity:3,bonus:2}]}];
 source.fire('rows',frame);source.fire('rows',rows([2,3]));
 source.fire('progress',{schema:1,generation,operationProgress:{running:true,requests:1}});
 source.fire('progress',{schema:1,generation,operationProgress:{running:true,requests:2}});
 assert.equal(f.callbacks.length,0);assert.equal(f.scheduled.size,1);f.flush();
 assert.deepEqual(f.callbacks[0][0].map(r=>r.id),[1,2,3]);assert.deepEqual(f.callbacks[0][0][0],frame.rows[0]);
 assert.equal(f.progress[0][0].requests,2);assert.equal(f.client.snapshot().afterSequence,3);
 source.fire('rows',rows([1,2,3]));f.flush();assert.equal(f.callbacks.length,1);f.client.destroy();
});

test('pagehide closes and discards undelivered work; pageshow reconnects at delivered cursor and replays safely',()=>{
 const f=fixture(),source=f.start();source.fire('rows',rows([1,2]));f.flush();source.fire('rows',rows([3]));
 f.emit('pagehide');assert.equal(source.closed,1);assert.equal(f.scheduled.size,0);assert.equal(f.client.snapshot().afterSequence,2);
 f.emit('pageshow');assert.equal(f.sources.length,2);assert.equal(new URL(f.sources[1].url).searchParams.get('after'),'2');
 source.fire('rows',rows([8]));f.sources[1].fire('rows',rows([2,3,4]));f.flush();
 assert.deepEqual(f.callbacks.map(call=>call[0].map(r=>r.id)),[[1,2],[3,4]]);f.client.destroy();
});

test('first error closes once and leaves existing status fallback, repeated capabilities never probe 404',()=>{
 const f=fixture(),source=f.start();source.fire('error');
 assert.equal(source.closed,1);assert.equal(f.fallbacks.at(-1).reason,'stream-error');
 for(let i=0;i<50;i++)f.client.observe({operationLogStream:cap});
 f.emit('pagehide');f.emit('pageshow');assert.equal(f.sources.length,1);assert.equal(f.fallbacks.length,1);
 assert.equal(f.client.retry(),true);assert.equal(f.sources.length,2);f.client.destroy();
});

test('explicit stop releases singleton/listeners and restart preserves last delivered sequence',()=>{
 const f=fixture(),source=f.start();source.fire('rows',rows([7]));f.flush();f.client.stop();
 assert.equal(f.listeners.size,0);assert.equal(source.closed,1);f.client.start();
 assert.equal(f.sources.length,2);assert.equal(new URL(f.sources[1].url).searchParams.get('after'),'7');
 f.client.destroy();assert.equal(f.client.start(),false);assert.equal(f.client.retry(),false);
});

test('a second client cannot open another EventSource on the same page',()=>{
 const f=fixture();f.start();const second=fixture({lifecycleTarget:f.page});
 second.client.observe({operationLogStream:cap});assert.equal(second.client.start(),false);assert.equal(second.sources.length,0);
 f.client.stop();assert.equal(second.client.start(),true);assert.equal(second.sources.length,1);
 second.client.destroy();f.client.destroy();
});

test('history/boot reset clears bounded dedup and permits reused IDs while notifying parent',()=>{
 const f=fixture(),source=f.start();source.fire('rows',rows([100,101]));f.flush();
 const next='b'.repeat(32);
 source.fire('reset',{schema:1,generation:next,reason:'generation-changed',afterSequence:0,availableFrom:1,latestSequence:2});
 source.fire('rows',rows([1,2],{generation:next}));f.flush();
 assert.equal(f.resets[0].reason,'generation-changed');assert.deepEqual(f.callbacks.at(-1)[0].map(r=>r.id),[1,2]);
 assert.equal(f.client.snapshot().generation,next);assert.equal(f.client.snapshot().afterSequence,2);f.client.destroy();
});

test('dedup remains bounded after sustained log output',()=>{
 const f=fixture(),source=f.start();
 for(let batch=0;batch<30;batch++){source.fire('rows',rows(Array.from({length:40},(_,i)=>1+batch*40+i)));f.flush();}
 assert.equal(f.callbacks.length,30);assert.equal(f.client.snapshot().afterSequence,1200);assert.equal(f.client.snapshot().seenCount,800);f.client.destroy();
});

test('malformed/oversized/out-of-order/cross-generation frames safely fall back',()=>{
 const invalid=['oops',rows([1,2],{schema:2}),rows([1],{afterSequence:2}),rows([2,1]),rows([1],{generation:'bad'}),rows(Array.from({length:41},(_,i)=>i+1))];
 for(const value of invalid){const f=fixture(),source=f.start();source.fire('rows',value);assert.equal(f.client.snapshot().failed,true);assert.equal(f.callbacks.length,0);assert.equal(source.closed,1);f.client.destroy();}
 const f=fixture(),source=f.start();source.fire('rows',rows([1]));f.flush();source.fire('rows',rows([2],{generation:'b'.repeat(32)}));assert.equal(f.client.snapshot().failed,true);f.client.destroy();
});

test('pending UI work is bounded even if animation frames are suspended',()=>{
 const f=fixture(),source=f.start();for(let batch=0;batch<11;batch++)source.fire('rows',rows(Array.from({length:40},(_,i)=>1+batch*40+i)));
 assert.equal(f.client.snapshot().failed,true);assert.equal(f.client.snapshot().pendingRows,0);assert.equal(f.client.snapshot().afterSequence,0);
 assert.equal(f.fallbacks.at(-1).reason,'client-buffer-full');f.client.destroy();
});

test('unsupported browser/capability and cross-origin URLs never construct a connection',()=>{
 const unsupported=fixture({EventSource:null});unsupported.start();assert.equal(unsupported.sources.length,0);assert.equal(unsupported.fallbacks.at(-1).reason,'eventsource-unsupported');unsupported.client.destroy();
 for(const options of [{apiBase:'https://other.invalid/starwars'},{apiBase:'//other.invalid'},{apiBase:'/starwars?token=bad'}]){
  const f=fixture(options);f.start();assert.equal(f.sources.length,0);assert.equal(f.client.snapshot().failed,true);f.client.destroy();
 }
 const f=fixture();f.client.observe({operationLogStream:{supported:false,path:cap.path}});f.client.start();assert.equal(f.sources.length,0);
 f.client.observe({operationLogStream:{supported:true,path:'/api/game-action'}});assert.equal(f.sources.length,0);f.client.destroy();
});

test('server unavailable and callback failures close the stream without advancing undelivered cursor',()=>{
 const f=fixture({onRows:()=>{throw Error('UI unavailable');}}),source=f.start();source.fire('rows',rows([1]));f.flush();
 assert.equal(f.client.snapshot().afterSequence,0);assert.equal(f.client.snapshot().failed,true);f.client.destroy();
 const g=fixture(),next=g.start();next.fire('unavailable',{schema:1,reason:'snapshot-unavailable'});assert.equal(g.fallbacks.at(-1).reason,'server-unavailable');g.client.destroy();
});

test('progress clear and capability withdrawal stop safely without network fallback calls',()=>{
 const f=fixture(),source=f.start();source.fire('progress',{schema:1,generation,operationProgress:null});f.flush();assert.equal(f.progress[0][0],null);
 f.client.observe({});assert.equal(source.closed,1);assert.equal(f.client.snapshot().state,'polling');
 source.fire('rows',rows([1]));f.flush();assert.equal(f.callbacks.length,0);f.client.destroy();
});
