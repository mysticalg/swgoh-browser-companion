/** Private bridge policy for the pinned r187 hologram factory only. Each
 * admitted material owns one source mesh slot/group. The native hook still
 * runs first and validates/copies every current uniform and sampler value.
 *
 * r187 refreshes uniforms on material-ID changes before its separate
 * uniformsNeedUpdate block. A first material draw after an earlier standard
 * draw in an auto-reset frame must change material ID. Do not clear the flag
 * for the frame's first draw: a prior render exception can skip r187's final
 * _currentMaterialId reset. Repeated/shared/multipass calls keep the flag.
 */
export function installModernHologramUploadPolicy({THREE:T,root,before,source}){
 if(T.REVISION!=='187')return ()=>{};
 const usage=new Map(),restorers=new Set(),materials=new Map(source.materials.map(m=>[m.id,m]));
 root.traverse(object=>{if(!object.isMesh)return;for(const [slot,material] of [object.material].flat().entries()){
  if(!material)continue;let rows=usage.get(material);if(!rows){rows=[];usage.set(material,rows);}rows.push({object,slot});
 }});
 for(const binding of source.bindings){
  const candidate=[...usage].find(([material,rows])=>rows.length===1&&rows[0].object.userData.nativeRendererId===binding.rendererId&&rows[0].slot===binding.materialSlot);
  if(!candidate)continue;
  const [material,[{object,slot}]]=candidate,old=before.get(object)?.[slot],native=materials.get(binding.materialId),shader=source.shaders[native?.shader.split(':')[1]];
  const geometry=object.geometry,groups=geometry.groups.filter(group=>group.materialIndex===slot),prior=material.onBeforeRender;
  if(!old||old===material||old.userData.nativeMaterialId!==binding.materialId||material.userData.nativeMaterialId!==binding.materialId||material.userData.coverage!=='compiled-687-821-source-raw-gamma'||material.userData.sourceShaderSha256!==shader?.serializedSha256||!material.isShaderMaterial||!material.forceSinglePass||!Array.isArray(object.material)||groups.length!==1||typeof prior!=='function')continue;
  const group=groups[0],seen=new WeakMap();
  function installed(renderer,scene,camera,drawGeometry,drawObject,drawGroup){
   const standard=renderer?.isWebGLRenderer===true&&typeof renderer.render==='function'&&typeof renderer.renderBufferDirect==='function';
   const info=standard?renderer.info:null,render=info?.render,frame=render?.frame,calls=render?.calls,autoReset=info?.autoReset;
   const known=standard&&Number.isSafeInteger(frame)&&frame>0&&Number.isSafeInteger(calls)&&calls>=0;
   const previous=known?seen.get(renderer):undefined,first=known&&(previous===undefined||frame>previous);
   // Observe foreign and failed hook calls too. A later owner call cannot
   // assume that this material has not already become current in this frame.
   if(known)seen.set(renderer,previous===undefined?frame:Math.max(previous,frame));
   else if(standard)seen.set(renderer,Infinity);
   const result=prior.apply(this,arguments);
   const after=standard?renderer.info?.render:null;
   if(known&&Number.isSafeInteger(after?.frame))seen.set(renderer,Math.max(seen.get(renderer),after.frame));
   else if(standard)seen.set(renderer,Infinity);
   if(first&&autoReset===true&&info.autoReset===true&&calls>0&&renderer.info===info&&after===render&&after.frame===frame&&after.calls===calls&&scene?.isScene&&camera?.isCamera&&drawObject===object&&drawGeometry===geometry&&object.geometry===geometry&&drawGroup===group&&geometry.groups.includes(group)&&Array.isArray(object.material)&&object.material[slot]===material&&material.forceSinglePass===true&&material.uniformsNeedUpdate===true)material.uniformsNeedUpdate=false;
   return result;
  }
  function restore(){
   if(material.onBeforeRender===installed)material.onBeforeRender=prior;
   material.removeEventListener('dispose',restore);restorers.delete(restore);
  }
  material.onBeforeRender=installed;material.addEventListener('dispose',restore);restorers.add(restore);
 }
 return ()=>{for(const restore of [...restorers])restore();};
}
