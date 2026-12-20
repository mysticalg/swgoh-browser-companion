const angle=a=>((a+Math.PI)%(Math.PI*2)+Math.PI*2)%(Math.PI*2)-Math.PI;
/** First speaker faces before speaking; the listener reacts once speech starts. */
export function createFacingConversation({actors,exchange,isCurrent,setYaw,setSpeaking,setGaze=()=>{},claim,release,speed=2.3}){
 const [a,b]=actors,first=exchange.turns[0].speaker===b.definition?b:a,other=first===a?b:a,positions=actors.map(h=>h.root.position.clone());
 let dead=false,started=false,last=null;
 claim(actors);setGaze(first,other);
 const valid=()=>!dead&&actors.every((h,i)=>isCurrent(h)&&h.root.position.distanceTo(positions[i])<1e-6);
 const target=(h,listener)=>Math.atan2(h.root.position.x-listener.root.position.x,h.root.position.z-listener.root.position.z)+(h.facingYaw||0);
 const facing=(h,listener)=>Math.abs(angle(target(h,listener)-h.root.rotation.y))<.04;
 function turn(h,listener,dt){const delta=angle(target(h,listener)-h.root.rotation.y);setYaw(h,h.root.rotation.y+Math.sign(delta)*Math.min(Math.abs(delta),speed*dt));}
 return {mode:'speaker-first-facing/native-talk-upper-body',valid,ready:()=>valid()&&facing(first,other),
  update(now){const dt=last===null?0:Math.max(0,Math.min(.1,now-last));last=now;if(!valid())return;turn(first,other,dt);if(started)turn(other,first,dt);},
  onTurn({speaker}){started=true;setGaze(other,first);for(const h of actors)setSpeaking(h,h.id===speaker.id);},
  onTurnEnd(){for(const h of actors)setSpeaking(h,false);},
  restore(){for(const h of actors){setSpeaking(h,false);setGaze(h,null);}},
  release(){if(dead)return;dead=true;release(actors);},
 };
}
