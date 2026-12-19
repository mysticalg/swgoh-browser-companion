// Inject the documented @oai/sky client from Codex node_repl. No OS-input fallback.
// Every action consumes a fresh screenshot and requires a semantic decision from
// the connected visual agent. This module never fabricates battle outcomes.
export class OfficialClientDriver {
 constructor(sky,{base='http://127.0.0.1:5185',onObservation=()=>{}}={}){this.sky=sky;this.base=base;this.onObservation=onObservation;this.observation=null;this.energyPermit=null;}
 async status(){const r=await fetch(this.base+'/api/status',{cache:'no-store'});if(!r.ok)throw Error('Local helper unavailable');return r.json();}
 async request(action,payload={}){
  const s=await this.status();if(s.busy)throw Error('Helper busy; wait for its current action.');
  const r=await fetch(this.base+'/api/action/native.'+action,{method:'POST',headers:{Origin:this.base,'Content-Type':'application/json','X-Companion-Nonce':s.nonce},body:JSON.stringify(payload)});
  if(!r.ok)throw Error((await r.json()).error||'Native job request rejected');
  for(let i=0;i<80;i++){await new Promise(r=>setTimeout(r,250));const state=await this.status();if(!state.busy){const result=state.actionResults?.['native.'+action];if(result?.error)throw Error(result.error);return result;}}
  throw Error('Helper result uncertain. Reobserve status; do not retry an energy action.');
 }
 async connect(observedAllyCode){
  const code=String(observedAllyCode??'').replace(/[- ]/g,'');
  if(!/^\d{9}$/.test(code))throw Error('Read the nine-digit ally code from the official client first.');
  return this.request('heartbeat',{driver:'codex-sky-v1',observedAllyCode:code});
 }
 async observe(){
  const apps=await this.sky.list_apps();const windows=apps.filter(a=>/SWGoH\.exe$/i.test(a.id)).flatMap(a=>a.windows);
  if(windows.length!==1)throw Error('Expected exactly one official SWGoH window.');
  const window=await this.sky.get_window({id:windows[0].id,app:windows[0].app});
  this.observation=await this.sky.get_window_state({window,include_screenshot:true,include_text:true});
  await this.onObservation(this.observation);return this.observation;
 }
 async reserveBattle(job,observed){
  if(!this.observation)throw Error('Observe the actual squad screen first.');
  const permit=await this.request('before',{token:job.token,mission:observed.mission,squad:observed.squad});
  this.energyPermit=permit.permit?{ticket:permit.ticket,token:job.token}:null;return permit;
 }
 async ensureEntryEnergy(job,{mission,observedRefillPrice}){
  if(!this.observation?.screenshots?.length)throw Error('Observe the official mission/refill screen first.');
  return this.request('preflight',{token:job.token,mission,observedRefillPrice});
 }
 async act(decision){
  const observation=this.observation;this.observation=null;
  if(!observation?.screenshots?.length)throw Error('A fresh official-client screenshot is required before every action.');
  if(decision.spendsEnergy&&(!this.energyPermit||this.energyPermit.consumed))throw Error('No one-use energy permit for this battle.');
  if(decision.premium||decision.upgrade||decision.claim||decision.purchase)throw Error('Premium purchases, upgrades and claims are outside the combat driver.');
  const input={window:observation.window,screenshotId:observation.screenshots[0].id};
  if(decision.spendsEnergy)this.energyPermit={...this.energyPermit,consumed:true};
  if(decision.kind==='click')await this.sky.click({...input,x:decision.x,y:decision.y});
  else if(decision.kind==='key'&&/^(Escape|Return|space|[1-9]|[a-z])$/.test(decision.key))await this.sky.press_key({window:input.window,key:decision.key});
  else if(decision.kind==='search'&&typeof decision.text==='string'&&/^[\p{L}\p{N} '\-().]{1,70}$/u.test(decision.text))await this.sky.type_text({window:input.window,text:decision.text});
  else throw Error('Unsupported or unsafe native UI action.');
  return this.observe();
 }
 async verify(job,observedOutcome){
  if(!this.energyPermit?.consumed)throw Error('No observed battle entry to verify.');
  const {ticket}=this.energyPermit;this.energyPermit=null;
  return this.request('verify',{token:job.token,ticket,observedOutcome});
 }
 async cancel(job){return this.request('cancel',{token:job.token});}
}
