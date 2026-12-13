import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
// Node-only numeric fixture: same original binary geometry/skin, omit image
// decoding only. The presented browser fixture loads the complete original GLB.
export async function numericRig(bytes){
 const b=Buffer.from(bytes),size=b.readUInt32LE(12),doc=JSON.parse(b.subarray(20,20+size));
 delete doc.images;delete doc.textures;delete doc.samplers;delete doc.materials;
 for(const mesh of doc.meshes)for(const p of mesh.primitives)delete p.material;
 doc.buffers[0].uri='data:application/octet-stream;base64,'+b.subarray(28+size).toString('base64');
 globalThis.ProgressEvent??=class {constructor(type,options){this.type=type;Object.assign(this,options);}};
 return (await new GLTFLoader().parseAsync(JSON.stringify(doc),'' )).scene;
}
