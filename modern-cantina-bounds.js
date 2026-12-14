// A Unity static batch stores the positions for the whole combined source mesh.
// Each native renderer selects only some of its indices. Three's default bounds
// use every position, including vertices this renderer can never submit.
const owners=new WeakMap();
const fixedShaders=new Set(['Custom/Env/Lightmap, Emission and Fog','Custom/Env/Lightmap, Emission and Fog w MatCap']);

/** Bounds cover the entire selected index buffer, independently of drawRange or
 * material groups, so changes to those ranges cannot expose an unbounded vertex.
 * Invalid/empty/non-indexed data is left to its existing bound policy. */
export function computeIndexedBounds(geometry,T){
 const position=geometry?.getAttribute?.('position'),index=geometry?.getIndex?.();
 if(!position||position.itemSize<3||!index||!Number.isSafeInteger(index.count)||index.count<1||!Number.isSafeInteger(position.count)||position.count<1)return null;
 const box=new T.Box3(),point=new T.Vector3();box.makeEmpty();
 for(let i=0;i<index.count;i++){
  const vertex=index.getX(i);if(!Number.isSafeInteger(vertex)||vertex<0||vertex>=position.count)return null;
  point.set(position.getX(vertex),position.getY(vertex),position.getZ(vertex));if(![point.x,point.y,point.z].every(Number.isFinite))return null;
  box.expandByPoint(point);
 }
 if(box.isEmpty())return null;
 const center=box.getCenter(new T.Vector3());let radiusSquared=0;
 for(let i=0;i<index.count;i++){const vertex=index.getX(i);point.set(position.getX(vertex),position.getY(vertex),position.getZ(vertex));radiusSquared=Math.max(radiusSquared,center.distanceToSquared(point));}
 const radius=Math.sqrt(radiusSquared);if(!Number.isFinite(radius))return null;
 // Source positions are float32, while GPU transforms can round differently
 // from the CPU culling transform. Keep a small conservative boundary margin.
 return {box,sphere:new T.Sphere(center,radius+Math.max(1e-6,radius*1e-6))};
}

function fixedSubset(node){
 if(!node.isMesh||node.isSkinnedMesh||node.isInstancedMesh||node.userData.staticBatched!==true||node.geometry?.morphAttributes?.position?.length)return false;
 const materials=[node.material].flat();return materials.length>0&&materials.every(material=>material?.isShaderMaterial&&material.userData.coverage==='native-equations-engine-globals-unverified'&&fixedShaders.has(material.userData.nativeShader));
}

/** The room owns every user of its native geometry. Displaced/skinned/VFX draws
 * retain their original bounds, including any geometry shared with such a draw.
 * No position/index/material/transform/visibility or frustum flag is changed. */
export function installModernStaticBounds({root,THREE:T}={}){
 if(!root?.isObject3D||!T?.Box3||!T?.Sphere||!T?.Vector3)throw TypeError('Native room root and its THREE required');
 if(owners.has(root))return owners.get(root);
 const users=new Map(),records=[];let dead=false,meshes=0,skipped=0;
 root.traverse(node=>{if(node.isMesh&&node.geometry){if(!users.has(node.geometry))users.set(node.geometry,[]);users.get(node.geometry).push(node);}});
 for(const [geometry,nodes] of users){
  if(!nodes.every(fixedSubset)){skipped++;continue;}
  const bounds=computeIndexedBounds(geometry,T);if(!bounds){skipped++;continue;}
  records.push({geometry,priorBox:geometry.boundingBox,priorSphere:geometry.boundingSphere,...bounds});
  geometry.boundingBox=bounds.box;geometry.boundingSphere=bounds.sphere;meshes+=nodes.length;
 }
 const count=records.length;
 const controller={describe:()=>({geometries:count,meshes,skippedGeometries:skipped,disposed:dead,policy:'indexed-subset bounds; fixed native796/808 static draws only'}),restore(){
  if(dead)return;dead=true;
  for(const record of records){if(record.geometry.boundingBox===record.box)record.geometry.boundingBox=record.priorBox;if(record.geometry.boundingSphere===record.sphere)record.geometry.boundingSphere=record.priorSphere;}
  records.length=0;if(owners.get(root)===controller)owners.delete(root);
 }};
 owners.set(root,controller);return controller;
}
