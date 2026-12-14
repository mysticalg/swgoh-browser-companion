/** Room, original NPC and confirmed actor owners have already refreshed their
 * world matrices. The embedded camera may move afterwards through orbit input.
 * Refresh its ancestor chain, then avoid a second walk of the entire scene.
 */
export function renderCurrentModernWorld(renderer,scene,camera){
 camera.updateWorldMatrix(true,false);
 const prior=scene.matrixWorldAutoUpdate;scene.matrixWorldAutoUpdate=false;
 try{return renderer.render(scene,camera);}finally{scene.matrixWorldAutoUpdate=prior;}
}
