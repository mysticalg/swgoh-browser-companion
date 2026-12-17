// Self-contained conservative native rig fingerprint. Geometry, semantic joint
// paths, bind matrices, reference/world transforms and original images agree;
// container metadata alone may differ. No same-name or variant inference.
import * as THREE from 'three';
const bytesOf=value=>value instanceof ArrayBuffer?new Uint8Array(value):new Uint8Array(value.buffer,value.byteOffset,value.byteLength);
export async function sha256(value){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytesOf(value)))].map(n=>n.toString(16).padStart(2,'0')).join('');}
export async function mandalorianRigSignature(input){
 const bytes=bytesOf(input),view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);if(view.getUint32(0,true)!==0x46546c67)throw Error('GLB required');
 const size=view.getUint32(12,true),doc=JSON.parse(new TextDecoder().decode(bytes.subarray(20,20+size))),bin=28+size,parents=new Map();doc.nodes.forEach((n,i)=>{for(const c of n.children||[])parents.set(c,i);});
 const path=i=>{const parts=[];while(i!==undefined){if(doc.nodes[i].extras?.nativeBoneName)parts.unshift(doc.nodes[i].extras.nativeBoneName);i=parents.get(i);}return parts.join('/');};
 const round=n=>Math.round(n*1e7)/1e7;
 const local=n=>n.matrix?new THREE.Matrix4().fromArray(n.matrix):new THREE.Matrix4().compose(new THREE.Vector3().fromArray(n.translation||[0,0,0]),new THREE.Quaternion().fromArray(n.rotation||[0,0,0,1]),new THREE.Vector3().fromArray(n.scale||[1,1,1]));
 const world=i=>{const matrix=local(doc.nodes[i]);while(parents.has(i)){i=parents.get(i);matrix.premultiply(local(doc.nodes[i]));}return matrix.toArray().map(round);};
 const bones=doc.nodes.flatMap((n,i)=>n.extras?.nativeBoneName?[{path:path(i),matrix:local(n).toArray().map(round),world:world(i)}]:[]).sort((a,b)=>a.path.localeCompare(b.path));
 const accessorBytes=id=>{const a=doc.accessors[id],b=doc.bufferViews[a.bufferView],width={SCALAR:1,VEC2:2,VEC3:3,VEC4:4,MAT4:16}[a.type],component={5121:1,5123:2,5125:4,5126:4}[a.componentType];if(b.byteStride)throw Error('Interleaved source requires a separate rebind audit');return bytes.subarray(bin+(b.byteOffset||0)+(a.byteOffset||0),bin+(b.byteOffset||0)+(a.byteOffset||0)+a.count*width*component);};
 const meshes=[];
 for(const [index,node] of doc.nodes.entries()){if(node.mesh===undefined)continue;const mesh=doc.meshes[node.mesh],primitives=[];
  for(const p of mesh.primitives){const attributes={};for(const name of Object.keys(p.attributes).sort())attributes[name]=await sha256(accessorBytes(p.attributes[name]));primitives.push({attributes,indices:await sha256(accessorBytes(p.indices))});}
  const skin=node.skin===undefined?null:doc.skins[node.skin];meshes.push({name:node.name,world:world(index),primitives,skin:skin?{joints:skin.joints.map(path),inverseBinds:await sha256(accessorBytes(skin.inverseBindMatrices))}:null});
 }
 meshes.sort((a,b)=>a.name.localeCompare(b.name));const images=[];for(const image of doc.images||[]){if(image.bufferView===undefined)throw Error('Self-contained embedded source images required');const b=doc.bufferViews[image.bufferView];images.push(await sha256(bytes.subarray(bin+(b.byteOffset||0),bin+(b.byteOffset||0)+b.byteLength)));}images.sort();
 return {boneCount:bones.length,boneTreeSha256:await sha256(new TextEncoder().encode(JSON.stringify(bones))),geometrySkinSha256:await sha256(new TextEncoder().encode(JSON.stringify(meshes))),imagesSha256:await sha256(new TextEncoder().encode(JSON.stringify(images))),embeddedImages:images.length};
}
