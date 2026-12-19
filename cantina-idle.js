import * as THREE from 'three';
// Subtle procedural idle motion on the extracted native rig. No mesh-wide
// floating or stretching; feet stay at their authored standing location.
export function createCantinaIdle(model,seed=0){
 const joints=[];model.updateMatrixWorld(true);
 const skeletons=new Map();
 model.traverse(node=>{
  node.updateMatrix();node.matrixAutoUpdate=false;
  if(node.isSkinnedMesh){
   const key=node.skeleton.bones.map(bone=>bone.uuid).join('|'),shared=skeletons.get(key);
   if(shared&&shared.boneInverses.every((matrix,i)=>matrix.equals(node.skeleton.boneInverses[i]))){node.skeleton.dispose();node.skeleton=shared;}
   else skeletons.set(key,node.skeleton);
  }
  if(!node.isBone)return;
  const name=node.name.toLowerCase(),head=/^head.*jnt|head_jnt/.test(name),chest=/spine2.*jnt|chest.*jnt/.test(name);
  if(!head&&!chest)return;
  const inverse=node.getWorldQuaternion(new THREE.Quaternion()).invert();
  joints.push({node,base:node.quaternion.clone(),axis:new THREE.Vector3(head?0:1,head?1:0,0).applyQuaternion(inverse).normalize(),head});
 });
 const delta=new THREE.Quaternion(),phase=(Number(seed)||0)*2.3999632297;
 return {jointCount:joints.length,sample(seconds){
  for(const joint of joints){
   const angle=joint.head ? .065*Math.sin(seconds*.53+phase)*Math.sin(seconds*.17+phase):.008*Math.sin(seconds*1.7+phase);
   joint.node.quaternion.copy(joint.base).multiply(delta.setFromAxisAngle(joint.axis,angle));
   joint.node.updateMatrix();
  }
 }};
}
