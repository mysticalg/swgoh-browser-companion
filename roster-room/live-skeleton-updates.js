/** Defer a rendered clone's eager skeleton pass to its renderer. CPU skin
 * consumers synchronize dirty skeletons on demand; no pose/frame is skipped.
 * The template/envelope adapter does not install this policy.
 */
export function createLiveSkeletonUpdateGuard(root){
 const states=new Map(),hooks=[];let dead=false,updates=0,cpuUpdates=0;
 root.traverse(mesh=>{if(mesh.isSkinnedMesh&&mesh.skeleton&&!states.has(mesh.skeleton))states.set(mesh.skeleton,{skeleton:mesh.skeleton,dirty:true});});
 function install(object,key,make){const descriptor=Object.getOwnPropertyDescriptor(object,key),prior=object[key],installed=make(prior);object[key]=installed;hooks.push({object,key,descriptor,installed});}
 function restore(){for(const hook of hooks.reverse())if(hook.object[hook.key]===hook.installed){if(hook.descriptor)Object.defineProperty(hook.object,hook.key,hook.descriptor);else delete hook.object[hook.key];}states.clear();hooks.length=0;}
 function markDirty(){if(!dead)for(const state of states.values())state.dirty=true;}
 function ensure(skeleton){const state=states.get(skeleton);if(state?.dirty){cpuUpdates++;skeleton.update();}}
 try{
 for(const state of states.values())install(state.skeleton,'update',prior=>function(){const result=prior.call(this);state.dirty=false;updates++;return result;});
 install(root,'updateMatrixWorld',prior=>function(force){markDirty();return prior.call(this,force);});
 install(root,'updateWorldMatrix',prior=>function(parents,children,force){markDirty();return prior.call(this,parents,children,force);});
 root.traverse(mesh=>{if(!mesh.isSkinnedMesh||!states.has(mesh.skeleton))return;
  install(mesh,'getVertexPosition',prior=>function(index,target){ensure(this.skeleton);return prior.call(this,index,target);});
  install(mesh,'raycast',prior=>function(raycaster,intersections){ensure(this.skeleton);return prior.call(this,raycaster,intersections);});
 });
 }catch(error){dead=true;restore();throw error;}
 return {synchronize(){for(const state of states.values())ensure(state.skeleton);},
  diagnostics:()=>({policy:'renderer-owned-with-dirty-CPU-skin-guard',skeletons:states.size,dirty:[...states.values()].filter(state=>state.dirty).length,updates,cpuUpdates,disposed:dead}),
  dispose(){if(dead)return;dead=true;restore();}};
}
