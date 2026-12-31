import test from 'node:test';
import assert from 'node:assert/strict';
import {createAccountSocialClient} from '../account-social-client.js';

const CODE='111222333',OTHER='444555666';
function fixture({busy=true,terminal='finished',cached=true,capability=true,action='guild.view'}={}){
 const calls=[],snapshots=[],queued=[],smart={path:'/api/action/smart.run',running:true,accounts:[{allyCode:CODE,current:'Campaign clears'}]};
 let accepted=false,polls=0;
 const target={id:'exact-command-id',allyCode:CODE,kind:action,status:'queued'};
 const client=createAccountSocialClient({apiBase:'',sleep:async()=>{},fetcher:async(url,options={})=>{
  calls.push({url,method:options.method||'GET',body:options.body&&JSON.parse(options.body),nonce:options.headers?.['X-Companion-Nonce']});
  if(url==='/api/status'){
   const row=accepted?{...target,status:++polls<2?'running':terminal,result:{management:{name:'Exact owner result'}}}:null;
   if(row&&terminal==='wrong-owner')row.allyCode=OTHER;
   if(row&&terminal==='wrong-kind')row.kind='guild.manage';
   if(row&&terminal==='failed')row.error='Native guild reconciliation required';
   return Response.json({busy,nonce:'fixture-nonce',savedAccounts:[{allyCode:CODE},{allyCode:OTHER}],
    accountRuns:{[CODE]:smart},liveControls:{guildCommands:capability,commands:row?[{...target,id:'stale-id',status:'finished',result:{management:{name:'Wrong stale result'}}},{...target,allyCode:OTHER,status:'finished'},row]:[]}});
  }
  if(url==='/api/live-controls'){
   accepted=true;assert.equal(options.method,'POST');return Response.json({commands:[target]},{status:202});
  }
  if(url.startsWith('/api/guild-management/cache?'))return Response.json({management:{name:'Cached owner result',readOnlyCached:cached}});
  if(url==='/api/live-controls/cancel')return Response.json({command:{...target,status:'cancelled'}});
  throw Error('Unexpected account action '+url);
 }});
 return {client,calls,snapshots,queued,smart,options:{onSnapshot:value=>snapshots.push(value),onQueued:value=>queued.push(value)}};
}

test('busy and idle guild reads queue one exact owner command and ignore Smart accountRuns',async()=>{
 for(const busy of [true,false]){
  const f=fixture({busy}),before=structuredClone(f.smart);
  const result=await f.client.run(CODE,'guild.view',{},f.options);
  assert.equal(result.management.name,'Exact owner result');assert.deepEqual(f.smart,before);
  const posts=f.calls.filter(call=>call.method==='POST');assert.equal(posts.length,1);
  assert.equal(posts[0].url,'/api/live-controls');assert.equal(posts[0].nonce,'fixture-nonce');
  assert.deepEqual({...posts[0].body,requestId:'present'},{allyCodes:[CODE],kind:'guild.view',payload:{},requestId:'present'});
  assert.ok(posts[0].body.requestId);assert.equal(f.snapshots.length,1);assert.equal(f.snapshots[0].management.readOnlyCached,true);
  assert.deepEqual(f.queued.map(row=>row.status),['queued','running','finished']);
 }
});

test('display-cache responses without the explicit read-only marker are ignored',async()=>{
 const f=fixture({cached:false});await f.client.run(CODE,'guild.view',{},f.options);assert.deepEqual(f.snapshots,[]);
});

test('guild writes retain their exact settings payload and do not replace it with cached management',async()=>{
 const f=fixture({action:'guild.manage'}),payload={action:'settings',guildId:'fixture-guild',actorCode:CODE,settings:{name:'A changed guild',description:'Fixture',levelRequirement:65,enrollmentStatus:2}};
 await f.client.run(CODE,'guild.manage',payload,f.options);
 const post=f.calls.find(call=>call.url==='/api/live-controls');assert.deepEqual(post.body.payload,payload);
 assert.equal(post.body.kind,'guild.manage');assert.deepEqual(post.body.allyCodes,[CODE]);
 assert.equal(f.calls.some(call=>call.url.startsWith('/api/guild-management/cache')),false);assert.deepEqual(f.snapshots,[]);
});

test('failed, cancelled or changed command identities never fall back to Smart results or resend',async()=>{
 for(const terminal of ['failed','cancelled','wrong-owner','wrong-kind']){
  const f=fixture({terminal});await assert.rejects(f.client.run(CODE,'guild.view',{},f.options),/reconciliation|cancelled|no longer/);
  assert.equal(f.calls.filter(call=>call.method==='POST').length,1);
  assert.equal(f.calls.some(call=>call.url==='/api/accounts/action'),false);
 }
});

test('cancellation addresses the exact queued owner and command with the current nonce',async()=>{
 const f=fixture();const result=await f.client.cancelGuild(CODE,'exact-command-id');
 assert.equal(result.status,'cancelled');assert.deepEqual(f.calls.at(-1),{url:'/api/live-controls/cancel',method:'POST',body:{allyCode:CODE,commandId:'exact-command-id'},nonce:'fixture-nonce'});
 assert.equal(f.calls.some(call=>call.url==='/api/accounts/action'),false);
});

test('unsaved targets and unsupported busy actions send no command',async()=>{
 const f=fixture();await assert.rejects(f.client.run('999999999','guild.view'),/saved/);
 await assert.rejects(f.client.run(CODE,'territory.tw-enroll'),/Wait/);
 const legacy=fixture({capability:false});await assert.rejects(legacy.client.run(CODE,'guild.view'),/Wait/);
 assert.equal([...f.calls,...legacy.calls].some(call=>call.method==='POST'),false);
});
