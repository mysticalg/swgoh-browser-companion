// Planning/coordination only: no Three objects, timers, DOM, account requests or
// root movement. The scene consumes route/hold/release commands on existing actors.
const TAU=Math.PI*2,finite=Number.isFinite,point=p=>p&&finite(p.x)&&finite(p.z);
const distance=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z),compare=(a,b)=>a<b?-1:a>b?1:0;
const wrap=value=>((value+Math.PI)%TAU+TAU)%TAU-Math.PI;
const clamp=(n,min,max)=>Math.max(min,Math.min(max,n));
const hash=text=>{let h=2166136261;for(const c of String(text))h=Math.imul(h^c.charCodeAt(0),16777619);return h>>>0;};
const box=b=>b&&['minX','maxX','minZ','maxZ'].every(k=>finite(b[k]))&&b.minX<b.maxX&&b.minZ<b.maxZ;
const body=a=>({minX:a.x-a.radius,maxX:a.x+a.radius,minZ:a.z-a.radius,maxZ:a.z+a.radius,ownerKey:a.key});
const clip=c=>c?.verified===true&&typeof c.name==='string'&&c.name?c.name:null;
const actorKey=a=>`${a.accountId}:${a.id}`;
const normalizeActor=a=>a&&typeof a.accountId==='string'&&a.accountId&&typeof a.id==='string'&&a.id&&a.role==='account'&&(a.confirmedRoster===true||a.verifiedAppearance===true)&&point(a)&&finite(a.radius)&&a.radius>0?{...a,key:actorKey(a)}:null;
const readBounds=item=>{
 const b=item?.bounds||item;if(box(b)&&finite(b.minY)&&finite(b.maxY))return {...b};
 if(b?.min&&b?.max)return {minX:b.min.x,maxX:b.max.x,minY:b.min.y,maxY:b.max.y,minZ:b.min.z,maxZ:b.max.z};
 return null;
};

/** Pass the already-transformed world bounds of native meshes. Ambiguity/missing
 * exact low-table identity returns null; other holotables are not substitutes. */
export function deriveCantinaHoloboard(meshes){
 if(!Array.isArray(meshes))return null;
 const bases=meshes.filter(m=>m.name==='holotable_base_low_mesh'),surfaces=meshes.filter(m=>m.name==='holotable_surface_low_mesh');if(bases.length!==1||surfaces.length!==1)return null;
 const base=readBounds(bases[0]),surface=readBounds(surfaces[0]);
 if(!box(base)||!box(surface)||![base.minY,base.maxY,surface.minY,surface.maxY].every(finite)||base.minY>=base.maxY||surface.minY>surface.maxY)return null;
 const center={x:(surface.minX+surface.maxX)/2,y:(surface.minY+surface.maxY)/2,z:(surface.minZ+surface.maxZ)/2};
 if(Math.hypot(center.x-(base.minX+base.maxX)/2,center.z-(base.minZ+base.maxZ)/2)>.1||surface.minX<base.minX-.1||surface.maxX>base.maxX+.1||surface.minZ<base.minZ-.1||surface.maxZ>base.maxZ+.1||center.y<base.minY||center.y>base.maxY+.1)return null;
 return {verifiedGeometry:true,center,surfaceY:center.y,bounds:base,radius:Math.max(...[base.minX,base.maxX].flatMap(x=>[base.minZ,base.maxZ].map(z=>Math.hypot(x-center.x,z-center.z)))),sources:['holotable_base_low_mesh','holotable_surface_low_mesh']};
}
const validBoard=b=>b?.verifiedGeometry===true&&point(b.center)&&finite(b.surfaceY)&&box(b.bounds)&&finite(b.radius)&&b.radius>0;

/** Geometry target only. Bone axes/rig compatibility remain the scene owner's
 * responsibility; these angles are local presentation, not native face motion. */
export function holoboardLookTarget(board,actor,{head=actor?.head,maxYaw=.35,maxPitch=.2}={}){
 if(!validBoard(board)||!point(actor))return null;
 const yaw=Math.atan2(actor.x-board.center.x,actor.z-board.center.z),result={target:{x:board.center.x,y:board.surfaceY,z:board.center.z},facingYaw:yaw,nativeAnimation:false};
 if(point(head)&&finite(head.y)&&finite(actor.yaw)){
  const yawLimit=finite(maxYaw)?Math.min(.35,Math.abs(maxYaw)):.35,pitchLimit=finite(maxPitch)?Math.min(.2,Math.abs(maxPitch)):.2;
  result.yawOffset=clamp(wrap(Math.atan2(head.x-board.center.x,head.z-board.center.z)-actor.yaw),-yawLimit,yawLimit);
  result.pitch=clamp(Math.atan2(board.surfaceY-head.y,distance(head,board.center)),-pitchLimit,pitchLimit);
 }
 return result;
}

function representatives(input){
 const result=[],accounts=new Set();for(const actor of (Array.isArray(input)?input:[]).map(normalizeActor).filter(Boolean).sort((a,b)=>compare(a.accountId,b.accountId)||compare(a.key,b.key))){if(accounts.has(actor.accountId))continue;accounts.add(actor.accountId);result.push(actor);if(result.length===12)break;}return result;
}
const slotClear=(p,radius,others)=>others.every(other=>distance(p,other)>radius+other.radius+.2);

/** Native floor/navigation is mandatory. Ring radii enclose the actual base AABB
 * plus each full swept body/weapon radius; slot positions never lie on the table.
 * Paths include stationary bodies and other accounts' reserved destinations. */
export function planHoloboardGathering({board,navigation,actors=[],reservations=[],previous={}}={}){
 const slots=Object.create(null),reps=representatives(actors),available=validBoard(board)&&navigation?.available===true;
 if(!available){for(const actor of reps)slots[actor.accountId]={accountId:actor.accountId,actorKey:actor.key,modelKey:actor.modelKey,target:null,route:null,reason:!validBoard(board)?'missing-exact-holoboard':'missing-verified-navigation'};return {available:false,slots,reason:!validBoard(board)?'missing-exact-holoboard':'missing-verified-navigation'};}
 const assigned=[];let index=0;
 for(const actor of reps){
  const common={accountId:actor.accountId,actorKey:actor.key,modelKey:actor.modelKey,radius:actor.radius,anchorKey:actor.key};
  if(!clip(actor.walkClip)||actor.modelMissing){slots[actor.accountId]={...common,target:null,route:null,reason:actor.modelMissing?'exact-model-unavailable':'no-verified-walk',look:holoboardLookTarget(board,actor)};index++;continue;}
  const occupied=reps.filter(a=>a.key!==actor.key),extra=[...reservations.filter(box).filter(r=>r.ownerKey!==actor.key),...occupied.map(body),...assigned.map(body)];
  const preferred=TAU*(index++/Math.max(1,reps.length))+(hash(actor.accountId)%101-50)/500,candidates=[],old=previous[actor.accountId];
  if(old?.actorKey===actor.key&&old.modelKey===actor.modelKey&&point(old.target))candidates.push({...old.target,previous:true});
  for(let ring=0;ring<3;ring++)for(let sample=0;sample<72;sample++){
   const angle=preferred+sample*TAU*.618033988749895,radius=board.radius+actor.radius+.55+ring*.7;
   candidates.push({x:board.center.x+Math.sin(angle)*radius,z:board.center.z+Math.cos(angle)*radius,ring,angle});
  }
  const viable=candidates.filter(p=>navigation.isWalkable(p,actor.radius,extra)&&slotClear(p,actor.radius,assigned));
  viable.sort((a,b)=>Number(Boolean(b.previous))-Number(Boolean(a.previous))||((a.ring||0)*3+Math.abs(wrap((a.angle??preferred)-preferred))*1.5+distance(actor,a)*.08)-((b.ring||0)*3+Math.abs(wrap((b.angle??preferred)-preferred))*1.5+distance(actor,b)*.08)||compare(a.x,b.x)||compare(a.z,b.z));
  let chosen=null,route=null,searches=0;
  for(const target of viable){if(searches++>=3)break;route=navigation.findPath(actor,target,{radius:actor.radius,extraObstacles:extra});if(route?.length>=2){chosen=target;break;}}
  if(!chosen){slots[actor.accountId]={...common,target:null,route:null,reason:'no-clear-reachable-ring-slot',look:holoboardLookTarget(board,actor)};continue;}
  const target={x:chosen.x,z:chosen.z,lookX:board.center.x,lookZ:board.center.z,contextKey:'relaxed-standing',verifiedAnchor:true,pose:'standing'};
  slots[actor.accountId]={...common,target,route:route.map(p=>({x:p.x,z:p.z})),facingYaw:Math.atan2(target.x-board.center.x,target.z-board.center.z),reservation:body({...target,radius:actor.radius,key:actor.key}),look:holoboardLookTarget(board,{...actor,...target})};assigned.push({...target,radius:actor.radius,key:actor.key});
 }
 return {available:true,slots,boardCenter:{...board.center},reservations:assigned.map(body)};
}

const runState=value=>typeof value==='string'?(['paused','needs-attention','attention'].includes(value)?'attention':['running','completed','idle'].includes(value)?value:'idle'):value?.running===true?'running':value?.paused===true||value?.needsAttention===true||value?.ok===false&&Boolean(value.error)?'attention':value?.completed===true||value?.ok===true?'completed':'idle';
const accountRun=(runs,id)=>runState(runs instanceof Map?runs.get(id):runs?.[id]);
const moving=actor=>['walk','turn'].includes(actor.phase);
const fidgets=actor=>(actor.contexts||[]).filter(c=>c.verified===true&&c.contactFree===true&&c.pose==='standing'&&!c.pairKey&&c.key==='relaxed-standing'&&typeof c.clip==='string'&&c.clip&&finite(c.duration)&&c.duration>.5);

/** Stateful deterministic coordinator driven only by the owner's existing frame
 * loop/status feed. Commands never move actors. Existing wander/swept guards own
 * execution. `otherActors` must include active extras for the global mover cap. */
export function createHoloboardGathering({board,navigation,maxMoving=2,staggerSeconds=.75}={}){
 const states=new Map();let clock=0,destroyed=false,signature=null,plan={available:false,slots:Object.create(null)};
 const cap=Number.isSafeInteger(maxMoving)?clamp(maxMoving,0,2):2,stagger=finite(staggerSeconds)?clamp(staggerSeconds,.25,3):.75;
 function update(delta,{actors=[],runs={},otherActors=[],reservations=[],active=true}={}){
  const output=Object.create(null);if(destroyed)return output;if(active&&finite(delta)&&delta>0)clock+=Math.min(.1,delta);
  const reps=representatives(actors),byKey=new Map(reps.map(a=>[a.key,a])),running=reps.filter(a=>accountRun(runs,a.accountId)==='running');
  const nextSignature=JSON.stringify(running.map(a=>[a.key,a.modelKey,a.radius,clip(a.walkClip)]));
  if(nextSignature!==signature){plan=planHoloboardGathering({board,navigation,actors:running,reservations:[...reservations,...reps.filter(a=>!running.includes(a)).map(body),...otherActors.filter(a=>point(a)&&finite(a.radius)).map(body)],previous:plan.slots});signature=nextSignature;}
  for(const [key,state] of states)if(!byKey.has(key)){output[state.accountId]={accountId:state.accountId,actorKey:key,command:'release',reason:'actor-removed',target:null};states.delete(key);}
  let occupiedMovers=otherActors.filter(moving).length+reps.filter(moving).length+running.filter(a=>states.get(a.key)?.inFlight&&!moving(a)&&states.get(a.key)?.observedMoving!==true).length;
  const movingAllowed=new Set(running.filter(moving).slice(0,Math.max(0,cap-otherActors.filter(moving).length)).map(a=>a.key));
  let starts=0;
  for(const actor of reps){
   const status=accountRun(runs,actor.accountId),old=states.get(actor.key),base={accountId:actor.accountId,actorKey:actor.key,modelKey:actor.modelKey,anchorKey:actor.key,status,look:holoboardLookTarget(board,actor)};
   if(status!=='running'){
    const command=status==='attention'?old?.status==='running'?'stop':'hold':old?.controlled||old?.status==='running'?'release':null;
    output[actor.accountId]={...base,command,target:null,phase:status};states.set(actor.key,{accountId:actor.accountId,status,inFlight:false,controlled:status==='attention'});continue;
   }
   const slot=plan.slots[actor.accountId],fresh=!old||old.status!=='running'||old.modelKey!==actor.modelKey;
   const state=fresh?{accountId:actor.accountId,modelKey:actor.modelKey,status:'running',controlled:true,startAfter:clock+running.findIndex(a=>a.key===actor.key)*stagger,nextFidget:clock+8+hash(actor.key)%5,inFlight:false}:old;
   states.set(actor.key,state);
   const value={...base,target:slot?.target||null,reservation:slot?.reservation||null,facingYaw:slot?.facingYaw,command:'hold',phase:'queued',startAfter:state.startAfter};
   if(!active){output[actor.accountId]={...value,command:null,phase:'paused'};continue;}
   if(!slot?.target){state.inFlight=false;state.observedMoving=false;output[actor.accountId]={...value,command:moving(actor)?'stop':'hold',phase:'stationary',reason:slot?.reason||plan.reason||'missing-exact-holoboard'};continue;}
   if(moving(actor)&&(!state.inFlight||!movingAllowed.has(actor.key))){state.inFlight=false;state.observedMoving=false;occupiedMovers=Math.max(0,occupiedMovers-1);output[actor.accountId]={...value,command:'stop',reason:!movingAllowed.has(actor.key)?'global-two-mover-budget':'leave-free-wander-before-gathering'};continue;}
   if(distance(actor,slot.target)<=.3){
    state.inFlight=false;state.observedMoving=false;value.phase='gathered';value.facingYaw=Math.atan2(actor.x-board.center.x,actor.z-board.center.z);
    if(moving(actor)){value.command='stop';occupiedMovers=Math.max(0,occupiedMovers-1);}
    else if(clock>=state.nextFidget){const choices=fidgets(actor),context=choices[(hash(actor.key)+Math.floor(clock/12))%Math.max(1,choices.length)];state.nextFidget=clock+12+hash(actor.key)%6;if(context){value.command='fidget';value.clip=context.clip;value.duration=Math.min(8,context.duration-.25);}}
    output[actor.accountId]=value;continue;
   }
   if(state.inFlight&&moving(actor)){state.observedMoving=true;output[actor.accountId]={...value,command:null,phase:'approaching'};continue;}
   if(state.inFlight&&!state.observedMoving){
    if(clock-state.issuedAt>3){state.inFlight=false;state.blockedBy=state.routeObstacleKey;state.retryAfter=clock+1;output[actor.accountId]={...value,phase:'blocked',reason:'route-motion-not-observed'};}
    else output[actor.accountId]={...value,command:null,phase:'awaiting-route-consumption'};
    continue;
   }
   if(state.inFlight)state.inFlight=false;
   if(clock<state.startAfter||occupiedMovers>=cap||starts>=1){output[actor.accountId]=value;continue;}
   const obstacles=[...reservations.filter(box).filter(r=>r.ownerKey!==actor.key),...reps.filter(a=>a.key!==actor.key).map(body),...otherActors.filter(a=>point(a)&&finite(a.radius)).map(body),...Object.values(plan.slots).filter(s=>s.actorKey!==actor.key&&s.reservation).map(s=>s.reservation)];
   const obstacleKey=JSON.stringify(obstacles.map(b=>[Math.round(b.minX*2),Math.round(b.minZ*2),Math.round(b.maxX*2),Math.round(b.maxZ*2)]));
   if(state.blockedBy===obstacleKey&&(!finite(state.retryAfter)||clock<state.retryAfter)){output[actor.accountId]={...value,phase:'blocked',reason:'route-occupied'};continue;}
   const route=navigation?.findPath(actor,slot.target,{radius:actor.radius,extraObstacles:obstacles});
   if(!route?.length){state.blockedBy=obstacleKey;state.retryAfter=null;output[actor.accountId]={...value,phase:'blocked',reason:'route-occupied'};continue;}
   state.inFlight=true;state.observedMoving=false;state.blockedBy=null;state.retryAfter=null;state.routeObstacleKey=obstacleKey;state.issuedAt=clock;occupiedMovers++;starts++;
   output[actor.accountId]={...value,command:'route',phase:'approaching',route:route.map(p=>({x:p.x,z:p.z})),walkClip:clip(actor.walkClip)};
  }
  return output;
 }
 function acknowledgeRoute(key,accepted){
  if(destroyed||typeof accepted!=='boolean')return false;const state=states.get(key);if(!state?.inFlight)return false;
  if(accepted){state.acknowledged=true;return true;}
  state.inFlight=false;state.observedMoving=false;state.blockedBy=state.routeObstacleKey;state.retryAfter=clock+Math.max(1,stagger);return true;
 }
 return {update,acknowledgeRoute,getPlan:()=>plan,invalidate(){signature=null;},get elapsed(){return clock;},dispose(){states.clear();plan={available:false,slots:Object.create(null)};destroyed=true;}};
}
