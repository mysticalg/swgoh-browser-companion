import * as THREE from 'three';
const fail=code=>{const e=new Error(code);e.code=code;throw e;};
const matrix=v=>new THREE.Matrix4().fromArray(v);
/** Install ONLY exact original single-index skins and explicitly supplied native nodes.
 * Source topology/materials and original renderer identity are retained. */
export function installRecoveredNativeSkins({gltf,metadata,recovery,basis}){
 const receipt=recovery.receipt;if(receipt.modelSha256!==basis.modelSha256||receipt.sourceBundleSha256!==basis.sourceBundleSha256||receipt.baseBasisReceiptSha256!==basis.receiptSha256)fail('native-idle-recovered-skin-basis-mismatch');
 const nodes=new Map();for(const [o,a]of gltf.parser.associations)if(a.nodes!==undefined){if(!nodes.has(a.nodes))nodes.set(a.nodes,[]);nodes.get(a.nodes).push(o);o.userData.nativeIdleNodeIndex=a.nodes;}
 const byId=new Map(),bindings=[...metadata.exportNodeBindings],rest={...metadata.restLocalMatrices},extras=new Map(receipt.additionalSourceTransforms.map(r=>[r.transformPathId,r])),removed=[],semanticAliases=[];
 for(const b of bindings){const candidates=(nodes.get(b.nodeIndex)||[]).filter(n=>n.userData.nativeBoneName===b.bone);if(candidates.length!==1)fail('native-idle-recovered-source-target-unavailable');if(!byId.has(b.transformPathId))byId.set(b.transformPathId,candidates[0]);}
 let nextIndex=Math.max(...nodes.keys())+1;const constructing=new Set();
 function ensure(id){if(byId.has(id))return byId.get(id);const source=extras.get(id);if(!source||constructing.has(id))fail('native-idle-recovered-extra-source-node-unavailable');constructing.add(id);const parent=ensure(source.parentTransformPathId),node=new THREE.Bone(),index=nextIndex++;node.name=source.bone;node.userData.nativeBoneName=source.bone;node.userData.nativeIdleNodeIndex=index;node.userData.originalSourceTransformId=id;node.matrixAutoUpdate=false;node.matrix.copy(matrix(source.localMatrix));node.visible=source.active!==false;parent.add(node);nodes.set(index,[node]);gltf.parser.associations.set(node,{nodes:index});byId.set(id,node);bindings.push({nodeIndex:index,transformPathId:id,sourcePath:source.path,bone:source.bone,installedOriginalSourceNode:true});rest[id]=source.localMatrix;constructing.delete(id);return node;}
 for(const id of extras.keys())ensure(id);
 const N=matrix(basis.exportNormalizationMatrix),Ni=N.clone().invert(),normalMatrix=new THREE.Matrix3().getNormalMatrix(N),point=new THREE.Vector3();let recoveredVertices=0;
 for(const input of recovery.skins){const s=input.metadata,candidates=(nodes.get(s.exportNodeIndex)||[]).filter(n=>n.isMesh);if(candidates.length!==1)fail('native-idle-recovered-renderer-ambiguous');const old=candidates[0],proof=metadata.skinRestorationProof.find(p=>p.nodeIndex===s.exportNodeIndex);
  if(proof?.kind!=='recovered-original-single-index'||old.geometry.attributes.position.count!==s.vertices||old.name!==s.renderer)fail('native-idle-recovered-renderer-substitution-refused');
  const used=[...new Set(input.boneIndices)].sort((a,b)=>a-b),nativeToCompact=new Map(used.map((n,i)=>[n,i]));if(used.length>65535)fail('native-idle-recovered-bone-budget');
  const positions=new Float32Array(s.vertices*3),normals=new Float32Array(s.vertices*3),joints=new Uint16Array(s.vertices*4),weights=new Float32Array(s.vertices*4);
  for(let i=0;i<s.vertices;i++){point.fromArray(input.positions,i*3).applyMatrix4(N).toArray(positions,i*3);point.fromArray(input.normals,i*3).applyMatrix3(normalMatrix).normalize().toArray(normals,i*3);joints[i*4]=nativeToCompact.get(input.boneIndices[i]);weights[i*4]=input.weights[i];}
  const geometry=old.geometry.clone();geometry.setAttribute('position',new THREE.BufferAttribute(positions,3));geometry.setAttribute('normal',new THREE.BufferAttribute(normals,3));geometry.setAttribute('skinIndex',new THREE.BufferAttribute(joints,4));geometry.setAttribute('skinWeight',new THREE.BufferAttribute(weights,4));
  const mesh=new THREE.SkinnedMesh(geometry,old.material);THREE.Object3D.prototype.copy.call(mesh,old,false);mesh.userData.nativeIdleNodeIndex=s.exportNodeIndex;mesh.userData.recoveredOriginalSkin={overlaySha256:recovery.recoveryOverlaySha256,sourceRendererId:s.rendererPathId,nativeToCompact:[...nativeToCompact]};
  const bones=used.map(index=>ensure(s.bones[index].transformPathId)),inverses=used.map(index=>matrix(s.bones[index].originalBindMatrix).multiply(Ni));mesh.bind(new THREE.Skeleton(bones,inverses),new THREE.Matrix4());
  const parent=old.parent,index=parent.children.indexOf(old);parent.add(mesh);parent.children.splice(parent.children.indexOf(mesh),1);parent.children.splice(index,0,mesh);parent.remove(old);for(const child of [...old.children])mesh.add(child);gltf.parser.associations.delete(old);gltf.parser.associations.set(mesh,{nodes:s.exportNodeIndex});nodes.set(s.exportNodeIndex,[mesh]);removed.push(old);semanticAliases.push([old,mesh]);recoveredVertices+=s.vertices;
 }
 return {semanticAliases,metadata:{...metadata,exportNodeBindings:bindings,restLocalMatrices:rest},recoveredVertices,additionalSourceNodes:extras.size,commit(){for(const old of removed){old.geometry.dispose();old.skeleton?.dispose();}}};
}
