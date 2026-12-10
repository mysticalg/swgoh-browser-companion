// Account and category filters are independent: a row must match both.
export function logAccountName(row,data){
 return row.accountName||(data?.multiRun?.accounts?.length>1?'All alts':data?.profile?.name)||'General';
}
export function logAccountOptions(data,entries=[]){
 const names=new Set();
 for(const account of [...(data?.savedAccounts||[]),...(data?.multiRun?.accounts||[]),...(data?.accountBalances?.accounts||[]),data?.profile])if(account?.name)names.add(account.name);
 for(const row of entries)names.add(logAccountName(row,data));
 return [...names].sort((a,b)=>a.localeCompare(b));
}
export function matchesLogAccount(row,selection,data){return selection===null||selection.has(logAccountName(row,data));}
export function readLogAccounts(storage,key){
 try{const value=JSON.parse(storage.getItem(key));if(Array.isArray(value)&&value.every(name=>typeof name==='string'))return new Set(value);}catch{}
 return null; // All, including newly linked accounts. [] deliberately means none.
}
export function toggleLogAccount(selection,names,name,checked){
 const next=new Set(selection===null?names:selection);
 if(checked)next.add(name);else next.delete(name);
 return next;
}
