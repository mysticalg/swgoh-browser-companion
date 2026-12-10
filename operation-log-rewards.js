function identity(reward){return `${reward.category||reward.type||''}:${reward.id||''}:${reward.name||''}`;}

export function createRewardLedger(){
 const snapshots=new Map();
 return (scope,rewards)=>{
  const previous=snapshots.get(scope)||new Map(),next=new Map(previous),gained=[];
  for(const reward of rewards||[]){
   const key=identity(reward),quantity=Math.max(0,Number(reward.quantity)||0),bonus=Math.max(0,Number(reward.bonus)||0),before=next.get(key)||{quantity:0,bonus:0};
   next.set(key,{quantity:Math.max(before.quantity,quantity),bonus:Math.max(before.bonus,bonus)});
   const quantityGain=Math.max(0,quantity-before.quantity),bonusGain=Math.max(0,bonus-before.bonus);
   if(quantityGain||bonusGain)gained.push({...reward,quantity:quantityGain,bonus:bonusGain});
  }
  snapshots.set(scope,next);return gained;
 };
}
