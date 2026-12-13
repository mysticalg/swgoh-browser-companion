import * as THREE from 'three';
const HASH=/^[a-f0-9]{64}$/;
/** Presentation-only exact source body geometry at one verified reference pose.
 * This deliberately does NOT replace moving-body/prop safety envelopes. */
export function measureNativeReferencePackingBounds({object,record,pose,sourceRef}){
 if(!object?.isObject3D||object.parent||!HASH.test(record?.modelSha256||'')||pose?.verified!==true||pose.modelSha256!==record.modelSha256||!HASH.test(pose.sha256||'')||!Number.isFinite(pose.time)||!['native-home','native-standing'].includes(pose.source)||typeof sourceRef!=='string')throw TypeError('Exact unparented original source reference required');
 object.updateMatrixWorld(true);const bounds=new THREE.Box3(),point=new THREE.Vector3(),includedRenderers=[],excludedProps=[],ambiguousRenderers=[],hiddenRenderers=[];let vertices=0;
 object.traverse(mesh=>{if(!mesh.isMesh||!mesh.geometry?.attributes.position)return;let visible=true;for(let n=mesh;n;n=n.parent)if(!n.visible){visible=false;break;}const identity={name:mesh.name,nodeIndex:mesh.userData.nativeIdleNodeIndex??null,sourceRef:mesh.userData.rosterBodySourceRef||sourceRef};
  if(!visible){hiddenRenderers.push(identity);return;}if(mesh.userData.rosterBodyRole==='verified-prop'){excludedProps.push(identity);return;}
  if(mesh.userData.rosterBodyRole!=='verified-anatomy')ambiguousRenderers.push(identity);includedRenderers.push(identity);mesh.skeleton?.update();
  for(let i=0;i<mesh.geometry.attributes.position.count;i++){mesh.getVertexPosition(i,point).applyMatrix4(mesh.matrixWorld);if(!Number.isFinite(point.x)||!Number.isFinite(point.y)||!Number.isFinite(point.z))throw Error('Nonfinite original body reference vertex');bounds.expandByPoint(point);vertices++;}
 });
 if(!vertices||bounds.isEmpty())throw Error('Original visible body reference unavailable');
 return Object.freeze({schema:'native-roster-reference-packing/1',verified:true,space:'export-local',min:Object.freeze(bounds.min.toArray()),max:Object.freeze(bounds.max.toArray()),modelSha256:record.modelSha256,poseSha256:pose.sha256,sourceTime:pose.time,source:pose.source,sourceRef,method:'exact-visible-source-body-vertices-at-reference-pose',
  anatomyRegion:'whole-source-body-not-guessed-shoulders',collisionSafeForAnimatedCycle:false,geometryUnchanged:true,vertices,includedRenderers,excludedProps,ambiguousRenderers,hiddenRenderers,
  visibilityPolicy:'current-source-provider-reference-visibility; original renderer curves where available',qualification:'App-authored photo packing may overlap original moving arm sweeps; retain full cycle body and prop envelopes separately'});
}
