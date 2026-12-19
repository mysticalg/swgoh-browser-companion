const seconds=value=>{if(typeof value!=='number'||!Number.isFinite(value)||value<=0)return null;return value>1e12?value/1000:value;};
export function dailyResetView(row,now=Date.now()/1000){
 const at=seconds(row?.dailyResetAt),server=seconds(row?.serverTime),synced=seconds(row?.syncedAt);
 if(row?.dailyResetVerified!==true||!['native-challenge-reset-time','native-daily-challenge-expiry'].includes(row?.dailyResetSource)||!at||!server||!synced||at-server>172800||at<=server)return {kind:'unknown',at:null,remaining:null,text:'Daily reset time unavailable'};
 const effective=server+Math.max(0,now-synced),remaining=Math.max(0,Math.ceil(at-effective));
 if(!remaining)return {kind:'due',at,remaining:0,text:'Daily reset due'};
 const days=Math.floor(remaining/86400),hours=Math.floor(remaining%86400/3600),minutes=Math.floor(remaining%3600/60),secs=remaining%60;
 return {kind:'confirmed',at,remaining,text:`Daily reset in ${days?`${days}d `:''}${days?String(hours).padStart(2,'0'):hours}h ${String(minutes).padStart(2,'0')}m ${String(secs).padStart(2,'0')}s`};
}
