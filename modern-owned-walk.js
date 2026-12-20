import * as THREE from 'three';
import {clone} from 'three/addons/utils/SkeletonUtils.js';
import {createNativeScaleContract} from './cantina-native-scale.js';
import {OWNED_MOTION_MODELS} from './cantina-owned-motion-catalogue.js';
import {loadCharacterLocomotion,createCharacterLocomotion} from './character-locomotion.js';

// Exact model normalization audited in docs/cantina-world-scale-audit.md.
const scales={luke_ep4:.9482315587383587,leia_princess:.9928006933371026,han:.9354265395547363,obiwanep4:.9446923520576735,macewindu:.9525372304952368,reyjakku:.9853775161213728};
export async function prepareModernOwnedWalk({entry,prepareNativeMotion,roomMatrix,locomotionOptions}){
 if(!entry||entry.account?.rosterConfirmed!==true||!entry.account.ownedDefinitions?.includes(entry.definition)||OWNED_MOTION_MODELS[entry.definition]!==entry.modelKey)return null;
 const prepared=await prepareNativeMotion(entry),identity=prepared?.template?.userData.ownedMotionIdentity;
 if(!identity||identity.definition!==entry.definition||identity.modelKey!==entry.modelKey)return null;
 const walkData=await loadCharacterLocomotion(entry.modelKey,identity,locomotionOptions);
 const model=clone(prepared.template),nodes=[];model.traverse(n=>{if(n.userData.nativeBoneName==='unit.char_'+entry.modelKey+'_pre')nodes.push(n);});
 const source=nodes[0],s=scales[entry.modelKey];if(nodes.length!==1||source.scale.distanceTo(new THREE.Vector3(-s,s,s))>1e-7)throw Error('Exact owned walk normalization required');
 const contract=createNativeScaleContract({source:{verified:true,normalized:true,definition:entry.definition,modelKey:entry.modelKey,modelSha256:identity.modelSha256,nodeName:source.name,scale:source.scale.toArray(),sourceRef:'docs/cantina-world-scale-audit.md#'+entry.modelKey,reflection:{verified:true,axis:'x',policy:'preserve-inner-export',sourceRef:'Exact owned poses v2 model'}},reference:{verified:true,unitBasisVerified:true,forDefinition:entry.definition,forModelSha256:identity.modelSha256,nativeActorId:'unit.char_'+entry.modelKey+'_pre',nativeActorScale:1,roomMatrix,sourceRef:'Exact native prefab scale-one actor; audited exporter normalization'}});
 model.userData.nativeScaleContract=contract;
 const bounds=[walkData,...prepared.poses].map(p=>p.contact.bounds),k=contract.outerScale,min=[0,1,2].map(i=>Math.min(...bounds.map(b=>b.min[i]))),max=[0,1,2].map(i=>Math.max(...bounds.map(b=>b.max[i]))),footprint={minX:(min[0]-.15)*k,maxX:(max[0]+.15)*k,minZ:(min[2]-.15)*k,maxZ:(max[2]+.15)*k};
 const visualFootprint={...footprint};let pelvis=null;model.updateMatrixWorld(true);model.traverse(n=>{if(n.userData.nativeBoneName==='pelvicJNT')pelvis=n;});const center=pelvis?pelvis.getWorldPosition(new THREE.Vector3()).multiplyScalar(k):new THREE.Vector3(),bodyRadius=.45;const bodyRoot=new THREE.Group(),supportRoot=new THREE.Group();bodyRoot.name='APP:humanoid-body-navigation-origin';bodyRoot.position.set(-center.x/k,0,-center.z/k);bodyRoot.add(supportRoot);supportRoot.add(model);Object.assign(footprint,{minX:-bodyRadius,maxX:bodyRadius,minZ:-bodyRadius,maxZ:bodyRadius});for(const key of ['minX','maxX'])visualFootprint[key]-=center.x;for(const key of ['minZ','maxZ'])visualFootprint[key]-=center.z;
 let motion=null,dead=false;
 return {model,contract,footprint,radius:bodyRadius,bodyRadius,visualFootprint,collisionPolicy:'humanoid-body/native-weapon-overhang',height:(max[1]-Math.min(0,min[1]))*k,definition:entry.definition,modelSha256:identity.modelSha256,motionSource:'native-relaxed-walk',sourceCapability:'native-relaxed-walk',async mount(stand,seed,floorY){stand.scale.setScalar(k);stand.add(bodyRoot);stand.updateMatrixWorld(true);motion=createCharacterLocomotion(model,{idleData:prepared.idleData,walkData,supportRoot,stand,seed,floorY:()=>stand.getWorldPosition(new THREE.Vector3()).y});let head=null;model.traverse(n=>{if(n.userData.nativeBoneName==='headJNT')head=n;});if(!head)throw Error('Owned walk head missing');return {motion,head,idleClip:prepared.idleData.name,walkClip:walkData.name};},release(){if(dead)return;dead=true;motion?.dispose();bodyRoot.removeFromParent();model.removeFromParent();const skeletons=new Set();model.traverse(n=>{if(n.isSkinnedMesh)skeletons.add(n.skeleton);});for(const s of skeletons)s.dispose();}};
}
