function identity(reward){return `${reward.category||reward.type||''}:${reward.id||''}:${reward.name||''}`;}

export function createRewardLedger(){
 const snapshots=new Map();
 return (scope,rewards)=>{
  const previous=snapshots.get(scope)||new Map(),next=new Map(previous),gained=[];
  for(const reward of unloggedRewards(rewards)){
   const key=identity(reward),quantity=Math.max(0,Number(reward.quantity)||0),bonus=Math.max(0,Number(reward.bonus)||0),before=next.get(key)||{quantity:0,bonus:0};
   next.set(key,{quantity:Math.max(before.quantity,quantity),bonus:Math.max(before.bonus,bonus)});
   const quantityGain=Math.max(0,quantity-before.quantity),bonusGain=Math.max(0,bonus-before.bonus);
   if(quantityGain||bonusGain)gained.push({...reward,quantity:quantityGain,bonus:bonusGain});
  }
  snapshots.set(scope,next);return gained;
 };
}

// Confirmed claims are also emitted directly into the server log, so an
// account switch cannot erase their amounts. Do not replay those quantities
// from nested/cumulative action summaries; unrelated gains remain visible.
export function unloggedRewards(rewards){
 return (rewards||[]).map(reward=>{
  const claims=new Map();for(const claim of reward.loggedClaims||[]){const previous=claims.get(claim.id)||{quantity:0,bonus:0};claims.set(claim.id,{quantity:Math.max(previous.quantity,Number(claim.quantity)||0),bonus:Math.max(previous.bonus,Number(claim.bonus)||0)});}
  let quantity=Math.max(0,Number(reward.quantity)||0),bonus=Math.max(0,Number(reward.bonus)||0);
  for(const claim of claims.values()){quantity-=claim.quantity;bonus-=claim.bonus;}
  return {...reward,quantity:Math.max(0,quantity),bonus:Math.max(0,bonus)};
 }).filter(reward=>reward.quantity||reward.bonus);
}
