const clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
export const CAMERA_LIMITS={minDistance:5,maxDistance:28,minElevation:.25,maxElevation:1.3,dragThreshold:6};
export function createBattleCamera(camera,canvas,{active,root=document}={}){
 const target={x:0,y:.6,z:0};let yaw,elevation,distance,gesture=null,suppressUntil=0,disposed=false;
 const listeners=[];const listen=(type,fn,options)=>{root.addEventListener(type,fn,options);listeners.push(()=>root.removeEventListener(type,fn,options));};
 const field=e=>e.target===canvas||!!e.target?.closest?.('.unitlabel');
 function apply(){camera.position.set(target.x+distance*Math.cos(elevation)*Math.sin(yaw),target.y+distance*Math.sin(elevation),target.z+distance*Math.cos(elevation)*Math.cos(yaw));camera.lookAt(target.x,target.y,target.z);}
 function reset(){yaw=Math.atan2(8.4,12);distance=Math.hypot(8.4,5.9,12);elevation=Math.asin(5.9/distance);apply();}
 function rotate(dx,dy){yaw-=dx*.006;elevation=clamp(elevation+dy*.006,CAMERA_LIMITS.minElevation,CAMERA_LIMITS.maxElevation);apply();}
 function zoom(delta){distance=clamp(distance*Math.exp(clamp(delta,-2000,2000)*.001),CAMERA_LIMITS.minDistance,CAMERA_LIMITS.maxDistance);apply();}
 function end(e){if(!gesture||e.pointerId!==gesture.id)return;const dragged=gesture.dragged;gesture=null;canvas.classList.remove('orbit-dragging');if(canvas.hasPointerCapture?.(e.pointerId))canvas.releasePointerCapture(e.pointerId);if(dragged){suppressUntil=Date.now()+400;e.preventDefault();}}
 listen('pointerdown',e=>{if(disposed||!active()||!field(e)||e.button!==0||gesture)return;gesture={id:e.pointerId,x:e.clientX,y:e.clientY,startX:e.clientX,startY:e.clientY,dragged:false};},true);
 listen('pointermove',e=>{
  if(!gesture||e.pointerId!==gesture.id)return;
  if(!active()){end(e);return;}
  if(!gesture.dragged&&Math.hypot(e.clientX-gesture.startX,e.clientY-gesture.startY)<CAMERA_LIMITS.dragThreshold)return;
  if(!gesture.dragged){gesture.dragged=true;canvas.setPointerCapture?.(e.pointerId);canvas.classList.add('orbit-dragging');}
  rotate(e.clientX-gesture.x,e.clientY-gesture.y);gesture.x=e.clientX;gesture.y=e.clientY;e.preventDefault();
 },true);
 listen('pointerup',end,true);listen('pointercancel',end,true);listen('lostpointercapture',e=>{if(gesture?.id===e.pointerId){gesture=null;canvas.classList.remove('orbit-dragging');}},true);
 listen('click',e=>{if(field(e)&&Date.now()<suppressUntil){e.preventDefault();e.stopImmediatePropagation();}},true);
 listen('wheel',e=>{if(disposed||!active()||!field(e))return;e.preventDefault();zoom(e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?canvas.clientHeight:1));},{passive:false});
 reset();
 return {apply,reset,rotate,zoom,snapshot:()=>({yaw,elevation,distance,target:{...target}}),dispose(){if(disposed)return;disposed=true;if(gesture&&canvas.hasPointerCapture?.(gesture.id))canvas.releasePointerCapture(gesture.id);gesture=null;canvas.classList.remove('orbit-dragging');for(const remove of listeners)remove();}};
}
