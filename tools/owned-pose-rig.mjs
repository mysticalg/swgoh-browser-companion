// Minimal deterministic GLB rig/skin sampler shared by export and verification.
// No texture decoder, browser globals, network access, or animation retargeting.
import * as THREE from 'three';

export function readRig(bytes){
 const buffer=bytes instanceof ArrayBuffer?bytes:bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);
 const view=new DataView(buffer);
 if(view.getUint32(0,true)!==0x46546c67||view.getUint32(4,true)!==2||view.getUint32(8,true)!==buffer.byteLength)throw Error('Invalid GLB');
 const jsonSize=view.getUint32(12,true),doc=JSON.parse(new TextDecoder().decode(new Uint8Array(buffer,20,jsonSize))),bin=28+jsonSize;
 const width={SCALAR:1,VEC2:2,VEC3:3,VEC4:4,MAT4:16},types={5121:Uint8Array,5123:Uint16Array,5125:Uint32Array,5126:Float32Array};
 const accessor=id=>{const a=doc.accessors[id],b=doc.bufferViews[a.bufferView];if(b.byteStride)throw Error('Interleaved accessor unsupported');return new types[a.componentType](buffer,bin+(b.byteOffset||0)+(a.byteOffset||0),a.count*width[a.type]);};
 const root=new THREE.Group(),nodes=doc.nodes.map(n=>{const o=new THREE.Object3D();o.name=n.name||'';o.userData=n.extras||{};if(n.matrix)new THREE.Matrix4().fromArray(n.matrix).decompose(o.position,o.quaternion,o.scale);else{if(n.translation)o.position.fromArray(n.translation);if(n.rotation)o.quaternion.fromArray(n.rotation);if(n.scale)o.scale.fromArray(n.scale);}return o;});
 const children=new Set();doc.nodes.forEach((n,i)=>(n.children||[]).forEach(j=>{nodes[i].add(nodes[j]);children.add(j);}));
 nodes.forEach((o,i)=>{if(!children.has(i))root.add(o);});root.updateMatrixWorld(true);
 const names=new Map();nodes.forEach(o=>{const n=o.userData.nativeBoneName;if(n)names.set(n,names.has(n)?null:o);});
 const rest=nodes.map(o=>({position:o.position.clone(),quaternion:o.quaternion.clone(),scale:o.scale.clone()}));
 const skins=doc.nodes.flatMap((n,index)=>n.mesh===undefined?[]:doc.meshes[n.mesh].primitives.map(p=>({node:nodes[index],indices:accessor(p.indices),positions:accessor(p.attributes.POSITION),joints:p.attributes.JOINTS_0===undefined?null:accessor(p.attributes.JOINTS_0),weights:p.attributes.WEIGHTS_0===undefined?null:accessor(p.attributes.WEIGHTS_0),skin:n.skin===undefined?null:doc.skins[n.skin]}))).map(p=>({...p,inverses:p.skin?accessor(p.skin.inverseBindMatrices):null}));
 const v=new THREE.Vector3(),out=new THREE.Vector3(),temp=new THREE.Vector3();
 function vertices(callback){root.updateMatrixWorld(true);for(const p of skins){const matrices=p.skin?p.skin.joints.map((j,i)=>new THREE.Matrix4().multiplyMatrices(nodes[j].matrixWorld,new THREE.Matrix4().fromArray(p.inverses,i*16))):null;for(let i=0;i<p.positions.length/3;i++){v.fromArray(p.positions,i*3);out.set(0,0,0);if(matrices){for(let k=0;k<4;k++){const weight=p.weights[i*4+k];if(weight)out.addScaledVector(temp.copy(v).applyMatrix4(matrices[p.joints[i*4+k]]),weight);}}else out.copy(v).applyMatrix4(p.node.matrixWorld);callback(out,p,i);}}}
 function bounds(){const b=new THREE.Box3();vertices(v=>b.expandByPoint(v));return b;}
 function reset(){nodes.forEach((o,i)=>{o.position.copy(rest[i].position);o.quaternion.copy(rest[i].quaternion);o.scale.copy(rest[i].scale);});root.updateMatrixWorld(true);}
 function apply(data,time){reset();for(const track of data.tracks){const node=names.get(track.bone);if(!node)throw Error('Unmatched joint '+track.bone);const w=track.property==='quaternion'?4:3;let i=0;while(i+1<track.times.length&&track.times[i+1]<=time)i++;const j=Math.min(i+1,track.times.length-1),span=track.times[j]-track.times[i],alpha=span>0?THREE.MathUtils.clamp((time-track.times[i])/span,0,1):0;if(w===4)node.quaternion.fromArray(track.values,i*w).slerp(new THREE.Quaternion().fromArray(track.values,j*w),alpha);else node[track.property].fromArray(track.values,i*w).lerp(new THREE.Vector3().fromArray(track.values,j*w),alpha);}root.updateMatrixWorld(true);}
 return {doc,root,nodes,names,rest,vertices,bounds,reset,apply};
}

export function weaponHeadDistance(rig){
 const head=rig.names.get('headJNT').getWorldPosition(new THREE.Vector3()),parts=new Map(),closest=new THREE.Vector3();
 rig.vertices((v,p,i)=>{if(!/^(rfl_|pst_|swd_|stf_)/.test(p.node.name))return;if(!parts.has(p))parts.set(p,[]);parts.get(p)[i]=v.clone();});
 let distance=Infinity;
 for(const [p,vertices] of parts)for(let i=0;i<p.indices.length;i+=3){const triangle=new THREE.Triangle(vertices[p.indices[i]],vertices[p.indices[i+1]],vertices[p.indices[i+2]]);distance=Math.min(distance,triangle.closestPointToPoint(head,closest).distanceTo(head));}
 return distance;
}
