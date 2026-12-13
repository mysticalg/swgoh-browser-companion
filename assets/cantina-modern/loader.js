import * as THREE from 'three';

// Native scene data is separate from HUD/account/tasks/arrivals/navigation state.
// A production adapter can replace previewMaterial using the same exact metadata.
export async function loadModernCantina({baseUrl=new URL('./',import.meta.url),materialFactory=null,arcYawOffset=0}={}) {
 const base=new URL(baseUrl,globalThis.location?.href||import.meta.url);
 const spec=await (await fetch(new URL('scene-spec.json',base))).json();
 const root=new THREE.Group();root.name=spec.id;root.scale.z=-1;
 const geometries=new Map(),textures=new Map(),materials=new Map(),draws=[];
 const textureLoader=new THREE.TextureLoader();
 for(const t of spec.textures){
  const tex=await textureLoader.loadAsync(new URL(t.path,base).href);tex.flipY=true;
  tex.colorSpace=THREE.SRGBColorSpace;tex.wrapS=tex.wrapT=THREE.RepeatWrapping;
  textures.set(t.id,tex);
 }
 const lightmapId=spec.lightmaps[0];
 if(lightmapId&&textures.has(lightmapId))textures.get(lightmapId).colorSpace=THREE.NoColorSpace;
 for(const m of spec.meshes){
  const buffer=await (await fetch(new URL(m.path,base))).arrayBuffer();const geometry=new THREE.BufferGeometry();
  for(const [name,a] of Object.entries(m.attributes)){
   const Type=a.type==='<u4'?Uint32Array:a.type==='<u2'?Uint16Array:Float32Array;
   let data=new Type(buffer,a.offset,a.bytes/Type.BYTES_PER_ELEMENT);let size=a.itemSize;
   if(name==='normal'&&size===4){const xyz=new Float32Array(a.count*3);for(let i=0;i<a.count;i++)xyz.set(data.subarray(i*4,i*4+3),i*3);data=xyz;size=3;}
   if(name==='index')geometry.setIndex(new THREE.BufferAttribute(data,1));
   else geometry.setAttribute(name,new THREE.BufferAttribute(data,size));
  }
  geometries.set(m.id,geometry);
 }
 function previewMaterial(native,renderer){
  // Null native material slots are runtime placeholders, not missing art to invent.
  if(!native)return new THREE.MeshBasicMaterial({transparent:true,opacity:0,depthWrite:false});
  const shader=spec.shaders.find(s=>s.id===native.shader)?.name||'';
  const saved=native.native.m_SavedProperties;
  const colors=Object.fromEntries(saved.m_Colors),floats=Object.fromEntries(saved.m_Floats);
  const slot=native.textures.find(t=>t.property==='_MainTex'&&t.texture);
  let map=slot?textures.get(slot.texture):null;
  if(map){map=map.clone();map.repeat.set(slot.native.m_Scale.x,slot.native.m_Scale.y);map.offset.set(slot.native.m_Offset.x,slot.native.m_Offset.y);}
  const holo=/Holo|Additive|Particle|VFX/.test(shader);const tint=holo?(colors._TintColor||colors._Color):(colors._Color||colors._TintColor);
  const alphaSlot=native.textures.find(t=>t.property==='_AlphaTex'&&t.texture);
  const alphaMap=alphaSlot?textures.get(alphaSlot.texture).clone():null;
  if(alphaMap){alphaMap.colorSpace=THREE.NoColorSpace;alphaMap.repeat.set(alphaSlot.native.m_Scale.x,alphaSlot.native.m_Scale.y);alphaMap.offset.set(alphaSlot.native.m_Offset.x,alphaSlot.native.m_Offset.y);}
  const material=new THREE.MeshBasicMaterial({map,color:tint?new THREE.Color(tint.r,tint.g,tint.b):0xffffff,
   side:THREE.DoubleSide,transparent:holo,opacity:tint?.a??1,depthWrite:!holo,alphaMap,
   blending:/Additive|Holo/.test(shader)?THREE.AdditiveBlending:THREE.NormalBlending});
  // This review shader uses the actual original lightmap texture/ST/UV1.
  // Unity RGBM/emission/matcap/fog/hologram programs remain original exported
  // shader data and require a production translation; no parity claim here.
  if(!holo&&renderer.native.m_LightmapIndex!==65535&&lightmapId){
   const lm=textures.get(lightmapId).clone();lm.channel=1;
   const st=renderer.native.m_LightmapTilingOffset;lm.repeat.set(st.x,st.y);lm.offset.set(st.z,st.w);
   material.lightMap=lm;material.lightMapIntensity=2;
  }
  material.userData={nativeMaterialId:native.id,nativeShader:shader,previewOnly:true,floats};return material;
 }
 for(const r of spec.renderers){
  const baseGeometry=geometries.get(r.mesh);if(!baseGeometry)continue;
  const meshSpec=spec.meshes.find(m=>m.id===r.mesh);const geometry=new THREE.BufferGeometry();
  for(const [name,attribute] of Object.entries(baseGeometry.attributes))geometry.setAttribute(name,attribute);
  const indices=[];let start=0;
  for(let i=0;i<r.groups.count;i++){
   const group=meshSpec.groups[r.groups.first+i];
   for(let j=group.start;j<group.start+group.count;j++)indices.push(baseGeometry.index.array[j]);
   geometry.addGroup(start,group.count,Math.min(i,r.materials.length-1));start+=group.count;
  }
  geometry.setIndex(indices);
  const mats=r.materials.map(id=>{
   const m=spec.materials.find(m=>m.id===id);
   const mat=materialFactory?materialFactory({THREE,native:m,renderer:r,textures,spec}):previewMaterial(m,r);
   materials.set(mat.uuid,mat);return mat;
  });
  const object=new THREE.Mesh(geometry,mats);object.name=spec.nodes.find(n=>n.id===r.nodeId).name;
  object.matrixAutoUpdate=false;object.matrix.fromArray(r.geometryWorldMatrix);object.visible=r.authoredVisible;
  object.userData={nativeNodeId:r.nodeId,nativeRendererId:r.id,staticBatched:r.staticBatched};
  root.add(object);draws.push(object);
 }
 root.updateMatrixWorld(true);
 const cameraRecords=new Map(spec.cameraRig.map(o=>[o.id,o]));
 const arc=spec.cameraRig.find(o=>o.script==='EnvironmentArcCameraController').data;
 if(arcYawOffset<arc._minYaw||arcYawOffset>arc._maxYaw)throw new RangeError('Review arc offset exceeds native clamp');
 const cameraSource=spec.cameraRig.find(o=>o.type==='Camera');
 const trs=spec.cameraRig.filter(o=>o.type==='Transform');
 const cameraTRS=trs.find(o=>o.data.m_GameObject.m_PathID===cameraSource.data.m_GameObject.m_PathID);
 function nativeWorld(t){
  const d=t.data;const p=d.m_LocalPosition,q=d.m_LocalRotation,s=d.m_LocalScale;
  const rotation=new THREE.Quaternion(q.x,q.y,q.z,q.w);
  if(t.id===arc._rotationRoot.m_PathID)rotation.multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,1,0),THREE.MathUtils.degToRad(arcYawOffset)));
  const matrix=new THREE.Matrix4().compose(new THREE.Vector3(p.x,p.y,p.z),rotation,new THREE.Vector3(s.x,s.y,s.z));
  const parent=cameraRecords.get(d.m_Father.m_PathID);return parent?nativeWorld(parent).multiply(matrix):matrix;
 }
 const C=new THREE.Matrix4().makeScale(1,1,-1);const pose=C.clone().multiply(nativeWorld(cameraTRS)).multiply(C);
 const camera=new THREE.PerspectiveCamera(cameraSource.data['field of view'],1,cameraSource.data['near clip plane'],cameraSource.data['far clip plane']);
 pose.decompose(camera.position,camera.quaternion,camera.scale);camera.updateMatrixWorld(true);
 camera.userData={source:spec.cameraSource,arcYawOffset,exactRuntimePoseVerified:false};
 return {root,camera,spec,markers:spec.markers,draws,
  dispose(){for(const d of draws)d.geometry.dispose();for(const m of materials.values())m.dispose();for(const t of textures.values())t.dispose();for(const g of geometries.values())g.dispose();root.removeFromParent();}};
}
