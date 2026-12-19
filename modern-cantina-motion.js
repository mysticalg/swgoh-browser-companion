import * as THREE from 'three';
import {clone as cloneSkeleton} from 'three/addons/utils/SkeletonUtils.js';
import {createNativeScaleContract,assertNativeSourceNormalization,assertNativeScalePlacement} from './cantina-native-scale.js';
import {MANDALORIAN_LOCOMOTION as native,worldEnvelope} from './assets/cantina/mandalorian-locomotion/player.js';

/** Bridge an independently proven original prefab unit basis to the Modern
 * scale-one room. It does not reuse Classic's NPC/room multiplier. */
export function modernMandalorianContract(template,receipt,roomMatrix){
 if(receipt?.verified!==true||receipt.primaryPinned!==true||receipt.nativeBasis!=='unity-prefab-authoring-units-v1'||receipt.modelKey!=='mandalorian'||!receipt.definitions.includes('THEMANDALORIAN')||receipt.modelSha256!==native.model.ownerGlbSha256||receipt.sourceBundleSha256!==native.source.bundleSha256||receipt.nativeActorScale!==1)throw Error('Matching original Mandalorian prefab source receipt required');
 if(template?.userData.loadedModelSha256!==native.model.sha256)throw Error('Exact restored-skin Mandalorian model required');
 let root=null;template.traverse(node=>{if(node.userData.nativeBoneName===native.prefab){if(root)throw Error('Ambiguous Mandalorian normalization');root=node;}});
 if(!root||root.scale.x>=0||root.scale.y<=0||Math.abs(root.scale.y-receipt.exporterNormalizationScale)>1e-9||root.scale.distanceTo(new THREE.Vector3(-root.scale.y,root.scale.y,root.scale.y))>1e-9)throw Error('Original Mandalorian export normalization required');
 const room=new THREE.Matrix4().fromArray(roomMatrix),scale=new THREE.Vector3().setFromMatrixScale(room);if(scale.distanceTo(new THREE.Vector3(1,1,1))>1e-9||room.determinant()<=0)throw Error('Modern positive scale-one mounting frame required');
 const contract=createNativeScaleContract({source:{verified:true,normalized:true,definition:native.definition,modelKey:native.modelKey,modelSha256:native.model.sha256,nodeName:root.name,scale:root.scale.toArray(),sourceRef:'Exact original-skin Mandalorian locomotion package '+native.model.sha256,reflection:{verified:true,axis:'x',policy:'preserve-inner-export',sourceRef:'Exact matching original-skin GLB normalization'}},reference:{verified:true,unitBasisVerified:true,forDefinition:native.definition,forModelSha256:native.model.sha256,nativeActorId:receipt.nativeActorId,nativeActorScale:receipt.nativeActorScale,nativeActorMatrix:receipt.nativeRootWorldMatrix,roomMatrix,sourceRef:'Hash-validated original prefab source receipt '+receipt.modelKey+'; matching original bundle '+receipt.sourceBundleSha256+' and original skin restoration; Modern scale-one source-world mounting frame'}});
 assertNativeSourceNormalization(root,contract,{modelSha256:native.model.sha256});return contract;
}

export async function prepareModernMandalorian({entry,prepareNativeMotion,sourceReceipt,roomMatrix}){
 if(entry.definition!=='THEMANDALORIAN'||entry.modelKey!=='mandalorian'||entry.account?.rosterConfirmed!==true||!entry.account.ownedDefinitions?.includes('THEMANDALORIAN'))return null;
 const prepared=await prepareNativeMotion(entry);if(!prepared?.createMotion||prepared.nativeSource!=='original-run-mandalorian')return null;
 const contract=modernMandalorianContract(prepared.template,sourceReceipt,roomMatrix),model=cloneSkeleton(prepared.template);model.userData.nativeScaleContract=contract;
 const envelope=worldEnvelope(1),bounds=envelope.bounds,localRadius=Math.max(envelope.radius,Math.max(...[bounds.min[0],bounds.max[0]].flatMap(x=>[bounds.min[2],bounds.max[2]].map(z=>Math.hypot(x,z))))+.15),radius=contract.toWorldLength(localRadius);
 let motion=null,dead=false;const skeletons=new Set();model.traverse(n=>{if(n.isSkinnedMesh)skeletons.add(n.skeleton);});
 const k=contract.outerScale,footprint={minX:(bounds.min[0]-.15)*k,maxX:(bounds.max[0]+.15)*k,minZ:(bounds.min[2]-.15)*k,maxZ:(bounds.max[2]+.15)*k};
 return {model,contract,radius,footprint,height:contract.toWorldLength(bounds.max[1]-Math.min(0,bounds.min[1])),definition:native.definition,modelSha256:native.model.sha256,async mount(stand,seed,floorY){
  if(dead)throw Error('Modern actor disposed');stand.scale.setScalar(contract.outerScale);stand.add(model);stand.updateMatrixWorld(true);assertNativeScalePlacement(stand,contract);
  motion=await prepared.createMotion(model,seed,{contract,floorY:()=>floorY,reserveClearance:envelope=>Number.isFinite(envelope?.radius)&&envelope.radius<=radius+.001});let head=null;model.traverse(n=>{if(!head&&n.userData.nativeBoneName==='headJNT')head=n;});if(!head)throw Error('Exact Mandalorian head bone missing');return {motion,head,idleClip:prepared.idleData.name,walkClip:prepared.walkData.name};
 },release(){if(dead)return;dead=true;motion?.dispose();model.removeFromParent();for(const skeleton of skeletons)skeleton.dispose();skeletons.clear();}};
}
