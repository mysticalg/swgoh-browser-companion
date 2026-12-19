import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {createStatusPollPolicy,readStatusPollContext,statusNeedsFull,statusDetailsAvailable} from '../status-poll-policy.js';
const source=await fs.readFile(new URL('../account-roster.js',import.meta.url),'utf8');
const pollSource=source.slice(source.indexOf('async function poll(){'),source.indexOf('\nconst statusViewObserver='));
const cap={schema:1,view:'full',capabilities:{compactV1:true},detailCoverage:'full'};
const reply=(data,status=200)=>({ok:status===200,status,json:async()=>structuredClone(data)});
function owner(fetcher){
 const dialog={open:false,dataset:{}},doc={querySelector:()=>dialog};
 const make=new Function('apiFetch','document','statusPollPolicy','readStatusPollContext',`
  let nonce='',timer=null,pollFlight=null,pollGeneration=0;const shown=[],delays=[],connectButton={};
  const $=()=>({});const setConnectionStatus=()=>{};const show=value=>shown.push(value);const schedulePoll=delay=>delays.push(delay);
  ${pollSource}
  return {poll,shown,delays,invalidate(){pollGeneration++;},nonce:()=>nonce};`);
 return {...make(fetcher,doc,createStatusPollPolicy(),readStatusPollContext),dialog};
}

test('actual status poll owner handshakes then selects compact scene/overview and full tasks/inspection/unknown',async()=>{
 const calls=[],f=owner(async path=>{calls.push(path);return reply({nonce:'fresh-'+calls.length,busy:false,statusTransport:{...cap,view:path.includes('?')?'compact-v1':'full'}});});
 await f.poll();await f.poll();f.dialog.open=true;f.dialog.dataset.dashboardView='overview';await f.poll();
 for(const view of ['tasks','inspect','unknown']){f.dialog.dataset.dashboardView=view;await f.poll();}
 assert.deepEqual(calls,['/api/status','/api/status?view=compact-v1','/api/status?view=compact-v1','/api/status','/api/status','/api/status']);
 assert.equal(f.nonce(),'fresh-6');assert.equal(f.shown.length,6);assert(f.delays.every(delay=>delay===5000));
});

test('actual poll keeps one flight and discards an old-view response before scheduling the existing poll again',async()=>{
 let release,reads=0;const f=owner(()=>{reads++;return new Promise(resolve=>{release=()=>resolve(reply({nonce:'stale',busy:true,statusTransport:cap}));});});
 const a=f.poll(),b=f.poll();assert.equal(reads,1);f.invalidate();release();await Promise.all([a,b]);assert.equal(f.shown.length,0);assert.equal(f.nonce(),'');assert.deepEqual(f.delays,[0]);
});

test('actual poll performs only the policy bounded legacy fallback when compact is unsupported',async()=>{
 const calls=[],f=owner(async path=>{calls.push(path);return reply({nonce:'fixture',busy:true,statusTransport:cap},path.includes('?')?404:200);});
 await f.poll();await f.poll();await f.poll();assert.deepEqual(calls,['/api/status','/api/status?view=compact-v1','/api/status','/api/status']);assert.equal(f.shown.length,3);assert.deepEqual(f.delays,[1000,1000,1000]);
});

test('actual task-detail gate hides unavailable compact details until full status arrives and restores owner state',()=>{
 const attributes=new Map([['aria-busy','false']]),profile={inert:false,style:{visibility:'visible'},getAttribute:key=>attributes.get(key)??null,setAttribute:(key,value)=>attributes.set(key,value),removeAttribute:key=>attributes.delete(key)};
 const dialog={open:false,dataset:{},querySelector:()=>({after(){}})},doc={querySelector:()=>dialog};
 const start=source.indexOf('function updateStatusDetailsView('),end=source.indexOf('\nconst ACCOUNT_PORTRAITS=',start),body=source.slice(start,end);
 const make=new Function('document','dialog','$','el','statusNeedsFull','readStatusPollContext','statusDetailsAvailable',`let lastStatus=null,statusDetailsNotice=null,statusDetailOwner=null;${body};return {update:updateStatusDetailsView,notice:()=>statusDetailsNotice};`);
 const f=make(doc,dialog,()=>profile,()=>({hidden:true,setAttribute(){}}),statusNeedsFull,readStatusPollContext,statusDetailsAvailable),compact={statusTransport:{detailCoverage:'historical-detail-snapshots-omitted'}};
 f.update(compact);assert.equal(profile.style.visibility,'visible');dialog.open=true;dialog.dataset.dashboardView='tasks';f.update(compact);assert.equal(profile.style.visibility,'hidden');assert.equal(profile.inert,true);assert.equal(f.notice().hidden,false);
 f.update({statusTransport:cap});assert.equal(profile.style.visibility,'visible');assert.equal(profile.inert,false);assert.equal(attributes.get('aria-busy'),'false');assert.equal(f.notice().hidden,true);
 assert(source.includes('if(statusDetailsAvailable(raw)&&keys.panels!==lastKeys.panels)'));
});
