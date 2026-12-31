import {companionEndpoint} from './companion-endpoint.js';

export function createAccountSocialClient({fetcher=globalThis.fetch,sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms)),apiBase=companionEndpoint().apiBase}={}){
 async function status(){const response=await fetcher(apiBase+'/api/status',{cache:'no-store'});if(!response.ok)throw Error('The companion is unavailable.');return response.json();}
 async function cancelGuild(code,commandId){
  const before=await status();
  const response=await fetcher(apiBase+'/api/live-controls/cancel',{method:'POST',headers:{'Content-Type':'application/json','X-Companion-Nonce':before.nonce},body:JSON.stringify({allyCode:String(code),commandId})});
  const result=await response.json();if(!response.ok)throw Error(result.error||'The queued command could not be cancelled.');return result.command;
 }
 async function queuedGuild(code,action,payload,before,options){
  const requestId=globalThis.crypto?.randomUUID?.()||Date.now().toString(36)+'-'+Math.random().toString(36).slice(2);
  const response=await fetcher(apiBase+'/api/live-controls',{method:'POST',headers:{'Content-Type':'application/json','X-Companion-Nonce':before.nonce},body:JSON.stringify({allyCodes:[String(code)],kind:action,payload,requestId})});
  const accepted=await response.json();if(!response.ok)throw Error(accepted.error||'The guild command could not be queued.');
  const command=accepted.commands?.find(row=>String(row.allyCode)===String(code)&&row.kind===action);
  if(!command?.id)throw Error('The queued guild command identity was not returned. Check the live command list before trying again.');
  options.onQueued?.(command);
  if(action==='guild.view'){
   try{const cached=await fetcher(apiBase+'/api/guild-management/cache?allyCode='+encodeURIComponent(code),{cache:'no-store'});if(cached.ok){const result=await cached.json();if(result.management?.readOnlyCached===true)options.onSnapshot?.(result);}}catch{/* A display-cache miss does not cancel the exact queued native read. */}
  }
  // A write may wait for a long Smart batch. Poll its immutable command ID;
  // accountRuns belongs to Smart and must never be substituted or replaced.
  for(let attempt=0;attempt<9600;attempt++){
   await sleep(750);const next=await status(),row=next.liveControls?.commands?.find(value=>value.id===command.id&&String(value.allyCode)===String(code)&&value.kind===action);
   if(!row)throw Error('The queued guild command is no longer in the live command list. Check the account before sending another request.');
   options.onQueued?.(row);
   if(row.status==='finished')return row.result||{};
   if(['failed','blocked','cancelled'].includes(row.status)){
    const error=Error(row.error||(row.status==='cancelled'?'Queued guild command cancelled.':'The guild command could not be confirmed. Refresh guild management before another change.'));error.cancelled=row.status==='cancelled';throw error;
   }
  }
  throw Error('The guild command remains queued. Check the live command list before sending another request.');
 }
 async function run(code,action,payload={},options={}){
  const before=await status();
  if(!(before.savedAccounts||[]).some(row=>String(row.allyCode)===String(code)))throw Error('Choose a saved account.');
  if(['guild.view','guild.manage'].includes(action)&&before.liveControls?.guildCommands)return queuedGuild(code,action,payload,before,options);
  if(before.busy){
   throw Error('Wait for the current account activity to finish.');
  }
  const response=await fetcher(apiBase+'/api/accounts/action',{method:'POST',headers:{'Content-Type':'application/json','X-Companion-Nonce':before.nonce},body:JSON.stringify({allyCode:String(code),path:'/api/action/'+action,payload})});
  const accepted=await response.json();if(!response.ok)throw Error(accepted.error||'The account action could not be started.');
  for(let attempt=0;attempt<240;attempt++){
   await sleep(750);const next=await status(),job=next.accountRuns?.[code];
   if(!job||job.path!=='/api/action/'+action)throw Error('The account action changed; refresh before trying again.');
   if(!job.running){const account=job.accounts?.[0],result=account?.result;if(job.error||account?.error||account?.ok===false||result?.error)throw Error(account?.error||result?.error||job.error);return result||{};}
  }
  throw Error('The account action is still running. Check its progress before sending another request.');
 }
 return {status,run,cancelGuild,async makeAllies(source,target){
  if(String(source)===String(target))throw Error('Choose two different accounts.');
  const first=await run(source,'social.ally',{targetAllyCode:String(target)});
  if(first.status==='allied')return first;
  return run(target,'social.ally',{targetAllyCode:String(source)});
 }};
}
