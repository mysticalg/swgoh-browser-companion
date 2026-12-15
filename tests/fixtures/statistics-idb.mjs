// Deterministic, in-memory IDB double for statistics persistence tests only.
// Writes are private to a transaction until oncomplete. All transactions on a
// database are serialized (a valid conservative schedule for the single store).
export function createStatisticsIdb(){
 const databases=new Map(),connections=[],blockedGets=[];
 let paused=false,abortPut=false,openFailure=null,connectionId=0,transactionId=0,scheduled=0;
 const clone=value=>value===undefined?undefined:structuredClone(value);
 const error=(message,name='AbortError')=>new DOMException(message,name);
 const later=fn=>{scheduled++;queueMicrotask(()=>{scheduled--;fn();});};
 const event=(target,extra={})=>({target,...extra});
 const log=[];

 function dispatch(request,type){request[type]?.(event(request));}
 function next(state){
  if(state.active||!state.queue.length)return;
  const tx=state.queue.shift();state.active=tx;tx._start();
 }
 function released(state){state.active=null;next(state);if(!state.active&&!state.queue.length)for(const resume of state.upgrades.splice(0))later(resume);}

 function makeTransaction(db,names,mode){
  const state=db._state,id=++transactionId,queue=[];
  let phase='pending',working=null,inFlight=false;
  const tx={
   mode,error:null,oncomplete:null,onabort:null,onerror:null,
   objectStore(name){
    if(!names.includes(name))throw error('Store is outside transaction scope','NotFoundError');
    const enqueue=(kind,key,value)=>{
     if(!['pending','active'].includes(phase))throw error('Transaction is inactive','TransactionInactiveError');
     if(kind!=='get'&&mode!=='readwrite')throw error('Readonly transaction','ReadOnlyError');
     const request={result:undefined,error:null,readyState:'pending',onsuccess:null,onerror:null,transaction:tx};
     queue.push({kind,key,value:clone(value),request,store:name});if(phase==='active')drain();return request;
    };
    return {
     get:key=>enqueue('get',key),
     put(value,key){const keyPath=state.meta.get(name)?.keyPath;if(key===undefined&&keyPath)key=value?.[keyPath];if(key===undefined)throw error('Key required','DataError');return enqueue('put',key,value);},
     delete:key=>enqueue('delete',key),
     name,
    };
   },
   abort(){abort(error('Transaction aborted'));},
   _start(){phase='active';working=new Map(names.map(name=>[name,new Map(state.stores.get(name))]));log.push({id,connection:db._id,mode,phase:'start'});drain();},
  };
  function abort(reason){
   if(['complete','aborted'].includes(phase))return;
   phase='aborted';tx.error=reason;log.push({id,connection:db._id,mode,phase:'abort'});
   const queued=state.queue.indexOf(tx);if(queued>=0)state.queue.splice(queued,1);
   later(()=>{try{tx.onabort?.(event(tx));}finally{if(state.active===tx)released(state);else next(state);}});
  }
  function finish(){
   if(phase!=='active'||inFlight)return;
   if(queue.length){drain();return;}
   phase='complete';if(mode==='readwrite')for(const [name,rows] of working)state.stores.set(name,rows);
   log.push({id,connection:db._id,mode,phase:'complete'});
   try{tx.oncomplete?.(event(tx));}finally{released(state);}
  }
  function perform(operation){
   if(phase!=='active')return;
   const {kind,key,value,request,store}=operation,rows=working.get(store);
   try{
    if(kind==='get')request.result=clone(rows.get(key));
    else if(kind==='put'){rows.set(key,clone(value));request.result=key;}
    else rows.delete(key);
    request.readyState='done';dispatch(request,'onsuccess');
   }catch(reason){
    request.error=reason;request.readyState='done';let prevented=false;
    try{request.onerror?.(event(request,{preventDefault(){prevented=true;}}));tx.onerror?.(event(tx));}finally{if(!prevented){abort(reason);return;}}
   }
   inFlight=false;
   if(kind==='put'&&abortPut){abortPut=false;later(()=>abort(error('Injected abort after successful put')));return;}
   drain();
  }
  function drain(){
   if(phase!=='active'||inFlight)return;
   if(!queue.length){later(finish);return;}
   inFlight=true;const operation=queue.shift();
   if(paused&&operation.kind==='get'){blockedGets.push(()=>later(()=>perform(operation)));return;}
   later(()=>perform(operation));
  }
  state.queue.push(tx);later(()=>next(state));return tx;
 }

 function makeDatabase(name,state){
  const db={
   name,_state:state,_id:++connectionId,closed:false,onversionchange:null,
   get version(){return state.version;},
   get objectStoreNames(){const names=[...state.stores.keys()];names.contains=name=>state.stores.has(name);return names;},
   createObjectStore(name,options={}){if(state.stores.has(name))throw error('Store already exists','ConstraintError');state.stores.set(name,new Map());state.meta.set(name,{keyPath:options.keyPath});return {name};},
   transaction(storeNames,mode='readonly'){
    if(db.closed)throw error('Database is closed','InvalidStateError');
    const names=typeof storeNames==='string'?[storeNames]:[...storeNames];
    if(names.some(name=>!state.stores.has(name)))throw error('Store does not exist','NotFoundError');
    if(!['readonly','readwrite'].includes(mode))throw new TypeError('Unsupported transaction mode');
    return makeTransaction(db,names,mode);
   },
   close(){if(db.closed)return;db.closed=true;for(const resume of state.upgrades.splice(0))later(resume);},
  };
  connections.push(db);return db;
 }
 const indexedDB={
  open(name,requestedVersion){
   const request={result:undefined,error:null,onsuccess:null,onerror:null,onblocked:null,onupgradeneeded:null};
   later(()=>{
    if(openFailure){request.error=openFailure;openFailure=null;dispatch(request,'onerror');return;}
    let state=databases.get(name);
    if(!state){state={version:0,stores:new Map(),meta:new Map(),queue:[],active:null,upgrades:[]};databases.set(name,state);}
    const version=requestedVersion??(state.version||1);
    if(version<state.version){request.error=error('Version is older than database','VersionError');dispatch(request,'onerror');return;}
    let notified=false;
    const completeOpen=()=>{
     if(version>state.version){
      if(!notified){notified=true;for(const db of connections.filter(db=>db._state===state&&!db.closed))db.onversionchange?.(event(db,{oldVersion:state.version,newVersion:version}));}
      if(state.active||state.queue.length||connections.some(db=>db._state===state&&!db.closed)){request.onblocked?.(event(request));state.upgrades.push(completeOpen);return;}
     }
     const db=makeDatabase(name,state);request.result=db;
     if(version>state.version){const oldVersion=state.version;state.version=version;try{request.onupgradeneeded?.(event(request,{oldVersion,newVersion:version}));}catch(reason){db.close();request.error=reason;dispatch(request,'onerror');return;}}
     later(()=>dispatch(request,'onsuccess'));
    };
    completeOpen();
   });
   return request;
  },
 };
 const controls={
  pauseHydration(){paused=true;},
  resumeHydration(){paused=false;for(const resume of blockedGets.splice(0))resume();},
  abortAfterNextPut(){abortPut=true;},
  failNextOpen(reason=error('Injected database open failure','UnknownError')){openFailure=reason;},
  versionChange(newVersion=2){for(const db of connections.filter(db=>!db.closed))db.onversionchange?.(event(db,{oldVersion:db.version,newVersion}));},
  inspect(key,storeName='cache',databaseName=[...databases.keys()][0]){const rows=databases.get(databaseName)?.stores.get(storeName);return clone(key===undefined?Object.fromEntries(rows||[]):rows?.get(key));},
  get connections(){return connections;},
  get transactionLog(){return clone(log);},
  get blockedReads(){return blockedGets.length;},
  async flush(){for(let i=0;i<100;i++){await new Promise(resolve=>setTimeout(resolve,0));if(!scheduled)return;}throw new Error('IDB fixture did not settle');},
 };
 return {indexedDB,controls};
}
