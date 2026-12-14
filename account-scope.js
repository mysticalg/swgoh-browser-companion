export const accountCode=value=>value==='legacy'?'legacy':String(value||'').replace(/\D/g,'');
export function liveControlRequest(path,payload,{supported=false,busy=false,all=false,codes=[],target='',requestId=''}={}){
 if(!supported)return null;
 const refill=path==='/api/action/energy.refill',refresh=path==='/api/refresh'||path==='/api/accounts/balances';
 if(!refill&&!(refresh&&busy))return null;
 const allyCodes=refill||!all?[accountCode(target)]:codes.map(accountCode);
 return {path:'/api/live-controls',payload:{allyCodes:[...new Set(allyCodes.filter(Boolean))],kind:refill?'energy.refill':'refresh',payload:refill?payload:{},requestId}};
}
const resourceFields=['name','guild','level','xp','roster','rosterCount','currencies','energy','energyRefillQuotes','dailyResetAt','portraitId','balanceRevision','balanceSyncedAt','dailies','inbox','freeClaims','snapshotRevision','snapshotSource','pendingReconciliation'];

export function scopedAccountData(data,{all=false,code='',cached}={}){
 if(all){
  const legendGoals=(data.profile?.legendGoals||[]).map(({id,name})=>({id,name,requirements:[],note:''}));
  return {...data,allAccounts:true,connected:data.connected||Boolean(data.accountScopedActions&&data.savedAccounts?.length),busy:data.busy||!data.connected&&!data.accountScopedActions,profile:{name:'All saved accounts',roster:[],rosterCount:0,currencies:[],energy:[],objectives:[],legendGoals},actionResults:{},claimResult:null,freeResult:null,dailyResult:null,allyResult:null,unlockResult:null,eventPreview:null,eventResult:null};
 }
 const active=accountCode(data.profile?.allyCode),wanted=accountCode(code)||active;
 const run=data.accountRuns?.[wanted],singleResult=run?.accounts?.[0],action=(run?.path||data.multiRun?.path)?.replace('/api/action/','');
 if(wanted===active&&!cached&&!run)return {...data,allAccounts:false,viewAccountCode:wanted};
 const account=(data.savedAccounts||[]).find(row=>accountCode(row.allyCode)===wanted)||{};
 const balance=(data.accountBalances?.accounts||[]).find(row=>accountCode(row.allyCode)===wanted);
 const batch=(data.multiRun?.accounts||[]).find(row=>accountCode(row.allyCode)===wanted);
 const profile={name:account.name||'SWGoH account',allyCode:wanted,roster:[],rosterCount:0,currencies:[],energy:[],objectives:[],...(wanted===active?data.profile:{}),...cached};
 const freshest=[balance,batch].filter(Boolean).sort((a,b)=>(b.balanceSyncedAt||b.syncedAt||0)-(a.balanceSyncedAt||a.syncedAt||0))[0];
 if(freshest)for(const key of resourceFields)if(freshest[key]!==undefined)profile[key]=freshest[key];
 profile.inspectionCached=true;profile.inspectionPartial=!cached&&wanted!==active;
 const result=singleResult?.result||batch?.result,results=action?.startsWith('/api/')?{}:action&&result?{[action]:result}:{};
 return {...data,connected:Boolean(account.allyCode||wanted===active&&data.connected),allAccounts:false,viewAccountCode:wanted,busy:data.busy||!data.accountScopedActions,profile,actionResults:results,claimResult:run?.path==='/api/inbox/claim-all'?result:null,freeResult:run?.path?.startsWith('/api/free/')?result:null,dailyResult:run?.path==='/api/dailies/run'?result:null,allyResult:run?.path==='/api/bronzium/spend-all'?result:null,unlockResult:run?.path==='/api/units/unlock-all'?result:null,eventPreview:run?.path==='/api/events/scan'?result:null,eventResult:run?.path==='/api/events/run'?result:null};
}

export function activityRequest(path,payload,all,allowMulti=true,code=''){
 const eligible=path.startsWith('/api/action/')||['/api/dailies/run','/api/events/scan','/api/events/run','/api/free/claim-all','/api/free/retry-declined','/api/inbox/claim-all','/api/units/unlock-all','/api/bronzium/spend-all','/api/refresh'].includes(path);
 if(all&&allowMulti&&eligible)return {path:'/api/accounts/run',payload:{path,payload}};
 const target=accountCode(code);
 return eligible&&(target==='legacy'||/^\d{9}$/.test(target))?{path:'/api/accounts/action',payload:{allyCode:target,path,payload}}:{path,payload};
}
