// Native snapshot projections for combined account/guild views. No commands.
const number=v=>typeof v==='number'&&Number.isFinite(v)&&v>=0?v:null;
const list=v=>Array.isArray(v)?v:[];
export const nativeEventTitle=value=>String(value||'Event').replace(/\[(?:\/?(?:c|b|i|u|s)|\/?color[^\]]*|\/?size[^\]]*|[0-9a-fA-F]{6,8}|-)\]/g,'').trim();
const boardPlayers=(accounts,type)=>accounts.flatMap(a=>list(a.boards?.[type]).filter(b=>a.era?.id&&number(a.coliseum?.dayIndex)!==null&&b.id===`${type==='11'?'COLISEUM':'ERAARENA'}_${a.era.id}_${a.coliseum.dayIndex}`).flatMap(b=>list(b.players).map(p=>({...p,checkedAt:b.checkedAt}))))
 .sort((a,b)=>(b.checkedAt||0)-(a.checkedAt||0));

function currentEraStanding(player){
 const era=player.era?.id,day=number(player.coliseum?.dayIndex);
 if(!era||day===null)return null;
 const prefix=`ERAARENA_${era}_`,boards=list(player.boards?.['15']).filter(b=>b.id?.startsWith(prefix)&&new RegExp(`^\\d+_${day}$`).test(b.id.slice(prefix.length))&&b.self);
 if(boards.length===1)return boards[0].self;
 return player.eraArenaStanding?.eraId===era&&player.eraArenaStanding?.dayIndex===day?player.eraArenaStanding:null;
}

export function combinedCantinaPlayers(dashboard,{includeGuild=true}={}){
 const accounts=list(dashboard?.accounts).map(a=>({...a,saved:true,key:a.allyCode,role:'Saved alt'}));
 const byId=new Map(accounts.filter(a=>a.playerId).map(a=>[a.playerId,a]));
 for(const guild of includeGuild?list(dashboard?.guilds):[]){
  for(const member of list(guild.members)){
   if(!member.playerId)continue;
   let row=byId.get(member.playerId);
   if(!row){row={...member,key:member.playerId,playerId:member.playerId,saved:false,guildId:guild.id,guildName:guild.name};accounts.push(row);byId.set(member.playerId,row);}
   row.role=member.role||row.role;row.name||=member.name;row.level??=member.level;row.galacticPower??=member.galacticPower;
  }
 }
 for(const [type,key] of [['14','guildArenaStanding'],['11','guildColiseumStanding']]){
  const seen=new Set();for(const player of boardPlayers(list(dashboard?.accounts),type)){
   if(seen.has(player.playerId))continue;seen.add(player.playerId);
   const row=byId.get(player.playerId);if(!row)continue;row[key]=player;
   row.portraitId||=player.portraitId;row.title||=player.title;row.name||=player.name;
  }
 }
 return accounts.map(a=>({...a,name:typeof a.name==='string'&&a.name.trim()?a.name:'Guild member',level:number(a.level)}));
}

const metric=(label,value,key=label)=>({label,value:number(value),key});
const status=(label,tone='unknown')=>({label,tone});
const attempts=row=>row?.counterKnown?number(row.remaining):null;

export function cantinaPlayerSummary(player,tableId,{arenaMode='era'}={}){
 let metrics=[],state=status('Not checked'),phase=null,detail=null,score=null;
 if(String(tableId)==='4'){
  if(arenaMode==='grand'){
   phase=list(player.grandArena).find(row=>row.active)||list(player.grandArena).at(-1)||null;
   metrics=[metric('You',null),metric('Opponent',null)];
   if(phase){const assigned=phase.round>=1&&phase.round<=3;phase={...phase,endsAt:assigned?phase.endsAt:null};
    metrics=[metric('You',assigned?phase.score:null),metric('Opponent',assigned?phase.opponentScore:null)];score=assigned?number(phase.score):null;
    state=status(phase.phase,phase.phaseCode===2?'active':[3,5,6,7,8,9,10].includes(phase.phaseCode)?'complete':'waiting');detail=assigned?`Round ${phase.round}/3`:'Round not assigned';}
  }else if(arenaMode==='fleet'){
   const own=player.arena?.fleet,remaining=attempts(own);metrics=[metric('Rank',own?.rank),metric('Free attempts',remaining)];
   phase=own?.cooldownUntil?{endsAt:own.cooldownUntil}:null;
   state=phase?status('Battle cooldown','waiting'):remaining===null?status(player.saved?'Counter unavailable':'Not shared'):remaining===0?status('Free attempts used','complete'):status('Ready to battle','active');
   detail='Fleet Arena';
  }else{
   const shard=currentEraStanding(player),standing=shard||player.guildArenaStanding,own=player.eraArena,remaining=attempts(own);
   score=number(standing?.score);metrics=[metric('Score',score),metric(shard||own?.rank?'Shard rank':'Guild rank',shard?.rank??own?.rank??standing?.rank),metric('Free attempts',remaining)];
   state=remaining===null?status(score!==null?'Score recorded':'Not checked',score!==null?'complete':'unknown'):remaining===0?status('Free attempts used','complete'):status('Ready to battle','active');
   detail='Era Arena';
  }
 }else if(String(tableId)==='7'){
  const current=player.coliseum,standing=player.coliseumStanding?.dayIndex===current?.dayIndex?player.coliseumStanding:null;
  score=number(standing?.verified?standing.score:player.guildColiseumStanding?.score);
  metrics=[metric('Daily score',score),metric('Best tier score',current?.bestScore),metric('Tier',current?.tier),metric('Free attempts',attempts(current))];
  state=current?.counterKnown?current.remaining===0?status('Free attempts used','complete'):status('Ready to battle','active'):status(player.guildColiseumStanding?'Score recorded':'Not checked',player.guildColiseumStanding?'complete':'unknown');
  detail=current?.boss||'Coliseum';
 }else if(String(tableId)==='1'){
  const raid=list(player.raids).find(r=>r.state==='In progress')||list(player.raids).at(-1);
  if(raid){score=number(raid.personalPoints);metrics=[metric('Personal score',score),metric('Guild score',raid.guildPoints),metric('Attempts',raid.attempts)];state=status(raid.state,raid.eligibleForRewards?'complete':'active');detail=raid.id;phase={endsAt:raid.endsAt};}
 }else if(String(tableId)==='8'){
  const era=player.era,bank=list(player.currencies).find(c=>c.type===50)?.quantity;
  if(era){metrics=[metric('Owned Era levels',Object.values(era.ownedLevels||{}).reduce((s,n)=>s+(number(n)||0),0)),metric('Overcharge per unit',era.overcharge?.pointsPerUnit??era.overchargePoints),metric('Era upgrade currency',bank)];state=status(era.upgradePreview?.some(r=>r.available)?'Upgrade available':'Owned inputs checked',era.upgradePreview?.some(r=>r.available)?'active':'complete');detail=era.id;}
 }else if(String(tableId)==='5'){
  metrics=[metric('Episode currency',list(player.currencies).find(c=>c.type===48)?.quantity),metric('Arena currency',list(player.currencies).find(c=>c.type===51)?.quantity),metric('Cantina tokens',list(player.currencies).find(c=>c.type===11)?.quantity),metric('GW tokens',list(player.currencies).find(c=>c.type===14)?.quantity)];
  if(player.confirmed)state=status('Balances checked','complete');
 }else if(String(tableId)==='6'){
  const remaining=list(player.dailies).filter(q=>!q.claimed),complete=player.confirmed&&remaining.length===0;
  metrics=[metric('Daily rewards claimed',list(player.dailies).filter(q=>q.claimed).length),metric('Daily quests remaining',player.confirmed?remaining.length:null)];state=player.confirmed?status(complete?'Daily rewards complete':'Daily rewards incomplete',complete?'complete':'incomplete'):state;
 }else if(String(tableId)==='3'){
  metrics=[metric('Galactic power',player.galacticPower),metric('Level',player.level)];state=player.guildName?status(player.role||'Guild member','complete'):state;detail=player.guildName;
 }
 return {metrics,state,phase,detail,score};
}

export function cantinaEventGroups(dashboard,{marqueeOnly=false,category='all'}={}){
 const groups=new Map();
 for(const account of list(dashboard?.accounts))for(const event of list(account.events)){
  if(marqueeOnly&&!/marquee/i.test(event.id+' '+event.title))continue;
  if(category==='solo'&&!(event.location===2&&[1,3].includes(event.type)))continue;
  if(category==='challenges'&&event.location!==1)continue;
  if(category==='journeys'&&event.type!==13)continue;
  let group=groups.get(event.id);if(!group){group={...event,title:nativeEventTitle(event.title),players:[]};groups.set(event.id,group);}
  group.players.push({account,event});
 }
 return [...groups.values()].sort((a,b)=>Number(b.players.some(p=>p.event.available))-Number(a.players.some(p=>p.event.available))||a.title.localeCompare(b.title));
}

export function eventPlayerProgress(event){
 if(!event)return {state:status('Not shared'),rewards:status('Not shared'),cleared:null,total:null,stars:null};
 const tiers=list(event.tiers),cleared=tiers.filter(t=>t.complete).length;
 return {state:event.complete===null?status('Awaiting verification'):status(event.complete?'Complete':'Incomplete',event.complete?'complete':'incomplete'),
  rewards:event.rewardsComplete===null?status('Awaiting verification'):status(event.rewardsComplete?'Complete':'Incomplete',event.rewardsComplete?'complete':'incomplete'),
  cleared,total:tiers.length,stars:tiers.reduce((sum,t)=>sum+(number(t.stars)||0),0)};
}
