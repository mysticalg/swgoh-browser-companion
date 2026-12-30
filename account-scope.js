import {mergeEnergyDisplay} from './energy-display-state.js';
export const accountCode=value=>value==='legacy'?'legacy':String(value||'').replace(/\D/g,'');
export function accountRemovalTarget(status,viewCode='',all=false){
 if(all)return null;
 const code=accountCode(viewCode||status?.profile?.allyCode);
 return code&&(status?.savedAccounts||[]).some(row=>accountCode(row.allyCode)===code)?code:null;
}
export function liveControlRequest(path,payload,{supported=false,busy=false,all=false,codes=[],target='',requestId=''}={}){
 if(!supported)return null;
 const refill=path==='/api/action/energy.refill',refresh=path==='/api/refresh'||path==='/api/accounts/balances';
 if(!refill&&!(refresh&&busy))return null;
 const allyCodes=refill||!all?[accountCode(target)]:codes.map(accountCode);
 return {path:'/api/live-controls',payload:{allyCodes:[...new Set(allyCodes.filter(Boolean))],kind:refill?'energy.refill':'refresh',payload:refill?payload:{},requestId}};
}
const resourceFields=['name','guild','guildId','guildMemberLevel','level','xp','roster','rosterCount','currencies','energy','energyRefillQuotes','dailyResetAt','portraitId','balanceRevision','balanceSyncedAt','dailies','inbox','freeClaims','snapshotRevision','snapshotSource','pendingReconciliation'];

export function scopedAccountData(data,{all=false,code='',cached}={}){
 if(all){
  const legendGoals=(data.profile?.legendGoals||[]).map(({id,name})=>({id,name,requirements:[],note:''}));
  return {...data,allAccounts:true,connected:data.connected||Boolean(data.accountScopedActions&&data.savedAccounts?.length),busy:data.busy||!data.connected&&!data.accountScopedActions,profile:{name:'All saved accounts',roster:[],rosterCount:0,currencies:[],energy:[],objectives:[],legendGoals},actionResults:{},foregroundActionResults:{},claimResult:null,freeResult:null,dailyResult:null,allyResult:null,unlockResult:null,eventPreview:null,eventResult:null};
 }
 const active=accountCode(data.profile?.allyCode),wanted=accountCode(code)||active;
 const foregroundMatches=(wanted==='legacy'||/^\d{9}$/.test(wanted))&&wanted===active;
 const run=data.accountRuns?.[wanted],singleResult=run?.accounts?.[0],action=(run?.path||data.multiRun?.path)?.replace('/api/action/','');
 if(wanted===active&&!cached&&!run)return {...data,allAccounts:false,viewAccountCode:wanted,foregroundActionResults:foregroundMatches?data.actionResults||{}:{}};
 const account=(data.savedAccounts||[]).find(row=>accountCode(row.allyCode)===wanted)||{};
 const balance=(data.accountBalances?.accounts||[]).find(row=>accountCode(row.allyCode)===wanted);
 const batch=(data.multiRun?.accounts||[]).find(row=>accountCode(row.allyCode)===wanted);
 const profile={name:account.name||'SWGoH account',allyCode:wanted,roster:[],rosterCount:0,currencies:[],energy:[],objectives:[],...(wanted===active?data.profile:{}),...cached};
 const freshest=[balance,batch].filter(Boolean).sort((a,b)=>(b.balanceSyncedAt||b.syncedAt||0)-(a.balanceSyncedAt||a.syncedAt||0))[0];
 if(freshest)for(const key of resourceFields)if(freshest[key]!==undefined)profile[key]=key==='energy'?mergeEnergyDisplay(profile.energy,freshest.energy):freshest[key];
 profile.inspectionCached=true;profile.inspectionPartial=!cached&&wanted!==active;
 const result=singleResult?.result||batch?.result,results=action?.startsWith('/api/')?{}:action&&result?{[action]:result}:{};
 // Foreground and selected-account jobs have no comparable per-action clock.
 // Preserve both sources separately only for this exact connected identity.
 const foregroundActionResults=foregroundMatches?data.actionResults||{}:{};
 return {...data,connected:Boolean(account.allyCode||wanted===active&&data.connected),allAccounts:false,viewAccountCode:wanted,busy:data.busy||!data.accountScopedActions,profile,actionResults:results,foregroundActionResults,claimResult:run?.path==='/api/inbox/claim-all'?result:null,freeResult:run?.path?.startsWith('/api/free/')?result:null,dailyResult:run?.path==='/api/dailies/run'?result:null,allyResult:run?.path==='/api/bronzium/spend-all'?result:null,unlockResult:run?.path==='/api/units/unlock-all'?result:null,eventPreview:run?.path==='/api/events/scan'?result:null,eventResult:run?.path==='/api/events/run'?result:null};
}

const activityEligible=path=>path.startsWith('/api/action/')||['/api/dailies/run','/api/events/scan','/api/events/run','/api/free/claim-all','/api/free/retry-declined','/api/inbox/claim-all','/api/units/unlock-all','/api/bronzium/spend-all','/api/refresh'].includes(path);
export function activityRequest(path,payload,all,allowMulti=true,code=''){
 const eligible=activityEligible(path);
 if(all&&allowMulti&&eligible)return {path:'/api/accounts/run',payload:{path,payload}};
 const target=accountCode(code);
 return eligible&&(target==='legacy'||/^\d{9}$/.test(target))?{path:'/api/accounts/action',payload:{allyCode:target,path,payload}}:{path,payload};
}

export function activityViewScope(view={}){
 if(view.allAccounts===true)return {all:true,code:'',name:'all saved accounts',valid:true};
 const code=Object.hasOwn(view,'viewAccountCode')?accountCode(view.viewAccountCode):accountCode(view.profile?.allyCode);
 const profileName=accountCode(view.profile?.allyCode)===code?view.profile?.name:'';
 const saved=(view.savedAccounts||[]).find(row=>accountCode(row.allyCode)===code);
 return {all:false,code,name:profileName||saved?.name||'selected account',valid:code==='legacy'||/^\d{9}$/.test(code)};
}

/** Bind a rendered account page before invoking the shared request dispatcher.
 * Global toggle changes or foreground sessions must not widen this scope. The
 * All alts page is explicit; a single-account page must have an exact identity.
 * Already scoped endpoints are not eligible for another aggregate wrapping. */
export function viewActivityRequest(path,payload,view={}){
 if(!activityEligible(path))return {path,payload};
 const scope=activityViewScope(view);if(!scope.valid)return null;
 return activityRequest(path,payload,scope.all,scope.all,scope.code);
}
