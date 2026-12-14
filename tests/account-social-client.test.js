import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createAccountSocialClient} from '../account-social-client.js';

function fixture({busy=false,error=false}={}){
 const calls=[];let job=null;const client=createAccountSocialClient({apiBase:'',sleep:async()=>{},fetcher:async(url,options={})=>{
  if(url==='/api/status')return Response.json({busy,nonce:'fixture',savedAccounts:[{allyCode:'111222333'},{allyCode:'444555666'}],accountRuns:job?{[job.code]:{path:job.path,running:false,accounts:[error?{ok:false,error:'Native rejection'}:{ok:true,result:{status:job.code==='111222333'?'pending':'allied'}}]}}:{}});
  assert.equal(url,'/api/accounts/action');const body=JSON.parse(options.body);calls.push(body);job={code:body.allyCode,path:body.path};return Response.json({running:true},{status:202});
 }});return {client,calls};
}
test('Make allies explicitly sends then accepts on the two selected saved accounts',async()=>{
 const {client,calls}=fixture();assert.equal((await client.makeAllies('111222333','444555666')).status,'allied');
 assert.deepEqual(calls,[{allyCode:'111222333',path:'/api/action/social.ally',payload:{targetAllyCode:'444555666'}},{allyCode:'444555666',path:'/api/action/social.ally',payload:{targetAllyCode:'111222333'}}]);
});
test('Busy, unsaved and self selections cannot send actions',async()=>{
 const {client,calls}=fixture({busy:true});await assert.rejects(client.run('111222333','guild.view'),/Wait/);assert.equal(calls.length,0);
 const normal=fixture();await assert.rejects(normal.client.run('unknown','guild.view'),/saved/);await assert.rejects(normal.client.makeAllies('111222333','111222333'),/different/);assert.equal(normal.calls.length,0);
});
test('A native failure is surfaced once and stops the second account action',async()=>{
 const {client,calls}=fixture({error:true});await assert.rejects(client.makeAllies('111222333','444555666'),/Native rejection/);assert.equal(calls.length,1);
});
