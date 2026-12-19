import {newStatisticsStore,ingestStatistics,normalizeStatisticsCode} from './statistics-model.js';
import {emptyTelemetryStore,applyTelemetryPage} from './statistics-telemetry.js';

export const STATISTICS_DB_NAME='swgoh-statistics-cache-v1';
export const STATISTICS_LEGACY_KEYS=Object.freeze({progress:'swgoh-progress-history-v1',telemetry:'swgoh-confirmed-telemetry-v1'});
export const STATISTICS_CLEAR_KEY='swgoh-statistics-cache-clear-v1';
const MAX_PENDING=64,RETRY_MS=30000;
const clone=value=>structuredClone(value);
const valid=value=>value?.version===2&&Array.isArray(value.rows)&&value.accounts&&typeof value.accounts==='object'&&!Array.isArray(value.accounts);
const empty=kind=>kind==='progress'?newStatisticsStore():emptyTelemetryStore();
const pick=(value,keys)=>Object.fromEntries(keys.filter(key=>value&&key in value).map(key=>[key,value[key]]));
function storageDefault(){try{return globalThis.localStorage??null;}catch{return null;}}
function idbDefault(){try{return globalThis.indexedDB??null;}catch{return null;}}
function channelDefault(){return globalThis.window===globalThis&&typeof BroadcastChannel==='function'?new BroadcastChannel(STATISTICS_DB_NAME):null;}
const newerStamp=(a,b)=>Boolean(a&&(!b||a.at>b.at||a.at===b.at&&a.id>b.id));
function readClear(storage){try{const value=JSON.parse(storage?.getItem(STATISTICS_CLEAR_KEY)||'null');return Number.isSafeInteger(value?.at)&&typeof value.id==='string'?value:null;}catch{return null;}}
function legacy(storage,kind){
 try{
  const value=JSON.parse(storage?.getItem(STATISTICS_LEGACY_KEYS[kind])||'null');
  if(valid(value))return value;
  const store=empty(kind);
  if(kind==='progress'&&Array.isArray(value))for(const row of value.filter(row=>row?.code&&row.metrics&&Number.isFinite(Number(row.t))).sort((a,b)=>a.t-b.t))ingestStatistics(store,[{code:normalizeStatisticsCode(row.code),profile:{name:row.name},metrics:row.metrics}],[],Number(row.t));
  return store;
 }catch{return empty(kind);}
}
function captureObservation(profiles,events,combatEvents,now){
 const rows=profiles.map(row=>({code:row.code,metrics:row.metrics,profile:pick(row.profile,['allyCode','name','syncedAt','balanceSyncedAt','snapshotRevision','currencies','energy','objectives','inventoryItems'])}));
 const logs=events.map(row=>pick(row,['id','time','accountName','message','level','snapshotRevision','rewardItems']));
 const combat=combatEvents.map(row=>pick(row,['source','confirmed','eventId','allyCode','occurredAt','metrics']));
 return clone({profiles:rows,events:logs,combatEvents:combat,now});
}
export function reduceStatisticsCacheValue(kind,current,payload,metricsForProfile){
 const next=clone(current);
 if(kind==='progress'){
  // Preserve the existing caller's write-only-on-changed rule, including its
  // treatment of ledger metadata on an otherwise unchanged observation.
  return ingestStatistics(next,payload.profiles,payload.events,payload.now,payload.combatEvents)?next:current;
 }
 const changed=applyTelemetryPage(next,payload,metricsForProfile);
 // A page may advance only the cursor. It still must become durable.
 return changed||next.telemetryCursor!==current.telemetryCursor||next.retentionGap!==current.retentionGap?next:current;
}

/** Synchronous chart reads, optimistic operations, serialized IDB reducers.
 * Legacy localStorage values are read once and remain untouched backups.
 * Only an explicit clear removes them, after its durable epoch commits.
 */
export function createStatisticsCache({indexedDB=idbDefault(),storage=storageDefault(),metricsForProfile,onChange=()=>{},channel=channelDefault(),eventTarget=globalThis.window}={}){
 if(typeof metricsForProfile!=='function')throw TypeError('Statistics metric projection required');
 const seeds={progress:legacy(storage,'progress'),telemetry:legacy(storage,'telemetry')};
 const seedMarkers={progress:seeds.progress._statisticsFallback,telemetry:seeds.telemetry._statisticsFallback};
 const fallbackSeed=Boolean(seeds.progress._statisticsFallback||seeds.telemetry._statisticsFallback);
 for(const value of Object.values(seeds))delete value._statisticsFallback;
 const initialClear=readClear(storage);
 const seedAfterClear=(kind,stamp)=>stamp&&seedMarkers[kind]?.clearStamp?.at===stamp.at&&seedMarkers[kind]?.clearStamp?.id===stamp.id?clone(seeds[kind]):empty(kind);
 let base={epoch:0,revision:-1,clearStamp:null,...clone(seeds)},memory=initialClear?{progress:seedAfterClear('progress',initialClear),telemetry:seedAfterClear('telemetry',initialClear)}:{...clone(seeds)},pending=[],nextId=0,generation=0,clearToken=null;
 let dead=false,hydrated=false,lastObservation=null,db=null,openFlight=null,processing=null,mode=indexedDB?'opening':'memory',failure=indexedDB?null:'unavailable';
 let frozen=!indexedDB||fallbackSeed,retryAt=0,legacyRetryAt=0;const fallbackDirty=new Set(),fallbackCopies=new Map();
 const emit=()=>{if(!dead)onChange();};
 function saveFallback(){
  if(Date.now()<legacyRetryAt)return;
  for(const kind of fallbackDirty){try{if(!storage?.setItem)throw Error('Storage unavailable');const raw=JSON.stringify({...memory[kind],_statisticsFallback:{epoch:base.epoch,revision:base.revision,clearStamp:readClear(storage)||base.clearStamp}});storage.setItem(STATISTICS_LEGACY_KEYS[kind],raw);fallbackCopies.set(kind,raw);fallbackDirty.delete(kind);mode='legacy';}catch(error){mode='memory';failure=String(error?.name||'unavailable');legacyRetryAt=Date.now()+RETRY_MS;break;}}
 }
 function acknowledgeFallback(kind){
  const raw=fallbackCopies.get(kind);if(!raw)return;
  try{if(storage?.getItem(STATISTICS_LEGACY_KEYS[kind])===raw){const value=JSON.parse(raw);delete value._statisticsFallback;storage.setItem(STATISTICS_LEGACY_KEYS[kind],JSON.stringify(value));}fallbackCopies.delete(kind);}catch{}
 }
 const fail=error=>{mode='memory';failure=String(error?.name||'unavailable');retryAt=Date.now()+RETRY_MS;if(['SecurityError','NotAllowedError','blocked'].includes(failure)){frozen=true;pending=pending.filter(op=>op.kind==='clear');}saveFallback();emit();};
 const reduce=(kind,value,payload)=>reduceStatisticsCacheValue(kind,value,payload,metricsForProfile);
 function rebuild(){
  memory={progress:base.progress,telemetry:base.telemetry};let epoch=base.epoch;const cleared=new Map();
  for(const op of pending){
   if(op.kind==='clear'){epoch++;cleared.set(op.id,epoch);memory={progress:empty('progress'),telemetry:empty('telemetry')};continue;}
   if(op.clearToken?cleared.has(op.clearToken):op.epoch===epoch)memory={...memory,[op.kind]:reduce(op.kind,memory[op.kind],op.payload)};
  }
 }
 function accept(bundle){
  if(dead||bundle.revision<base.revision)return;
  const knownClear=newerStamp(initialClear,base.clearStamp)?initialClear:base.clearStamp;
  if(frozen&&!bundle.fresh&&!newerStamp(bundle.clearStamp,knownClear)){
   if(JSON.stringify(bundle.progress)===JSON.stringify(memory.progress)&&JSON.stringify(bundle.telemetry)===JSON.stringify(memory.telemetry))frozen=false;
   else{base=bundle;mode=fallbackDirty.size?'memory':'legacy';failure=failure||'fallback-preserved';emit();return;}
  }
  if(bundle.fresh){frozen=false;mode='durable';failure=null;}
  if(bundle.epoch!==base.epoch){generation++;pending=pending.filter(op=>op.kind==='clear'||op.clearToken||op.epoch===bundle.epoch);if(newerStamp(bundle.clearStamp,knownClear)){frozen=false;fallbackDirty.clear();fallbackCopies.clear();mode='durable';failure=null;}}
  base=bundle;rebuild();emit();
 }
 function open(){
  if(dead)return Promise.reject(Error('Cache closed'));
  if(db)return Promise.resolve(db);
  if(openFlight)return openFlight;
  openFlight=new Promise((resolve,reject)=>{
   if(!indexedDB){reject(Error('IndexedDB unavailable'));return;}
   let request,settled=false;try{request=indexedDB.open(STATISTICS_DB_NAME,1);}catch(error){reject(error);return;}
   request.onupgradeneeded=()=>{if(!request.result.objectStoreNames.contains('cache'))request.result.createObjectStore('cache',{keyPath:'key'});};
   request.onerror=()=>{settled=true;reject(request.error||Error('IndexedDB open failed'));};
   request.onblocked=()=>{settled=true;reject(Object.assign(Error('IndexedDB blocked'),{name:'blocked'}));};
   request.onsuccess=()=>{
    if(dead||settled){request.result.close();reject(Error('Cache closed'));return;}
    settled=true;const opened=request.result;db=opened;opened.onversionchange=()=>{opened.close();if(db===opened){db=null;openFlight=null;fail({name:'versionchange'});}};resolve(opened);
   };
  }).finally(()=>{openFlight=null;});return openFlight;
 }
 function transaction(database,readOnly,operations=[]){
  return new Promise((resolve,reject)=>{
   let tx,result;try{tx=database.transaction('cache',readOnly?'readonly':'readwrite');}catch(error){reject(error);return;}
   const store=tx.objectStore('cache'),records={};let remaining=3;
   tx.onerror=()=>{};tx.onabort=()=>reject(tx.error||Error('IndexedDB transaction aborted'));tx.oncomplete=()=>resolve(result);
   for(const key of ['meta','progress','telemetry']){
    const request=store.get(key);
    request.onsuccess=()=>{
     records[key]=request.result;if(--remaining)return;
     try{
      const fresh=!records.meta,meta=records.meta?.value||{epoch:0,revision:0,clearStamp:null};
      let bundle={epoch:meta.epoch,revision:meta.revision,clearStamp:meta.clearStamp||null,progress:valid(records.progress?.value)?records.progress.value:clone(fresh?(frozen?memory.progress:seeds.progress):empty('progress')),telemetry:valid(records.telemetry?.value)?records.telemetry.value:clone(fresh?(frozen?memory.telemetry:seeds.telemetry):empty('telemetry'))};
      const dirty=new Set();if(!readOnly&&fresh){dirty.add('progress');dirty.add('telemetry');}
      const persistedClear=readClear(storage);
      if(newerStamp(persistedClear,bundle.clearStamp)){bundle={epoch:bundle.epoch+1,revision:bundle.revision,clearStamp:persistedClear,progress:fresh&&frozen?clone(memory.progress):seedAfterClear('progress',persistedClear),telemetry:fresh&&frozen?clone(memory.telemetry):seedAfterClear('telemetry',persistedClear)};dirty.add('progress');dirty.add('telemetry');}
      const cleared=new Map();
      for(const op of operations){
       if(op.kind==='clear'){if(newerStamp(op.stamp,bundle.clearStamp)){bundle={epoch:bundle.epoch+1,revision:bundle.revision,clearStamp:op.stamp,progress:empty('progress'),telemetry:empty('telemetry')};dirty.add('progress');dirty.add('telemetry');}if(!newerStamp(bundle.clearStamp,op.stamp))cleared.set(op.id,bundle.epoch);continue;}
       if(op.clearToken?!cleared.has(op.clearToken):op.epoch!==bundle.epoch)continue;
       const value=reduce(op.kind,bundle[op.kind],op.payload);if(value!==bundle[op.kind]){bundle[op.kind]=value;dirty.add(op.kind);}
      }
      if(!readOnly&&dirty.size){bundle.revision++;for(const key of dirty)store.put({key,value:bundle[key]});store.put({key:'meta',value:{epoch:bundle.epoch,revision:bundle.revision,clearStamp:bundle.clearStamp}});}
      result={...bundle,fresh,cleared:[...cleared]};
     }catch(error){result=null;try{tx.abort();}catch{}reject(error);}
    };
   }
  });
 }
 async function hydrate(){
  if(!indexedDB){hydrated=true;mode=storage?.setItem?'legacy':'memory';return;}
  try{const database=await open(),bundle=await transaction(database,false);mode='durable';failure=null;accept(bundle);}catch(error){if(!dead)fail(error);}finally{hydrated=true;}
 }
 const ready=hydrate();
 async function flush(){
  if(dead)return;if(processing)return processing;
  if(!indexedDB||frozen||Date.now()<retryAt){saveFallback();return;}
  processing=(async()=>{
   await ready;
   while(pending.length&&!dead){
    const batch=pending.slice(),database=await open(),bundle=await transaction(database,false,batch),ids=new Set(batch.map(op=>op.id));
    pending=pending.filter(op=>!ids.has(op.id));
    for(const kind of ['progress','telemetry'])if(!pending.some(op=>op.kind===kind)){fallbackDirty.delete(kind);if(!frozen)acknowledgeFallback(kind);}
    for(const [token,epoch] of bundle.cleared){
     for(const op of pending)if(op.clearToken===token){delete op.clearToken;op.epoch=epoch;}
     if(clearToken===token)clearToken=null;
     for(const key of Object.values(STATISTICS_LEGACY_KEYS))try{storage?.removeItem(key);}catch{}
    }
    if(!frozen){mode='durable';failure=null;}accept(bundle);
    channel?.postMessage?.({revision:bundle.revision,epoch:bundle.epoch});
   }
  })().catch(error=>{if(!dead)fail(error);}).finally(()=>{processing=null;});return processing;
 }
 function enqueue(kind,payload,force=false){
  if(dead)return false;
  const value=reduce(kind,memory[kind],payload),changed=value!==memory[kind];
  if(changed)memory={...memory,[kind]:value};
  if(changed)fallbackDirty.add(kind);
  if(!frozen&&(changed||force||!hydrated))pending.push({id:++nextId,kind,payload,epoch:base.epoch,...(clearToken?{clearToken}:{})});
  if(pending.length>MAX_PENDING){frozen=true;pending=[];mode='memory';failure='pending-capacity';saveFallback();}
  if(changed)emit();
  void flush();return changed;
 }
 async function refresh(){
  if(dead||!indexedDB)return;retryAt=0;try{await ready;const bundle=await transaction(await open(),false);mode='durable';failure=null;accept(bundle);if(pending.length)void flush();}catch(error){if(!dead)fail(error);}
 }
 const message=()=>{void refresh();},focus=()=>{void refresh();};
 channel?.addEventListener?.('message',message);eventTarget?.addEventListener?.('focus',focus);
 return Object.freeze({ready,
  read:kind=>memory[kind],token:()=>generation,
  status:()=>({mode,failure,pending:pending.length,revision:base.revision,epoch:base.epoch,frozen}),
  observe(profiles,events=[],now=Date.now(),combatEvents=[]){
   const payload=captureObservation(profiles,events,combatEvents,now);
   const signature=JSON.stringify([payload.profiles.map(row=>row.profile.snapshotRevision?[row.code,row.profile.snapshotRevision,row.profile.balanceSyncedAt,row.profile.syncedAt,row.metrics]:row),payload.events,payload.combatEvents,Math.floor(now/300000)]);
   const force=signature!==lastObservation;lastObservation=signature;
   return enqueue('progress',payload,force);
  },
  telemetry(page){return enqueue('telemetry',clone(page));},
  async clear(){if(dead)return;generation++;lastObservation=null;fallbackDirty.clear();fallbackCopies.clear();const previous=readClear(storage),stamp={at:Math.max(Date.now(),previous?.at||0,base.clearStamp?.at||0)+1,id:globalThis.crypto?.randomUUID?.()||Math.random().toString(36)};let saved=false;for(const key of Object.values(STATISTICS_LEGACY_KEYS))try{storage?.removeItem(key);}catch{}try{storage?.setItem(STATISTICS_CLEAR_KEY,JSON.stringify(stamp));saved=Boolean(storage?.setItem);}catch{}
   const op={id:++nextId,kind:'clear',stamp};pending=[op];clearToken=op.id;frozen=!indexedDB;retryAt=0;memory={progress:empty('progress'),telemetry:empty('telemetry')};emit();await flush();return saved||!pending.some(row=>row.id===op.id);},
  retry(){retryAt=0;legacyRetryAt=0;return flush();},refresh,whenSettled:async()=>{await ready;await processing;},
  close(){if(dead)return;dead=true;db?.close();db=null;channel?.removeEventListener?.('message',message);channel?.close?.();eventTarget?.removeEventListener?.('focus',focus);},
 });
}
