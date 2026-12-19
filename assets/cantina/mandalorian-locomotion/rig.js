// Same conservative structural contract as the proven owner compatibility
// package. Container metadata alone may differ; source rig/skin/images may not.
import * as T from 'three';
const bytesOf=v=>v instanceof ArrayBuffer?new Uint8Array(v):new Uint8Array(v.buffer,v.byteOffset,v.byteLength);
export async function sha256(v){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytesOf(v)))].map(n=>n.toString(16).padStart(2,'0')).join('');}
export async function mandalorianRigSignature(input){
 const bytes=bytesOf(input),view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);if(view.getUint32(0,true)!==0x46546c67)throw Error('GLB required');
 const size=view.getUint32(12,true),doc=JSON.parse(new TextDecoder().decode(bytes.subarray(20,20+size))),bin=28+size,parents=new Map();doc.nodes.forEach((n,i)=>{for(const c of n.children||[])parents.set(c,i);});
 const path=i=>{const p=[];while(i!==undefined){if(doc.nodes[i].extras?.nativeBoneName)p.unshift(doc.nodes[i].extras.nativeBoneName);i=parents.get(i);}return p.join('/');},round=n=>Math.round(n*1e7)/1e7;
 const local=n=>n.matrix?new T.Matrix4().fromArray(n.matrix):new T.Matrix4().compose(new T.Vector3().fromArray(n.translation||[0,0,0]),new T.Quaternion().fromArray(n.rotation||[0,0,0,1]),new T.Vector3().fromArray(n.scale||[1,1,1]));
 const world=i=>{const m=local(doc.nodes[i]);while(parents.has(i)){i=parents.get(i);m.premultiply(local(doc.nodes[i]));}return m.toArray().map(round);};
 const bones=doc.nodes.flatMap((n,i)=>n.extras?.nativeBoneName?[{path:path(i),matrix:local(n).toArray().map(round),world:world(i)}]:[]).sort((a,b)=>a.path.localeCompare(b.path));
 const accessorBytes=id=>{const a=doc.accessors[id],b=doc.bufferViews[a.bufferView],width={SCALAR:1,VEC2:2,VEC3:3,VEC4:4,MAT4:16}[a.type],component={5121:1,5123:2,5125:4,5126:4}[a.componentType];if(b.byteStride)throw Error('Interleaved rig needs a separate audit');return bytes.subarray(bin+(b.byteOffset||0)+(a.byteOffset||0),bin+(b.byteOffset||0)+(a.byteOffset||0)+a.count*width*component);};
 const meshes=[];for(const [i,n] of doc.nodes.entries()){if(n.mesh===undefined)continue;const primitives=[];for(const p of doc.meshes[n.mesh].primitives){const attributes={};for(const k of Object.keys(p.attributes).sort())attributes[k]=await sha256(accessorBytes(p.attributes[k]));primitives.push({attributes,indices:await sha256(accessorBytes(p.indices))});}const s=n.skin===undefined?null:doc.skins[n.skin];meshes.push({name:n.name,world:world(i),primitives,skin:s?{joints:s.joints.map(path),inverseBinds:await sha256(accessorBytes(s.inverseBindMatrices))}:null});}
 meshes.sort((a,b)=>a.name.localeCompare(b.name));const images=[];for(const im of doc.images||[]){if(im.bufferView===undefined)throw Error('Embedded original images required');const b=doc.bufferViews[im.bufferView];images.push(await sha256(bytes.subarray(bin+(b.byteOffset||0),bin+(b.byteOffset||0)+b.byteLength)));}images.sort();
 const digest=v=>sha256(new TextEncoder().encode(JSON.stringify(v)));return {boneCount:bones.length,boneTreeSha256:await digest(bones),geometrySkinSha256:await digest(meshes),imagesSha256:await digest(images),embeddedImages:images.length};
}
