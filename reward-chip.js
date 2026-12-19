export function groupRewardRows(rows){
 const groups=new Map();
 for(const [index,row] of (rows||[]).entries()){
  const key=JSON.stringify([row.category||row.type||'',row.id||`unknown:${index}`,row.direction||'']);let group=groups.get(key);
  if(!group){group={...row,quantity:0,bonus:0,proofs:new Map()};groups.set(key,group);}
  const proofs=new Map();for(const proof of row.loggedClaims||[])if(typeof proof.id==='string')proofs.set(proof.id,{quantity:Math.max(proofs.get(proof.id)?.quantity||0,Number(proof.quantity)||0),bonus:Math.max(proofs.get(proof.id)?.bonus||0,Number(proof.bonus)||0)});
  let base=0,bonus=0;for(const [id,proof] of proofs){base+=proof.quantity;bonus+=proof.bonus;const previous=group.proofs.get(id)||{quantity:0,bonus:0};group.proofs.set(id,{quantity:Math.max(previous.quantity,proof.quantity),bonus:Math.max(previous.bonus,proof.bonus)});}
  group.quantity+=Math.max(0,(Number(row.quantity)||0)-base);group.bonus+=Math.max(0,(Number(row.bonus)||0)-bonus);
 }
 return [...groups.values()].map(({proofs,...row})=>{for(const proof of proofs.values()){row.quantity+=proof.quantity;row.bonus+=proof.bonus;}return row;});
}
export function createRewardChip(reward,icon){
 const chip=document.createElement('span');chip.className=`operationreward${reward.direction==='spent'?' spent':''}`;
 const name=reward.name||reward.id||'Unknown reward',quantity=(Number.isSafeInteger(reward.quantity)&&reward.quantity>=0?reward.quantity:0)+(Number.isSafeInteger(reward.bonus)&&reward.bonus>=0?reward.bonus:0),image=icon(reward);
 if(image){image.classList.add('operationrewardicon');image.alt='';chip.append(image);}else{const fallback=document.createElement('span');fallback.className='rewardiconfallback';fallback.textContent='?';chip.append(fallback);}
 chip.append(document.createTextNode(`${reward.direction==='spent'?'−':'× '}${quantity.toLocaleString('en-GB')}`));
 const description=`${name}: ${reward.direction==='spent'?'spent ':''}${quantity.toLocaleString('en-GB')}${reward.balance!==undefined?`; balance ${Number(reward.balance).toLocaleString('en-GB')}`:''}${image?'':'; icon unavailable'}`;
 chip.title=description;chip.setAttribute('aria-label',description);return chip;
}
