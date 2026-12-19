// Optional view selection inside the EXISTING single status polling loop.
// No timer, event listener, request, account mutation or snapshot cache on creation.
const FULL='/api/status',COMPACT='/api/status?view=compact-v1';
const knownViews=new Set(['scene','overview','connection','tasks','inspect']);
export function statusNeedsFull({view='unknown',detailsRequired=false,rawStatusRequired=false}={}) {
 return !knownViews.has(view)||view==='tasks'||view==='inspect'||detailsRequired===true||rawStatusRequired===true;
}
export function statusDetailsAvailable(status){return Boolean(status&&typeof status==='object'&&!Array.isArray(status)&&status.statusTransport?.detailCoverage!=='historical-detail-snapshots-omitted');}
export function readStatusPollContext(doc=globalThis.document){
 const dialog=doc?.querySelector?.('#accountdialog');if(!dialog)return {view:'unknown'};
 if(!dialog.open)return {view:'scene'};
 const view=dialog.dataset?.dashboardView;
 return {view:['overview','tasks','connection'].includes(view)?view:'unknown'};
}
export function createStatusPollPolicy({enabled=true}={}){
 if(typeof enabled!=='boolean')throw TypeError('Explicit status transport policy required');
 let advertised=false,unavailable=false;
 function plan(context){const compact=enabled&&advertised&&!unavailable&&!statusNeedsFull(context);return {path:compact?COMPACT:FULL,view:compact?'compact-v1':'full'};}
 function observe(data){if(data?.statusTransport?.schema===1&&data.statusTransport.capabilities?.compactV1===true)advertised=true;}
 return Object.freeze({plan,observe,detailsAvailable:statusDetailsAvailable,
  async request(fetcher,context){if(typeof fetcher!=='function')throw TypeError('Existing single-poll fetch function required');let selected=plan(context),response=await fetcher(selected.path,{cache:'no-store'});
   // Exactly ONE legacy fallback in this SAME poll; no added polling loop and
   // no unconfirmed merge of old full details into a fresh compact snapshot.
   if(selected.view==='compact-v1'&&response.status===404){unavailable=true;selected={path:FULL,view:'full'};response=await fetcher(selected.path,{cache:'no-store'});}
   if(!response.ok){const e=new Error('Companion status unavailable');e.status=response.status;throw e;}
   const data=await response.json();observe(data);return {data,response,view:selected.view,detailsAvailable:statusDetailsAvailable(data)};
  },snapshot:()=>({enabled,advertised,unavailable}),reset(){advertised=false;unavailable=false;}});
}
