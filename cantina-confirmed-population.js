/** One scene-local cache of exact confirmed instances. The existing provider
 * owns source skins/idle players; the parent owns room geometry and its clock. */
export function nativeSourcePackingPriority(provider,item){try{const record=provider.coverage().find(r=>r.definition===item.definition),source=provider.sourceReceipt({...record,definition:item.definition}),boxes=source.renderers.map(r=>r.nativeBounds).filter(b=>b?.min?.length===3&&b?.max?.length===3);if(!boxes.length)return 0;const low=[0,1,2].map(i=>Math.min(...boxes.map(b=>b.min[i]))),high=[0,1,2].map(i=>Math.max(...boxes.map(b=>b.max[i]))),area=(high[0]-low[0])*(high[2]-low[2]);return Number.isFinite(area)&&area>0?area:0;}catch{return 0;}}
export function createCantinaConfirmedPopulation({THREE,provider,root,choose,roomScale=1,roomId,prepareSpecial,onChanged=()=>{}}={}){
 if(!root?.isObject3D||!provider?.acquire||typeof choose!=='function'||!(roomScale>0))throw TypeError('Native provider, room root and source-floor placement required');
 const rows=new Map();let dead=false,generation=0,key='',work=Promise.resolve(),abort=null,pending=[],handleOrder=[];
 const identity=cohort=>JSON.stringify(cohort.map(h=>[h.accountKey,h.instanceId,h.definition]));
 const handles=()=>handleOrder.map(id=>rows.get(id)?.handle).filter(Boolean);
 function clear(){for(const row of rows.values()){row.lease.animation?.setPaused(true);row.lease.release();row.anchor.removeFromParent();}rows.clear();}
 async function build(cohort,version,signal){
  clear();pending=[];choose.reset?.();onChanged();const representatives=new Map();for(const h of cohort)if(!representatives.has(h.accountKey))representatives.set(h.accountKey,h.id);
  const ordered=[...cohort].sort((a,b)=>(prepareSpecial?Number(b.definition==='THEMANDALORIAN')-Number(a.definition==='THEMANDALORIAN'):0)||nativeSourcePackingPriority(provider,b)-nativeSourcePackingPriority(provider,a));
  for(let index=0;index<ordered.length;index++){
   if(dead||signal.aborted||version!==generation)return;
   const item=ordered[index];let special=null;try{special=await prepareSpecial?.(item);}catch{}if(dead||signal.aborted||version!==generation){special?.release();return;}
   if(special&&(special.definition!==item.definition||special.contract?.metadata?.definition!==item.definition||special.contract?.metadata?.modelSha256!==special.modelSha256)){special.release();special=null;}
   if(special){
    const travel=choose({radius:special.radius,height:special.height,index,footprint:special.footprint,travel:true}),spot=travel||choose({radius:special.radius,height:special.height,index,footprint:special.footprint});
    if(!spot){special.release();pending.push({...item,reason:'no-clear-floor-for-exact-native-locomotion-envelope'});continue;}
    const anchor=new THREE.Group();anchor.name=roomId+':'+item.id;anchor.position.set(spot.x,spot.y,spot.z);anchor.rotation.y=spot.yaw;root.add(anchor);let bound;
    try{bound=await special.mount(anchor,index,spot.y);}catch(error){special.release();anchor.removeFromParent();pending.push({...item,reason:'exact-native-locomotion-mount-unavailable'});continue;}
    if(dead||signal.aborted||version!==generation){special.release();anchor.removeFromParent();return;}
    const role=representatives.get(item.accountKey)===item.id?'account':'owned-extra';anchor.userData={allyCode:item.accountKey,actorId:item.instanceId,instanceId:item.instanceId,definition:item.definition,modelKey:special.contract.metadata.modelKey,modelSha256:special.modelSha256,modelMissing:false,role,radius:special.radius,height:special.height,sourceFloor:spot.sourceFloor,footprint:special.footprint,attentionYawLocked:true,nativeScale:special.contract.metadata,collisionPolicy:special.collisionPolicy||'source-envelope',motionSource:special.motionSource||'original-run-mandalorian',identitySource:'confirmed-complete-roster-instance'};
    const handle={...item,root:anchor,head:bound.head,generation:version,exactRig:special.contract.metadata.sourceRef,modelKey:special.contract.metadata.modelKey,sourceCapability:special.sourceCapability||'original-run-mandalorian',nativeActor:special,mobile:true};
    rows.set(item.id,{anchor,head:bound.head,lease:special,spot,handle,entry:{id:item.instanceId,definition:item.definition,modelKey:special.contract.metadata.modelKey,role,account:{allyCode:item.accountKey}},radius:special.radius,height:special.height,motion:bound.motion,motionBinding:bound,travelling:Boolean(travel)});anchor.updateMatrixWorld(true);onChanged();continue;
   }
   const lease=await provider.acquire({definition:item.definition,instanceId:item.instanceId,animationIdentity:item.id},{signal});
   if(dead||signal.aborted||version!==generation){lease.release?.();return;}
   const receipt=lease.animation?.sourceReceipt,dynamic=lease.exact===true&&lease.sourceValidated===true&&lease.pose?.baked===false&&lease.animation?.verified===true&&receipt?.verified===true&&receipt.originalWeightedSkinRestored===true&&receipt.modelSha256===lease.modelSha256&&receipt.sourceCycleSha256===lease.pose.sha256;
   if(!dynamic){lease.release?.();pending.push({...item,reason:lease.reason||lease.animationUnavailable?.reason||'exact-original-skin-native-idle-unavailable'});continue;}
   const scale=lease.scaleContract.outerScale*roomScale,env=lease.animationEnvelope;
   if(!env||env.space!=='export-local'||![env.min,env.max].every(a=>Array.isArray(a)&&a.length===3&&a.every(Number.isFinite))||env.min.some((v,i)=>v>env.max[i])){lease.release();pending.push({...item,reason:'complete-native-idle-envelope-unavailable'});continue;}
   const radius=Math.max(...[env.min[0],env.max[0]].flatMap(x=>[env.min[2],env.max[2]].map(z=>Math.hypot(x,z))))*scale+.05*roomScale,height=(env.max[1]-Math.min(env.min[1],lease.anatomy.soleY))*scale;
   const c=Math.cos(lease.facing.yaw),s=Math.sin(lease.facing.yaw),corners=[env.min[0],env.max[0]].flatMap(x=>[env.min[2],env.max[2]].map(z=>({x:(c*x+s*z)*scale,z:(-s*x+c*z)*scale}))),footprint={minX:Math.min(...corners.map(p=>p.x)),maxX:Math.max(...corners.map(p=>p.x)),minZ:Math.min(...corners.map(p=>p.z)),maxZ:Math.max(...corners.map(p=>p.z))};
   const spot=choose({radius,height,index,definition:item.definition,footprint});
   if(!spot){lease.release();pending.push({...item,reason:'no-clear-room-floor-for-full-native-idle-envelope'});continue;}
   const anchor=new THREE.Group();anchor.name=roomId+':'+item.id;anchor.position.set(spot.x,spot.y-lease.anatomy.soleY*scale,spot.z);anchor.rotation.y=spot.yaw+lease.facing.yaw;anchor.scale.setScalar(scale);anchor.add(lease.object);root.add(anchor);
   let head=null;lease.object.traverse(n=>{if(!head&&n.userData.nativeBoneName==='headJNT')head=n;});
   if(!head){head=new THREE.Object3D();head.position.fromArray(lease.anatomy.headAnchor);anchor.add(head);}
   const role=representatives.get(item.accountKey)===item.id?'account':'owned-extra';
   anchor.userData={allyCode:item.accountKey,actorId:item.instanceId,instanceId:item.instanceId,definition:item.definition,modelKey:lease.scaleContract.metadata.modelKey,modelSha256:lease.modelSha256,modelMissing:false,role,radius,height,sourceFloor:spot.sourceFloor,footprint,attentionYawLocked:true,nativeScale:{outerScale:scale,roomScale},motionSource:'original-own-native-idle',identitySource:'confirmed-complete-roster-instance'};
   const handle={...item,root:anchor,head,generation:version,exactRig:receipt.basisReceiptSha256,modelKey:lease.scaleContract.metadata.modelKey,sourceCapability:receipt.sourceCycleSha256,nativeActor:lease,facingYaw:lease.facing.yaw};
   rows.set(item.id,{anchor,head,lease,spot,handle,entry:{id:item.instanceId,definition:item.definition,modelKey:lease.scaleContract.metadata.modelKey,role,account:{allyCode:item.accountKey}},radius,height});anchor.updateMatrixWorld(true);onChanged();
  }
  for(const [account,representative]of representatives)if(!rows.has(representative)){const fallback=cohort.find(h=>h.accountKey===account&&rows.has(h.id)),row=rows.get(fallback?.id);if(row){row.entry.role='account';row.anchor.userData.role='account';}}onChanged();
 }
 return {rows,handles,reconcile(cohort){if(dead)return Promise.resolve();if(!Array.isArray(cohort)||cohort.length>128||new Set(cohort.map(h=>h?.id)).size!==cohort.length||cohort.some(h=>!h||!/^\d{9}$/.test(h.accountKey)||typeof h.instanceId!=='string'||!h.instanceId||h.instanceId==='0'||h.id!==h.accountKey+':'+h.instanceId||typeof h.definition!=='string'))throw TypeError('Unique exact confirmed cohort instances required');const next=identity(cohort);if(key===next)return work;key=next;handleOrder=cohort.map(h=>h.id);abort?.abort();const controller=new AbortController();abort=controller;const version=++generation;const previous=work;work=(async()=>{try{await previous;}catch{}if(!dead&&!controller.signal.aborted)await build(cohort,version,controller.signal);})();return work;},
  isCurrent(h){const current=rows.get(h?.accountKey+':'+h?.instanceId)?.handle;return !dead&&current?.root===h.root&&current?.generation===h.generation&&current?.definition===h.definition;},
  frame(dt,{visible=true,paused=false,reducedMotion=false}={}){for(const r of rows.values()){
   r.gesture?.restoreIdlePose();
   r.motion?.restoreIdlePose?.();
   const next={visible,paused:paused||!visible,reducedMotion},prior=r.animationPolicy;
   // setReducedMotion invalidates the native player's sampled frame and applies
   // a pose immediately. Repeating it every render defeats source-frame reuse
   // and applies every original skeleton twice, even when the flag is unchanged.
   if(!prior||prior.visible!==next.visible)r.lease.animation?.setVisible(next.visible);
   if(!prior||prior.paused!==next.paused)r.lease.animation?.setPaused(next.paused);
   if(!prior||prior.reducedMotion!==next.reducedMotion)r.lease.animation?.setReducedMotion(next.reducedMotion);
   r.animationPolicy=next;if(visible&&!paused&&!reducedMotion)r.lease.animation?.update(Math.max(0,Math.min(.1,dt)));
  }},
  whenSettled:()=>work,diagnostics:()=>({generation,expected:key?JSON.parse(key).length:0,rendered:rows.size,pending:pending.map(p=>({definition:p.definition,reason:p.reason})),roomScale,source:'exact-original-weighted-skin/native-idle',dead}),
  dispose(){if(dead)return;dead=true;++generation;abort?.abort();clear();handleOrder=[];onChanged();}};
}
