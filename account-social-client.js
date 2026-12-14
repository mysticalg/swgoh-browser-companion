import {companionEndpoint} from './companion-endpoint.js';

export function createAccountSocialClient({fetcher=globalThis.fetch,sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms)),apiBase=companionEndpoint().apiBase}={}){
 async function status(){const response=await fetcher(apiBase+'/api/status',{cache:'no-store'});if(!response.ok)throw Error('The companion is unavailable.');return response.json();}
 async function run(code,action,payload={}){
  const before=await status();if(before.busy)throw Error('Wait for the current account activity to finish.');
  if(!(before.savedAccounts||[]).some(row=>String(row.allyCode)===String(code)))throw Error('Choose a saved account.');
  const response=await fetcher(apiBase+'/api/accounts/action',{method:'POST',headers:{'Content-Type':'application/json','X-Companion-Nonce':before.nonce},body:JSON.stringify({allyCode:String(code),path:'/api/action/'+action,payload})});
  const accepted=await response.json();if(!response.ok)throw Error(accepted.error||'The account action could not be started.');
  for(let attempt=0;attempt<240;attempt++){
   await sleep(750);const next=await status(),job=next.accountRuns?.[code];
   if(!job||job.path!=='/api/action/'+action)throw Error('The account action changed; refresh before trying again.');
   if(!job.running){const account=job.accounts?.[0],result=account?.result;if(job.error||account?.error||account?.ok===false||result?.error)throw Error(account?.error||result?.error||job.error);return result||{};}
  }
  throw Error('The account action is still running. Check its progress before sending another request.');
 }
 return {status,run,async makeAllies(source,target){
  if(String(source)===String(target))throw Error('Choose two different accounts.');
  const first=await run(source,'social.ally',{targetAllyCode:String(target)});
  if(first.status==='allied')return first;
  return run(target,'social.ally',{targetAllyCode:String(source)});
 }};
}
