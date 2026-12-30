// Compare data, not polling time. Resource-only updates leave expensive quest
// and roster DOM mounted, including the user's open submenus and selection.
export function accountRenderKeys(data){
 const p=data.profile||{};
 const {currencies,energy,energyRefillQuotes,serverTime,balanceRevision,balanceSyncedAt,...content}=p;
 return {
  roster:JSON.stringify([p.allyCode,p.roster]),
  balances:JSON.stringify([currencies,energy,energyRefillQuotes,balanceRevision,balanceSyncedAt,p.syncedAt,p.guild,p.allyCode,p.highestGalacticPower,p.xp,p.roster]),
  panels:JSON.stringify([data.allAccounts,data.viewAccountCode,p.snapshotRevision||content,p.conquest,data.busy,data.claimResult,data.freeResult,data.dailyResult,data.allyResult,data.unlockResult,data.eventPreview,data.eventResult,data.actionResults,data.foregroundActionResults,data.shipmentWatcher])
 };
}
