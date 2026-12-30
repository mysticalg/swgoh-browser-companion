// This simulation has no account actions, inventory or persistent health.
export const LIGHT=2,DARK=3;
export const sideName=side=>side===LIGHT?'Light Side':side===DARK?'Dark Side':'Neutral';
export const canBattle=entries=>entries.some(f=>f.alignment===LIGHT)&&entries.some(f=>f.alignment===DARK);
const smooth=t=>{const x=Math.min(1,Math.max(0,t));return x*x*(3-2*x);};

// Time is in simulation seconds. Ramp down through contact, linger on the
// initial reaction, then return to full speed before the following shot.
export function impactWeight(offset){
 return smooth((offset+.105)/.077)*(1-smooth((offset-.064)/.105));
}

export function createCantinaBattle(entries,random=Math.random){
 if(!canBattle(entries))throw new RangeError('The Cantina needs both Light and Dark Side guests');
 const fighters=entries.map(({name,alignment},index)=>({
  index,name,side:alignment===LIGHT||alignment===DARK?alignment:1,hp:1,kills:0,attacks:0
 }));
 let time=0,next=.48,turn=0,pending=null,winner=null,shooter=null,refire=false,lastHit=-1;
 const living=()=>fighters.filter(f=>f.hp&&f.side!==1);
 const pick=list=>list[Math.floor(random()*list.length)];
 function distance(a,b){
  const p=entries[a.index].position,q=entries[b.index].position;
  return p&&q?Math.hypot(p.x-q.x,p.z-q.z):0;
 }
 // Keep the action local without always selecting the closest rival.
 function nearby(origin,list,range){
  if(list.length===1)return list[0];
  const ranked=list.map(f=>({f,d:distance(origin,f)})).sort((a,b)=>a.d-b.d);
  const nearest=ranked[0].d;
  const choices=ranked.filter(c=>c.d<=nearest+range);
  let total=0;
  for(const c of choices){
   c.weight=1/(1+(c.d-nearest)*1.1)**2;
   total+=c.weight;
  }
  let draw=random()*total;
  for(const c of choices)if((draw-=c.weight)<0)return c.f;
  return choices.at(-1).f;
 }
 function chooseNext(from,fallen,alive){
  // Usually someone on the side that just lost a fighter retaliates.
  // A short double tap or a teammate jumping in can upset the order.
  if(!refire&&random()>.80)return from;
  const rivals=alive.filter(f=>f.side!==from.side);
  const allies=alive.filter(f=>f.side===from.side&&f!==from);
  const witnesses=!allies.length||random()<.73?rivals:allies;
  const fresh=witnesses.filter(f=>!f.kills);
  return nearby(fallen,fresh.length&&random()<.7?fresh:witnesses,3.5);
 }
 function step(dt){
  time+=Math.max(0,Math.min(.1,dt));
  if(winner)return null;
  if(pending&&time>=pending.at){
   const {from,to,at}=pending;pending=null;lastHit=at;to.hp=0;from.kills++;
   const alive=living();
   if(!alive.some(f=>f.side===to.side))winner=from.side;
   else{
    shooter=chooseNext(from,to,alive);refire=shooter===from;
    // Use scheduled impact time to prevent drift on lower refresh rates.
    const pause=.067+.205*Math.exp(-.52*(turn-1));
    next=at+(refire ? .035+random()*.035 : pause*(.62+random()*.76));
   }
   return {kind:'hit',from,to,at,damage:1,ko:true,refire:!winner&&refire};
  }
  if(pending||time<next)return null;
  const pool=living(),from=shooter||pick(pool);
  const to=nearby(from,pool.filter(f=>f.side!==from.side),entries[from.index].melee?1.15:3.2);
  const delay=refire ? .29+random()*.065 : .365+random()*.06;
  turn++;pending={from,to,at:next+delay};
  const role=from.attacks++%2?'special':'basic';
  return {kind:'strike',from,to,delay,refire,at:next,role};
 }
 return {fighters,step,phase:()=>winner?'winner':'sides',
  get time(){return time;},get winner(){return winner;},get turn(){return turn;},
  get impact(){return Math.max(impactWeight(time-lastHit),pending?impactWeight(time-pending.at):0);}
 };
}

// Small integration steps keep the impact ramp independent of display FPS.
// Multiple events in a low-FPS frame still reach the presentation in order.
export function advanceBattle(game,seconds,pace,emit){
 let left=Math.min(.1,Math.max(0,seconds));
 while(left>1e-8){
  const dt=Math.min(1/120,left),rate=pace==='impact'?1-.80*game.impact:Number(pace);
  const e=game.step(dt*rate);
  if(e)emit(e);
  left-=dt;
 }
}
