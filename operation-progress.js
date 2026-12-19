export function duration(seconds){
 if(!Number.isFinite(seconds))return '—';
 seconds=Math.max(0,Math.floor(seconds));const h=Math.floor(seconds/3600),m=Math.floor(seconds%3600/60),s=seconds%60;
 return h?`${h}h ${String(m).padStart(2,'0')}m ${String(s).padStart(2,'0')}s`:m?`${m}m ${String(s).padStart(2,'0')}s`:`${s}s`;
}
export function progressView(frame,busy,observedElapsed=0,now=Date.now()/1000){
 if(!frame||busy&&!frame.running)return {percent:null,progress:busy?'Run progress: waiting for helper details':'No active run',elapsed:duration(observedElapsed),elapsedLabel:'Observed',eta:busy?'Unavailable':'—',explanation:'This helper has not supplied run timings. Observed time starts when this page sees the operation.',requests:'',path:''};
 const age=frame.running&&Number.isFinite(frame.sampledAt)?Math.max(0,now-frame.sampledAt):0;
 const elapsed=Math.max(0,(Number(frame.elapsedSeconds)||0)+age),percent=Number.isFinite(frame.percent)?Math.min(100,Math.max(0,frame.percent)):null;
 const eta=frame.etaSeconds;
 return {percent,progress:frame.error?'Run stopped':percent===null?'Run progress: total not known':`Run ${percent.toFixed(1).replace(/\.0$/,'')}%`,elapsed:duration(elapsed),elapsedLabel:'Elapsed',eta:frame.error?'Stopped':Number.isFinite(eta)?`${frame.running?'≈ ':''}${duration(eta)}${frame.running?' (rough)':''}`:frame.running?(percent===null?'Unavailable':'Estimating…'):'—',explanation:frame.etaBasis||'Estimate based on completed stages.',requests:`${Number(frame.requests)||0} requests`,path:[frame.stage?`${frame.stage.completed}/${frame.stage.total} planned stages (up to)`:null,...(frame.path||[])].filter(Boolean).join(' › ')};
}
const verifiedJourneyLogs=[
 [/(?:Attempt to inflict Thermal Detonators 100 times|Attempt to inflict 100 Thermal Detonators)\.?/i,'Dark Side Normal 1-A'],
 [/Gain Offense Up 100 times\.?/i,'Light Side Normal 1-A'],
 [/Attempt to inflict Defense Down 100 times\.?/i,'Light Side Normal 4-L']
];
const legacyCombatReason=/^(?:: blocked — | · blocked · )(?:Automatic combat execution for this effect is not implemented; this objective was previously skipped|Native Zam Thermal Detonator ability execution is verified offline; complete automatic battles and server quest advancement remain unverified|Automatic buff-gain combat objectives are not implemented; no battle progress has been verified for this objective)$/;
export function readableMessage(message){
 for(const [objective,node] of verifiedJourneyLogs){
  const match=objective.exec(message);
  if(match&&legacyCombatReason.test(message.slice(match.index+match[0].length)))return `${message.slice(0,match.index)}${match[0]} · Official battle required. See Smart Complete → Journey battles for the verified ${node} route.`;
 }
 return /^PlayerRpc\.GetInitialData: requesting$/.test(message)?message+' — refreshing quest/reward state, roster, inventory, currencies, energy and inbox':message;
}
