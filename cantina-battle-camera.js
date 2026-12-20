import * as T from 'three';

const V=T.Vector3,UP=new V(0,1,0);
const smooth=T.MathUtils.smoothstep,clamp=T.MathUtils.clamp;
const flat=p=>new V(p.x,0,p.z).normalize();

function blocks(box,eye,subject){
 const target=subject.clone().sub(eye),length=target.length();
 const point=new T.Ray(eye,target.normalize()).intersectBox(box,new V());
 return point&&eye.distanceTo(point)<length-.2;
}

// A separate lens in the live room leaves the visitor's orbit untouched.
// Choose a camera on a clear side of the line of action, checking head and
// torso sightlines against tables, walls and bystanders before each move.
export function createBrawlCamera(world,actors){
 const camera=new T.PerspectiveCamera(43,1,.055,Math.max(100,world.camera.far));
 const scale=world.scale||1,home=flat(world.camera.getWorldDirection(new V())).negate();
 const subjects=actors.map(a=>{
  const head=a.row.head.getWorldPosition(new V());
  const foot=a.parent.localToWorld(new V(a.base.x,a.row.spot.y,a.base.z));
  const height=clamp(head.y-foot.y,.55*scale,2.5*scale);
  const middle=foot.clone().lerp(head,.67);
  const body=new T.Box3(new V(foot.x-.32*scale,foot.y,foot.z-.32*scale),new V(foot.x+.32*scale,foot.y+height+.19*scale,foot.z+.32*scale));
  return {a,foot,head,height,middle,body};
 });
 const obstacles=(world.obstacles||[]).map(o=>new T.Box3(new V(o.minX,o.minY,o.minZ),new V(o.maxX,o.maxY,o.maxZ)));
 let shot=null,pose=null,flight=null;
 // Orbit around a moving point of interest. Blending world-space eye
 // positions alone takes a shortcut straight through the action.
 function arc(origin,eye,target,fraction,rise){
  const a=origin.eye.clone().sub(origin.target),b=eye.clone().sub(target);
  const start=Math.atan2(a.x,a.z),end=Math.atan2(b.x,b.z);
  const yaw=start+Math.atan2(Math.sin(end-start),Math.cos(end-start))*fraction;
  const radius=T.MathUtils.lerp(Math.hypot(a.x,a.z),Math.hypot(b.x,b.z),fraction);
  const center=origin.target.clone().lerp(target,fraction);
  const height=T.MathUtils.lerp(a.y,b.y,fraction)+Math.sin(fraction*Math.PI)*rise;
  return center.add(new V(Math.sin(yaw)*radius,height,Math.cos(yaw)*radius));
 }
 function clearance(origin,eye,target){
  let rise=0;
  const boxes=obstacles.concat(subjects.filter(s=>s.a.fall===null).map(s=>s.body));
  for(let i=1;i<12;i++){
   const f=i/12,p=arc(origin,eye,target,f,0);
   for(const box of boxes){
    if(p.x<box.min.x-.16*scale||p.x>box.max.x+.16*scale||p.z<box.min.z-.16*scale||p.z>box.max.z+.16*scale||p.y<box.min.y)continue;
    rise=Math.max(rise,(box.max.y+.2*scale-p.y)/Math.sin(f*Math.PI));
   }
  }
  return rise;
 }
 const subjectsFor=targets=>subjects.filter(s=>targets.includes(s.a));
 function plan(targets,aspect,index,wide){
  const people=subjectsFor(targets),first=people[0],second=people[1];
  const center=new V();
  for(const s of people)center.add(s.middle);
  center.divideScalar(people.length);
  const line=second?flat(second.middle.clone().sub(first.middle)):new V(1,0,0);
  const side=wide?home.clone():line.clone().cross(UP).normalize();
  const prior=pose?flat(pose.eye.clone().sub(pose.target)):home;
  if(side.dot(prior)<0)side.negate();
  if(side.lengthSq()<.01)side.copy(home);
  const extras=subjects.filter(s=>!people.includes(s)&&s.a.fall===null);
  const walls=obstacles.concat(extras.map(s=>s.body));
  const span=second?flat(second.middle.clone().sub(first.middle)):new V();
  const tilt=wide ? .38 : [.10,.22,.055,.16][index%4];
  const fov=wide?47:((index%3===1)?40:45),tan=Math.tan(fov*Math.PI/360);
  let best=null;
  const angles=wide?[0,.45,-.45,1,-1,Math.PI]:[.36,-.36,.06,.68,-.68,Math.PI-.36,Math.PI+.36,Math.PI];
  for(const angle of angles)for(const lift of [tilt,tilt+.32]){
   const direction=side.clone().applyAxisAngle(UP,angle);direction.y=lift;direction.normalize();
   const right=UP.clone().cross(direction).normalize(),up=direction.clone().cross(right);
   let distance=2.1*scale;
   for(const s of people){
    for(const p of [s.foot,s.head]){
     const v=p.clone().sub(center),x=Math.abs(v.dot(right)),y=v.dot(up),depth=v.dot(direction);
     const margin=p===s.head ? .29 : .04;
     distance=Math.max(distance,depth+(x+.64*scale)/(.76*aspect*tan),depth+(Math.abs(y)+margin*scale)/((wide ? .70 : .78)*tan));
    }
   }
   const eye=center.clone().addScaledVector(direction,distance);
   let score=direction.dot(prior)*2+direction.dot(home)*.6-Math.abs(lift-tilt)*2;
   if(!wide)score-=Math.abs(Math.abs(span.dot(direction))-.35)*3;
   if(world.onFloor&&!world.onFloor(eye))score-=9;
   if(eye.y>4.3*scale+first.foot.y)score-=4;
   for(const box of walls){
    if(box.containsPoint(eye)){score-=45;continue;}
    for(const s of people){
     if(blocks(box,eye,s.head))score-=12/people.length;
     if(blocks(box,eye,s.middle))score-=7/people.length;
    }
   }
   let rise=0;
   if(pose){
    score-=pose.eye.distanceTo(eye)*.22/scale;
    if(best&&score<best.score)continue;
    rise=clearance(pose,eye,center);
    score-=Math.min(15,rise/scale*1.6);
   }
   if(!best||score>best.score)best={direction,eye,center,right,score,fov,aspect,rise:Math.min(rise,1.55*scale)};
  }
  return best;
 }
 function frame({effect,t,dt,aspect,turn,impact,winner,fast}){
  const victory=winner&&t-effect.impact>.55;
  const wide=fast||!effect||victory;
  const key=victory?'victory':wide?'room':turn;
  if(!shot||shot.key!==key||Math.abs(aspect-shot.aspect)>.01){
   const targets=wide?actors.filter(a=>a.fighter.side!==1&&a.fall===null):[effect.a,effect.b];
   shot=plan(targets,aspect,turn,wide);shot.key=key;shot.at=t;
   // Carry forward the actual pose, including any unfinished previous swing.
   // The incoming pair is framed before the impact time ramp bottoms out.
   const duration=wide ? .72:effect.delay*.90;
   flight=pose?{start:pose,duration,at:t}:null;
  }
  const {eye,center,right}=shot;
  const focusPoint=center.clone(),target=center.clone();
  let rack=0;
  if(!wide){
   const attacker=effect.a.motion.chest(),recipient=effect.b.motion.chest();
   const age=t-effect.at,contact=effect.delay;
   rack=smooth(age,contact*.58,contact+.012);
   focusPoint.copy(attacker).lerp(recipient,rack);
   target.lerp(attacker.clone().lerp(recipient,smooth(age,0,contact+.08)),.13);
  }else if(fast&&effect&&!victory){
   // At 2x/4x follow the fight with small pans rather than whipping around.
   const ally=subjects.find(s=>s.a===effect.a),enemy=subjects.find(s=>s.a===effect.b);
   const toward=ally.middle.clone().lerp(enemy.middle,.5);
   shot.pan??=center.clone();
   shot.pan.lerp(toward,1-Math.exp(-3*dt));
   target.lerp(shot.pan,.21);
  }
  const drift=1-Math.exp(-(t-shot.at)*1.65);
  const direction=wide?1:turn%2?1:-1;
  const dest=eye.clone().lerp(center,drift*(wide ? .035 : .06))
   .addScaledVector(right,direction*drift*(wide ? .065 : .12)*scale);
  const since=effect?.impact==null?-1:t-effect.impact;
  const bump=wide||since<0?0:Math.exp(-since*21)*Math.sin(55*since);
  target.y+=bump*.032*scale;
  let roll=wide?0:direction*(.012*drift+bump*.014);
  let fov=shot.fov-(wide?0:2.2*impact+drift);
  let strength=wide ? .28:1+impact*.35;
  let blend=1;
  if(flight){
   const {start,at,duration}=flight;
   blend=smooth(t-at,0,duration);
   camera.position.copy(arc(start,dest,target,blend,shot.rise));
   target.lerpVectors(start.target,target,blend);
   focusPoint.lerpVectors(start.focusPoint,focusPoint,blend);
   const swing=Math.sin(blend*Math.PI);
   roll=T.MathUtils.lerp(start.roll,roll,blend)+swing*.016*direction;
   fov=T.MathUtils.lerp(start.fov,fov,blend)+swing*2.4;
   strength=T.MathUtils.lerp(start.strength,strength,blend)*(1-.35*swing);
   if(blend>=1)flight=null;
  }else camera.position.copy(dest);
  camera.aspect=aspect;camera.fov=fov;camera.lookAt(target);camera.rotateZ(roll);
  camera.updateProjectionMatrix();camera.updateMatrixWorld(true);
  const depth=-focusPoint.clone().applyMatrix4(camera.matrixWorldInverse).z;
  const focus=pose?T.MathUtils.lerp(pose.focus,depth,1-Math.exp(-dt*55)):depth;
  pose={eye:camera.position.clone(),target,focusPoint,focus,strength,roll,fov};
  return {camera,focus:Math.max(.25,focus),strength,mode:key,rack,blend};
 }
 return {frame,reset(){shot=pose=flight=null;}};
}
