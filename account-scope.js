export const accountCode=value=>String(value||'').replace(/\D/g,'');
const resourceFields=['name','level','xp','roster','rosterCount','currencies','energy','portraitId','balanceRevision','balanceSyncedAt'];

export function scopedAccountData(data,{all=false,code='',cached}={}){
 if(all){
  const legendGoals=(data.profile?.legendGoals||[]).map(({id,name})=>({id,name,requirements:[],note:''}));
  return {...data,allAccounts:true,profile:{name:'All saved accounts',roster:[],rosterCount:0,currencies:[],energy:[],objectives:[],legendGoals},actionResults:{},claimResult:null,freeResult:null,dailyResult:null,allyResult:null,unlockResult:null,eventPreview:null,eventResult:null};
 }
 const active=accountCode(data.profile?.allyCode),wanted=accountCode(code)||active;
 if(wanted===active)return {...data,allAccounts:false,viewAccountCode:wanted};
 const account=(data.savedAccounts||[]).find(row=>accountCode(row.allyCode)===wanted)||{};
 const balance=(data.accountBalances?.accounts||[]).find(row=>accountCode(row.allyCode)===wanted);
 const batch=(data.multiRun?.accounts||[]).find(row=>accountCode(row.allyCode)===wanted);
 const profile={name:account.name||'SWGoH account',allyCode:wanted,roster:[],rosterCount:0,currencies:[],energy:[],objectives:[],...cached};
 const freshest=[balance,batch].filter(Boolean).sort((a,b)=>(b.balanceSyncedAt||b.syncedAt||0)-(a.balanceSyncedAt||a.syncedAt||0))[0];
 if(freshest)for(const key of resourceFields)if(freshest[key]!==undefined)profile[key]=freshest[key];
 profile.inspectionCached=true;profile.inspectionPartial=!cached;
 const action=data.multiRun?.path?.replace('/api/action/','');
 return {...data,allAccounts:false,viewAccountCode:wanted,busy:true,profile,actionResults:action&&batch?.result?{[action]:batch.result}:{},claimResult:null,freeResult:null,dailyResult:null,allyResult:null,unlockResult:null,eventPreview:null,eventResult:null};
}

export function activityRequest(path,payload,all,allowMulti=true){
 const eligible=path.startsWith('/api/action/')||['/api/dailies/run','/api/events/scan','/api/events/run','/api/free/claim-all','/api/free/retry-declined','/api/inbox/claim-all','/api/units/unlock-all','/api/bronzium/spend-all','/api/refresh'].includes(path);
 return all&&allowMulti&&eligible?{path:'/api/accounts/run',payload:{path,payload}}:{path,payload};
}
