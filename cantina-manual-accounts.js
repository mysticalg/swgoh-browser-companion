const code=value=>String(value||'').replace(/\D/g,'');
const observed=row=>{const n=Number(row?.syncedAt),ms=n<1e12?n*1000:n;return Number.isFinite(ms)&&ms>0&&Number.isFinite(new Date(ms).getTime())?ms:0;};
const identified=row=>(row?.roster||[]).filter(u=>typeof u?.instanceId==='string'&&u.instanceId).length;
/** Already confirmed in-memory feed only. No ownership or observation-time fabrication. */
export function manualAccountChoices(detail={}){
 const status=detail.status||{},rows=new Map();
 for(const row of [...(status.accountBalances?.accounts||[]),status.profile,detail.selectedProfile]){
  const key=code(row?.allyCode);if(key.length!==9||!Array.isArray(row?.roster)||!observed(row))continue;
  const prior=rows.get(key);if(!prior||observed(row)>observed(prior)||observed(row)===observed(prior)&&identified(row)>identified(prior))rows.set(key,{...row,allyCode:key});
 }
 return [...rows.values()].sort((a,b)=>String(a.name).localeCompare(String(b.name)));
}
export function manualOwnedProjection(account){
 if(!account||!observed(account))return null;
 const ids=new Set(),bases=new Set(),units=[];
 for(const unit of (account.roster||[]).filter(u=>u&&typeof u==='object').sort((a,b)=>(b.galacticPower||0)-(a.galacticPower||0))){
  if(typeof unit.instanceId!=='string'||!unit.instanceId||typeof unit.definition!=='string'||!/^[A-Z0-9_]+$/.test(unit.definition)||ids.has(unit.instanceId)||bases.has(unit.definition))continue;
  ids.add(unit.instanceId);bases.add(unit.definition);units.push({instanceId:unit.instanceId,baseId:unit.definition,owned:true});if(units.length===5)break;
 }
 return units.length?{schema:1,confirmedOwned:true,source:'Confirmed cached account roster',observedAt:new Date(observed(account)).toISOString(),units}:null;
}

/** Owner delivery revisions track roster content, not unrelated wallet ticks.
 * Opaque keys keep real ally codes out of the separate Shadow-DOM training UI. */
export function createManualRosterProjector(){
 const accounts=new Map();let sequence=0;
 function accountKey(value){const key=code(value);if(key.length!==9)return null;if(!accounts.has(key)){if(accounts.size>=64)accounts.delete(accounts.keys().next().value);accounts.set(key,{accountId:`local-roster-${++sequence}`,revision:0});}return accounts.get(key).accountId;}
 function project(account){
  const accountId=accountKey(account?.allyCode);if(!accountId||!observed(account)||!Array.isArray(account?.roster))return null;
  const cached=accounts.get(code(account.allyCode));if(observed(account)<(cached.latestObserved||0))return cached.projection||null;cached.latestObserved=observed(account);
  const entries=account.roster.filter(u=>u&&typeof u.instanceId==='string'&&u.instanceId&&typeof u.definition==='string'&&/^[A-Z0-9_]+$/.test(u.definition)),ids=new Map(),bases=new Map();
  for(const unit of entries){ids.set(unit.instanceId,(ids.get(unit.instanceId)||0)+1);bases.set(unit.definition,(bases.get(unit.definition)||0)+1);}
  const units=entries.filter(u=>ids.get(u.instanceId)===1&&bases.get(u.definition)===1).slice(0,512).map(u=>{
   const result={instanceId:u.instanceId,baseId:u.definition,owned:true};
   if(typeof u.definitionId==='string'&&/^[A-Z0-9_]+(?::[A-Z0-9_]+)*$/.test(u.definitionId)&&u.definitionId.split(':')[0]===u.definition)result.definitionId=u.definitionId;
   for(const [field,source,min,max] of [['level','level',1,1000],['rarity','stars',1,8],['gearTier','gear',1,100]])if(Number.isSafeInteger(u[source])&&u[source]>=min&&u[source]<=max)result[field]=u[source];
   return result;
  }).sort((a,b)=>a.instanceId.localeCompare(b.instanceId));
  if(!units.length){cached.signature=null;cached.projection=null;return null;}
  const signature=JSON.stringify(units);if(cached.signature===signature)return cached.projection;
  cached.signature=signature;for(const unit of units)Object.freeze(unit);Object.freeze(units);cached.projection=Object.freeze({schema:2,accountId,revision:++cached.revision,observedAt:new Date(observed(account)).toISOString(),source:'Confirmed cached native roster; owner delivery revision',confirmedOwned:true,units});return cached.projection;
 }
 return {accountKey,project};
}
