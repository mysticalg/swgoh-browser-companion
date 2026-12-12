// Exact UnitDef -> exported rig bindings. Vanity portraits do not prove ownership.
export const WALK_ROSTER_MODELS={JEDIKNIGHTCONSULAR:'jediconsular',VADER:'vader',AHSOKATANO:'ahsoka'};
export function selectWanderingPatrons(accounts,{limit=4}={}){
 const result=[];
 for(const account of accounts||[]){
  if(result.length>=limit)break;
  if(!/^\d{9}$/.test(String(account?.allyCode))||account.rosterConfirmed!==true||!Array.isArray(account.ownedDefinitions))continue;
  const definition=account.ownedDefinitions.find(id=>WALK_ROSTER_MODELS[id]);
  if(definition)result.push({account,definition,modelKey:WALK_ROSTER_MODELS[definition],id:`roster:${definition}`});
 }
 return result;
}
