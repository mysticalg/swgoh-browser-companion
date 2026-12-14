// Optional transport only. The parent owns log rendering, filtering/privacy,
// reward reconciliation, scroll-follow thresholds and the EXISTING status poll.
const PATH='/api/operation-log/stream',MAX_PENDING=400,MAX_SEEN=800;
const pageOwners=new WeakMap();
const sequence=value=>Number.isSafeInteger(value)&&value>=0;
const object=value=>value!==null&&typeof value==='object'&&!Array.isArray(value);
const noop=()=>{};

function defaultScheduler(){
 return {
  request(callback){return globalThis.requestAnimationFrame?{raf:globalThis.requestAnimationFrame(callback)}:{timer:globalThis.setTimeout(callback,0)};},
  cancel(handle){if(handle?.raf!==undefined)globalThis.cancelAnimationFrame(handle.raf);else if(handle?.timer!==undefined)globalThis.clearTimeout(handle.timer);},
 };
}

/**
 * createOperationLogStream({apiBase, onRows, onProgress, onReset, onState,
 * onFallback, EventSource, scheduler:{request,cancel}, lifecycleTarget, location,
 * afterSequence=0}). No network or listeners until start().
 *
 * start(); observe(existingStatus) starts ONE same-origin SSE only after an
 * explicit operationLogStream capability. stop()/destroy() close it. pagehide
 * closes; pageshow reconnects at the last DELIVERED cursor. Any stream error
 * closes once and latches polling fallback; only explicit retry() reattempts.
 * This object never starts a status poll or fetches any account/game endpoint.
 */
export function createOperationLogStream({
 apiBase='',onRows=noop,onProgress=noop,onReset=noop,onState=noop,onFallback=noop,
 EventSource:Source=globalThis.EventSource,scheduler=defaultScheduler(),
 lifecycleTarget=globalThis.window??globalThis,location=globalThis.location,
 afterSequence=0,
}={}){
 if(!sequence(afterSequence))throw TypeError('A nonnegative safe sequence is required');
 if(!scheduler||typeof scheduler.request!=='function'||typeof scheduler.cancel!=='function')throw TypeError('A request/cancel scheduler is required');
 for(const callback of [onRows,onProgress,onReset,onState,onFallback])if(typeof callback!=='function')throw TypeError('Stream callbacks must be functions');
 const page=lifecycleTarget??globalThis;
 if((typeof page!=='object'&&typeof page!=='function')||page===null)throw TypeError('A page lifecycle target is required');
 let wanted=false,hidden=false,destroyed=false,failed=false,listening=false,source=null;
 let cap=null,cursor=afterSequence,generation=null,received=afterSequence,pending=[],queued=new Set(),seen=new Set();
 let scheduled=null,progressPending=false,progressValue=null,mode='stopped',reason='not-started',stateKey='';

 function emitState(next,why){
  mode=next;reason=why;
  const key=next+':'+why;
  if(key===stateKey)return;
  stateKey=key;
  try{onState(snapshot());}catch{/* Rendering diagnostics must not orphan a socket. */}
 }
 function snapshot(){return {state:mode,mode,reason,afterSequence:cursor,generation,pendingRows:pending.length,seenCount:seen.size,failed,connected:Boolean(source)};}
 function cancelPending(){
  if(scheduled!==null)scheduler.cancel(scheduled);
  scheduled=null;pending=[];queued.clear();progressPending=false;progressValue=null;received=cursor;
 }
 function close(){
  const old=source;source=null;
  if(old){old.onopen=null;old.onerror=null;old.close();}
 }
 function fallback(why){
  if(destroyed)return;
  close();cancelPending();failed=true;
  emitState('polling',why);
  try{onFallback({reason:why,afterSequence:cursor,generation});}catch{/* Parent's existing poll remains its responsibility. */}
 }
 function schedule(){
  if(scheduled===null)scheduled=scheduler.request(flush);
 }
 function remember(row){
  seen.add(`${generation}:${row.id}:${row.time}`);
  while(seen.size>MAX_SEEN)seen.delete(seen.values().next().value);
 }
 function flush(){
  scheduled=null;
  if(!wanted||hidden||destroyed)return;
  const rows=pending;pending=[];queued.clear();
  const hasProgress=progressPending,value=progressValue;progressPending=false;progressValue=null;
  try{
   if(rows.length){
    const deliveredCursor=rows.at(-1).id;
    onRows(rows,{afterSequence:deliveredCursor,generation});
    for(const row of rows)remember(row);
    cursor=deliveredCursor;
   }
   if(hasProgress)onProgress(value,{generation});
  }catch{fallback('callback-error');}
 }
 function parse(event){
  if(typeof event?.data!=='string'||event.data.length>2_000_000)throw Error('Invalid stream frame');
  const value=JSON.parse(event.data);
  if(!object(value)||value.schema!==1)throw Error('Unsupported stream frame');
  return value;
 }
 function checkGeneration(value){
  if(typeof value.generation!=='string'||!/^[a-f0-9]{32}$/.test(value.generation))throw Error('Invalid stream generation');
  if(generation!==null&&generation!==value.generation)throw Error('Missing generation reset');
  generation=value.generation;
 }
 function rowsEvent(event){
  try{
   const value=parse(event);checkGeneration(value);
   if(!Array.isArray(value.rows)||value.rows.length>40||!sequence(value.afterSequence)||!sequence(value.latestSequence)||value.afterSequence>value.latestSequence)throw Error('Invalid rows frame');
   let previous=0;
   for(const row of value.rows){
    if(!object(row)||!sequence(row.id)||row.id===0||!Number.isFinite(row.time)||typeof row.message!=='string'||row.id<=previous)throw Error('Invalid log row');
    previous=row.id;
   }
   if(value.rows.length&&previous!==value.afterSequence)throw Error('Inconsistent cursor');
   for(const row of value.rows){
    const key=`${generation}:${row.id}:${row.time}`;
    if(row.id<=cursor||seen.has(key)||queued.has(key))continue;
    // Each native ID is stable; a duplicate frame may be replayed on reconnect.
    if(row.id<=received)continue;
    pending.push(row);queued.add(key);received=row.id;
   }
   if(pending.length>MAX_PENDING)return fallback('client-buffer-full');
   if(pending.length)schedule();
  }catch{fallback('invalid-frame');}
 }
 function resetEvent(event){
  try{
   const value=parse(event);
   if(!['history-missed','sequence-reset','generation-changed'].includes(value.reason)||!sequence(value.afterSequence)||!sequence(value.availableFrom)||!sequence(value.latestSequence)||value.afterSequence>value.latestSequence)throw Error('Invalid reset');
   if(typeof value.generation!=='string'||!/^[a-f0-9]{32}$/.test(value.generation))throw Error('Invalid generation');
   cancelPending();seen.clear();generation=value.generation;cursor=value.afterSequence;received=cursor;
   onReset(value);
  }catch{fallback('invalid-frame');}
 }
 function progressEvent(event){
  try{
   const value=parse(event);checkGeneration(value);
   if(value.operationProgress!==null&&!object(value.operationProgress))throw Error('Invalid progress');
   progressPending=true;progressValue=value.operationProgress;schedule();
  }catch{fallback('invalid-frame');}
 }
 function url(){
  if(!object(cap)||cap.supported!==true||cap.path!==PATH||(cap.schema!==undefined&&cap.schema!==1))return null;
  if(typeof apiBase!=='string'||/[?#\\]/.test(apiBase)||!location?.href)return null;
  const current=new URL(location.href),base=apiBase.replace(/\/$/,'');
  const endpoint=new URL(base+PATH,current);
  if(!['http:','https:'].includes(endpoint.protocol)||endpoint.origin!==current.origin||endpoint.username||endpoint.password)return null;
  endpoint.searchParams.set('after',String(cursor));
  const knownGeneration=generation??cap.generation;
  if(typeof knownGeneration==='string'&&/^[a-f0-9]{32}$/.test(knownGeneration))endpoint.searchParams.set('generation',knownGeneration);
  return endpoint.href;
 }
 function connect(){
  if(!wanted||destroyed||hidden||source||failed)return;
  if(!cap||cap.supported!==true){emitState('polling','capability-unavailable');return;}
  if(typeof Source!=='function')return fallback('eventsource-unsupported');
  let address;
  try{address=url();}catch{return fallback('invalid-endpoint');}
  if(!address)return fallback('invalid-endpoint');
  try{
   const next=new Source(address);source=next;
   const live=callback=>event=>{if(source===next&&wanted&&!hidden&&!destroyed)callback(event);};
   next.addEventListener('rows',live(rowsEvent));
   next.addEventListener('reset',live(resetEvent));
   next.addEventListener('progress',live(progressEvent));
   next.addEventListener('unavailable',live(()=>fallback('server-unavailable')));
   next.onopen=live(()=>emitState('streaming','open'));
   // Close on the FIRST error, including a missing route/404. No reconnect or
   // repeated route probes from routine status updates; retry is explicit.
   next.onerror=live(()=>fallback('stream-error'));
   emitState('connecting','capability-confirmed');
  }catch{fallback('construction-failed');}
 }
 function hide(){hidden=true;close();cancelPending();emitState('polling','page-hidden');}
 function show(){hidden=false;connect();}
 function attach(){
  if(listening)return;
  page.addEventListener?.('pagehide',hide);page.addEventListener?.('pageshow',show);listening=true;
 }
 function detach(){
  if(!listening)return;
  page.removeEventListener?.('pagehide',hide);page.removeEventListener?.('pageshow',show);listening=false;
 }
 const api={
  observe(status){
   if(destroyed)return snapshot();
   cap=object(status?.operationLogStream)?status.operationLogStream:null;
   if(cap?.supported!==true){close();cancelPending();if(wanted)emitState('polling','capability-unavailable');}
   else connect();
   return snapshot();
  },
  start(){
   if(destroyed)return false;
   const owner=pageOwners.get(page);
   if(owner&&owner!==api){emitState('polling','already-active');return false;}
   pageOwners.set(page,api);wanted=true;hidden=false;attach();connect();return true;
  },
  stop(){
   wanted=false;close();cancelPending();detach();
   if(pageOwners.get(page)===api)pageOwners.delete(page);
   emitState('stopped','explicit-stop');
  },
  retry(){if(destroyed)return false;failed=false;connect();return Boolean(source);},
  destroy(){api.stop();destroyed=true;},
  snapshot,
 };
 return Object.freeze(api);
}
