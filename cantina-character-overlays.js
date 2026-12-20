import * as T from 'three';
const legs=bone=>bone==='pelvicJNT'||/^(Left|Right)_(hip|knee|ankle|ball|toe)JNT$/.test(bone);
const talking=bone=>/^((Left|Right)_(clav|shldr|elbw|wrst)JNT)$/.test(bone);
const depth=node=>{let n=0;while(node.parent){n++;node=node.parent;}return n;};

/** Application pose layer after the original native idle writer. */
export function createRestAxisOverlay(root,restPose,source,anchor){
 if(!restPose?.length)return null;
 const names=new Map();root.traverse(n=>{const name=n.userData.nativeBoneName;if(name)names.set(name,names.has(name)?null:n);});
 const actor=[...names].find(([name,node])=>node&&name.startsWith('unit.char_'))?.[1];if(!actor)return null;
 let headRest=null;
 const saved=restPose.map(({node})=>({node,matrix:node.matrix.clone(),auto:node.matrixAutoUpdate})),rest=new Map(),scratch=new T.Matrix4(),p=new T.Vector3(),q=new T.Quaternion(),scale=new T.Vector3();
 const frame=node=>{scratch.copy(actor.matrixWorld).invert().multiply(node.matrixWorld).decompose(p,q,scale);return q.clone().normalize();};
 try{for(const pose of restPose){pose.node.matrix.copy(pose.matrix);pose.node.matrixAutoUpdate=false;}root.updateMatrixWorld(true);for(const [name,node]of names)if(node&&source.rest[name])rest.set(name,frame(node));
  const head=names.get('headJNT');
  if(anchor&&head)headRest=anchor.matrixWorld.clone().invert().multiply(head.matrixWorld).setPosition(0,0,0);
 }
 finally{for(const s of saved){s.node.matrix.copy(s.matrix);s.node.matrixAutoUpdate=s.auto;s.node.matrixWorldNeedsUpdate=true;}root.updateMatrixWorld(true);}
 const samplers=Object.fromEntries(Object.entries(source.cycles).map(([kind,clip])=>[kind,{...clip,tracks:clip.tracks.filter(t=>names.get(t.bone)&&rest.has(t.bone)).map(t=>({...t,node:names.get(t.bone),sample:new T.QuaternionKeyframeTrack('',t.times,t.values).createInterpolant()})).sort((a,b)=>depth(a.node)-depth(b.node))}]));
 const bases=new Map();
 return {names,actor,restore(){for(const [node,base]of bases){node.matrix.copy(base.matrix);node.matrixAutoUpdate=base.auto;node.matrixWorldNeedsUpdate=true;}bases.clear();root.updateMatrixWorld(true);},
  aimAt(target,weight){
   const node=names.get('headJNT');if(!headRest||!node||!target||weight<=0)return;
   // Both points are in the standing actor's coordinate frame. Preserve
   // the rig's reflected bind axes and limit neck angles during the turn.
   const here=anchor.worldToLocal(node.getWorldPosition(new T.Vector3()));
   const d=anchor.worldToLocal(target.getWorldPosition(new T.Vector3())).sub(here);
   const yaw=T.MathUtils.clamp(Math.atan2(-d.x,-d.z),-.48,.48);
   const pitch=T.MathUtils.clamp(Math.atan2(d.y,Math.hypot(d.x,d.z)),-.27,.22);
   const goal=node.parent.matrixWorld.clone().invert().multiply(anchor.matrixWorld)
    .multiply(new T.Matrix4().makeRotationFromEuler(new T.Euler(pitch,yaw,0,'YXZ'))).multiply(headRest);
   const local=new T.Quaternion(),pos=new T.Vector3(),size=new T.Vector3();
   goal.decompose(p,q,scale);node.matrix.decompose(pos,local,size);
   bases.set(node,{matrix:node.matrix.clone(),auto:node.matrixAutoUpdate});
   node.matrix.compose(pos,local.slerp(q.normalize(),weight).normalize(),size);
   node.matrixAutoUpdate=false;node.matrixWorldNeedsUpdate=true;node.updateMatrixWorld(true);
  },
  apply(kind,time,weight,filter){if(!(weight>0))return;const clip=samplers[kind];root.updateMatrixWorld(true);for(const t of clip.tracks){if(!filter(t.bone))continue;const node=t.node;if(!bases.has(node))bases.set(node,{matrix:node.matrix.clone(),auto:node.matrixAutoUpdate});const position=new T.Vector3(),local=new T.Quaternion(),size=new T.Vector3();node.matrix.decompose(position,local,size);const delta=new T.Quaternion().fromArray(t.sample.evaluate(time%clip.duration)).normalize().multiply(new T.Quaternion().fromArray(source.rest[t.bone]).invert()),parentName=node.parent.userData.nativeBoneName,parentTrack=clip.tracks.find(p=>p.bone===parentName);let desired;
   // Remove inherited donor torso rotation before transferring local gestures.
   // Keeping the spine untouched alone is insufficient for actor-space tracks.
   if(kind==='talk'&&parentTrack&&rest.has(parentName)){const parentDelta=new T.Quaternion().fromArray(parentTrack.sample.evaluate(time%clip.duration)).normalize().multiply(new T.Quaternion().fromArray(source.rest[parentName]).invert());desired=rest.get(parentName).clone().invert().multiply(parentDelta.invert()).multiply(delta).multiply(rest.get(t.bone));}
   else desired=frame(node.parent).invert().multiply(delta.multiply(rest.get(t.bone)));
   local.slerp(desired.normalize(),weight).normalize();node.matrix.compose(position,local,size);node.matrixAutoUpdate=false;node.matrixWorldNeedsUpdate=true;root.updateMatrixWorld(true);}},
 };
}

export function createCantinaTalkGesture(row,source){
 const rest=row.motion?.captureRestPose?.()||row.lease.animation?.captureRestPose?.();
 const overlay=createRestAxisOverlay(row.model||row.lease.model||row.lease.object||row.anchor,rest,source,row.anchor);
 if(!overlay)return null;
 let speaking=false,weight=0,last=null,clock=0,partner=null,looking=false,gaze=0;
 return {
  setSpeaking(value){if(value&&!speaking)clock=0;speaking=Boolean(value);},
  lookAt(head){looking=Boolean(head);if(head)partner=head;},
  restoreIdlePose:()=>overlay.restore(),
  sample(seconds){
   const dt=last===null?0:Math.max(0,Math.min(.1,seconds-last));last=seconds;clock+=dt;
   weight=T.MathUtils.clamp(weight+(speaking?1:-1)*dt/.35,0,1);
   gaze=T.MathUtils.clamp(gaze+(looking?1:-1)*dt/.28,0,1);
   overlay.apply('talk',clock,weight,talking);
   if(gaze>0)overlay.aimAt(partner,gaze);else if(!looking)partner=null;
  },
  getState:()=>({speaking,weight,gaze,source:source.cycles.talk.name})
 };
}

export function attachGenericCantinaWalk(row,source){
 const lease=row.lease,root=lease.object;if(row.motion||!root||!lease.animation?.captureRestPose)return false;
 const rest=lease.animation.captureRestPose(),overlay=createRestAxisOverlay(root,rest,source),needed=['pelvicJNT','Left_hipJNT','Right_hipJNT','Left_kneeJNT','Right_kneeJNT','Left_ankleJNT','Right_ankleJNT','Left_ballJNT','Right_ballJNT'];
 if(!overlay||needed.some(n=>!overlay.names.get(n)))return false;
 const anchor=row.anchor,support=new T.Group();anchor.add(support);support.add(root);anchor.updateMatrixWorld(true);
 const hip=overlay.names.get('pelvicJNT').getWorldPosition(new T.Vector3()),ankle=overlay.names.get('Left_ankleJNT').getWorldPosition(new T.Vector3()),ratio=hip.distanceTo(ankle)/source.legLength;
 if(!(ratio>.15&&ratio<4)){anchor.add(root);support.removeFromParent();return false;}
 const probes=[];root.traverse(mesh=>{if(!mesh.isSkinnedMesh)return;const pos=mesh.geometry.attributes.position,indices=mesh.geometry.attributes.skinIndex,weights=mesh.geometry.attributes.skinWeight,feet=new Set(mesh.skeleton.bones.map((b,i)=>/ankle|ball|toe/i.test(b.userData.nativeBoneName||b.name)?i:-1).filter(i=>i>=0)),get=['getX','getY','getZ','getW'];for(let i=0;i<pos.count;i++){let weight=0;for(let k=0;k<4;k++)if(feet.has(indices[get[k]](i)))weight+=weights[get[k]](i);if(weight>.45)probes.push({mesh,index:i});}});
 // Move the navigation origin to the body while preserving its visible pose.
 // Export pivots can be far from the hips and cannot serve as collision centres.
 const pelvis=overlay.names.get('pelvicJNT'),centre=anchor.worldToLocal(pelvis.getWorldPosition(new T.Vector3())),worldCentre=anchor.localToWorld(new T.Vector3(centre.x,0,centre.z)),parentCentre=anchor.parent.worldToLocal(worldCentre);anchor.position.x=parentCentre.x;anchor.position.z=parentCentre.z;support.position.x=-centre.x;support.position.z=-centre.z;row.spot={...row.spot,x:anchor.position.x,z:anchor.position.z};anchor.updateMatrixWorld(true);
 const shoulderWidth=overlay.names.get('Left_shldrJNT')&&overlay.names.get('Right_shldrJNT')?overlay.names.get('Left_shldrJNT').getWorldPosition(new T.Vector3()).distanceTo(overlay.names.get('Right_shldrJNT').getWorldPosition(new T.Vector3())):.6,bodyRadius=T.MathUtils.clamp(shoulderWidth*.5+.16,.45,.65);
 const lastPosition=anchor.getWorldPosition(new T.Vector3()),stride=.826612730366576*ratio,walkName='hmn_barpatron_walk',idleName=lease.pose?.name||'native-idle',scale=anchor.getWorldScale(new T.Vector3()).y,offset=anchor.position.y-row.spot.y;
 let active='idle',phase=0,last=null,weight=0,dead=false,distance=0;
 const motion={name:idleName,captureRestPose:()=>rest,restoreIdlePose:()=>overlay.restore(),get currentClip(){return active==='walk'?walkName:idleName;},get canAdvance(){return !dead;},get recommendedSpeed(){return .6199594738700036*ratio;},get motionState(){return {active,pending:false,source:'generic-walk/native-idle-upper-body',phase,stride,acceptedDistance:distance};},
  play(name){const next=name===walkName?'walk':name===idleName?'idle':null;if(!next||next===active)return false;active=next;return true;},
  sample(seconds){if(dead)return;const dt=last===null?0:Math.max(0,Math.min(.1,seconds-last));last=seconds;const position=anchor.getWorldPosition(new T.Vector3()),travel=Math.hypot(position.x-lastPosition.x,position.z-lastPosition.z);lastPosition.copy(position);if(active==='walk'){distance+=travel;phase=(phase+travel/stride*source.cycles.walk.duration)%source.cycles.walk.duration;}weight=T.MathUtils.clamp(weight+(active==='walk'?1:-1)*dt/.3,0,1);support.position.y=0;anchor.updateMatrixWorld(true);overlay.apply('walk',phase,weight,legs);root.updateMatrixWorld(true);const bodyOffset=anchor.worldToLocal(pelvis.getWorldPosition(new T.Vector3()));support.position.x-=bodyOffset.x;support.position.z-=bodyOffset.z;anchor.updateMatrixWorld(true);if(weight&&probes.length){let sole=Infinity;root.updateMatrixWorld(true);const p=new T.Vector3();for(const mesh of new Set(probes.map(p=>p.mesh)))mesh.skeleton.update();for(const probe of probes){probe.mesh.getVertexPosition(probe.index,p);p.applyMatrix4(probe.mesh.matrixWorld);sole=Math.min(sole,p.y);}const lift=row.spot.y-sole;if(Number.isFinite(lift)&&Math.abs(lift)<.3)support.position.y=lift/scale;}anchor.updateMatrixWorld(true);},
  dispose(){if(dead)return;dead=true;overlay.restore();support.position.y=0;},
 };
 const footprint={minX:-bodyRadius,maxX:bodyRadius,minZ:-bodyRadius,maxZ:bodyRadius};row.handle.mobile=true;row.handle.facingYaw=0;row.navigationYawOffset=0;row.navigationFloorOffset=offset;row.spot={...row.spot,radius:bodyRadius,footprint};row.radius=bodyRadius;row.motion=motion;row.motionBinding={idleClip:idleName,walkClip:walkName};row.model=root;row.lease={...lease,bodyRadius,footprint,collisionPolicy:'humanoid-body/native-weapon-overhang',release(){motion.dispose();lease.release();}};row.anchor.userData.radius=bodyRadius;row.anchor.userData.collisionPolicy=row.lease.collisionPolicy;row.anchor.userData.motionSource='generic-walk/native-idle-upper-body';return true;
}
