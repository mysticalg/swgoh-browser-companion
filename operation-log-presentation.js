// Display-only transformations. Receipts, levels and reward quantities stay untouched.
const NUMBER='(?:\\d{1,3}(?:,\\d{3})+|\\d+)';
const RESOURCES=['ship credits','fleet credits','credits','crystals','energy'];
const LEVELS=new Set(['info','success','warning','error','debug']);
export function isWhiteInfoLogRow(row={},accountName=row?.accountName){
 const {tone}=presentOperationLogRow(row,accountName);
 return (tone==='info'||tone==='debug')&&!(Array.isArray(row?.rewardItems)&&row.rewardItems.length);
}
const escapePattern=value=>value.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
const magnitude=value=>{
 const number=Number(String(value).replace(/[,−-]/g,''));
 return Number.isSafeInteger(number)&&number>0?number:null;
};

function withoutAccountPrefix(message,accountName){
 if(typeof accountName!=='string'||!accountName)return message;
 const prefix=`[${accountName}]`;
 // Literal, case-sensitive and leading only; never remove embedded/other names.
 while(message.startsWith(prefix)&&/^\s/.test(message.slice(prefix.length))){
  message=message.slice(prefix.length).trimStart();
 }
 return message;
}

function spentItems(row){
 return [row,...(Array.isArray(row.rewardItems)?row.rewardItems:[])]
  .filter(item=>item?.direction==='spent');
}

function itemAmount(item){
 if(!Number.isSafeInteger(item.quantity)||item.quantity<0)return null;
 const bonus=Number.isSafeInteger(item.bonus)&&item.bonus>=0?item.bonus:0;
 return magnitude(item.quantity+bonus);
}

/**
 * Pure display API: {message, tone}, where tone is a space-separated CSS class list.
 * A spending row drops `success`, adds `is-deduction`, and retains warning/error.
 * Call before readableMessage(); render the result as text, never HTML.
 */
export function presentOperationLogRow(row={},accountName=row?.accountName){
 row=row&&typeof row==='object'?row:{};
 let message=withoutAccountPrefix(typeof row.message==='string'?row.message:'',accountName);
 let tone=LEVELS.has(row.level)?row.level:'info';
 const spent=spentItems(row);
 let deduction=spent.some(item=>item.quantity===undefined||itemAmount(item)!==null);
 const upgrade=/^.+ (?:training|star|relic|gear-tier|gear-slot|gear-slots|craft): (verified|unverified) · ([−-]?[\d,]+) credits$/.exec(message);
 const modEnhancement=/^Mod enhancement verified · [\d,]+ credits · XP \d+ → \d+(?: · .+)?$/.test(message);
 const skill=/^.+ · .+ rank \d+ verified · [\d,]+ credits$/.test(message);
 const refill=/^(?:(?:Regular|Fleet|Cantina|Mod|Conquest) energy|Manual .+) refill verified · \+[\d,]+ energy · [\d,]+ crystals(?: spent · (?:response|account snapshot))?$/.test(message);
 // These are explicit negative outcomes, not a substring match on "verified".
 if(upgrade?.[1]==='unverified'||/\(no (?:saved )?progress(?:;[^)]*)?\)$/.test(message)){
  if(tone!=='error')tone='warning';
 }
 const namedResources=spent.map(item=>item.name).filter(name=>typeof name==='string'&&name.trim()).map(name=>name.trim());
 const resources=[...new Set([...RESOURCES,...namedResources])].sort((a,b)=>b.length-a.length).map(escapePattern).join('|');
 const amounts=new RegExp(`(?<![\\w.,/+−-])([−-]?${NUMBER})(\\s+)(${resources})\\b`,'gi');
 const questText=/^(?:Quest|Achievement|Objective|Reward|Claim|Preview|Quote)\b/i.test(message);
 const previewText=/\b(?:preview|quote|planned|estimate|estimated)\b/i.test(message);
 message=message.split(' · ').map((clause,index)=>clause.replace(amounts,(whole,raw,space,resource,offset)=>{
  const amount=magnitude(raw);
  if(amount===null||/[→/]\s*$/.test(clause.slice(0,offset))||/^\s*(?:→|\/)/.test(clause.slice(offset+whole.length)))return whole;
  // Balances, quotes and counters are not amounts spent. Positive gains never
  // match this regex (notably +120 energy beside a 50-crystal refill cost).
  if(/\b(?:balance|budget|limit|preview|quote|quoted|required|expected|available|remaining|current|before|after)\b/i.test(clause))return whole;
  const before=clause.slice(0,offset),after=clause.slice(offset+whole.length);
  const explicit=!questText&&!previewText&&(
   /^(?:spent|paid|deducted|debited)\s+$/i.test(before)&&/^(?:[.!]| (?:on|for) .+)?$/.test(after)||
   /^(?:cost|debit|deduction)\s*:?\s*$/i.test(before)&&/^[.!]?$/.test(after)||
   /^\s*$/.test(before)&&/^\s+(?:spent|paid|deducted|debited)[.!]?$/i.test(after)
  );
  const sourceCost=resource.toLowerCase()==='credits'&&(upgrade&&index===1||modEnhancement&&index===1||skill&&index===2)||refill&&index===2&&resource.toLowerCase()==='crystals';
  const structured=!questText&&spent.some(item=>{
   const name=typeof item.name==='string'?item.name.trim().toLowerCase():'';
   return (!name||name===resource.toLowerCase())&&(item.quantity===undefined||itemAmount(item)===amount);
  });
  if(!explicit&&!sourceCost&&!structured)return whole;
  deduction=true;
  return `−${amount.toLocaleString('en-GB')}${space}${resource}`;
 })).join(' · ');
 if(/^Account balance decreased · confirmed (?:after refresh|by refill response)$/.test(message))deduction=true;
 if(deduction){if(tone==='success')tone='info';tone+=' is-deduction';}
 return {message,tone};
}
