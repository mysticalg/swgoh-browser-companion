import {createNativeMaterial} from './materials.mjs';
import {layoutOwnedShips} from './projection.mjs';

const sha=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');
const abort=()=>new DOMException('Hangar load cancelled','AbortError');
export function readGlb(bytes){
 const d=new DataView(bytes);if(d.getUint32(0,true)!==0x46546c67||d.getUint32(4,true)!==2||d.getUint32(8,true)!==bytes.byteLength)throw Error('Invalid original GLB');
 const n=d.getUint32(12,true),doc=JSON.parse(new TextDecoder().decode(new Uint8Array(bytes,20,n)));return {doc,bytes,bin:28+n};
}

/** Cache owns only objects it creates. Views borrow leases; no shared renderer,
 * parent material, texture or context is disposed. Explicit cache.destroy() is
 * rejected while any view/load holds a lease. No polling, storage or mixers. */
export function createHangarCache({THREE:T,resolveAsset,fetch:fetcher,decodeImage=async(bytes,maxSize)=>{
 const source=await createImageBitmap(new Blob([bytes]),{imageOrientation:'flipY',premultiplyAlpha:'none',colorSpaceConversion:'none'});
 if(!maxSize||Math.max(source.width,source.height)<=maxSize)return source;
 const scale=maxSize/Math.max(source.width,source.height),small=await createImageBitmap(source,{resizeWidth:Math.max(1,Math.round(source.width*scale)),resizeHeight:Math.max(1,Math.round(source.height*scale)),resizeQuality:'high'});source.close();return small;
},overviewTextureSize=512,lighting}={}){
 if(!T||!resolveAsset||!fetcher)throw Error('THREE, private asset resolver and GET fetch required');
 const entries=new Map(),textures=new Map();let destroyed=false,loads=0;
 async function bytes(file,hash){if(destroyed)throw Error('Cache destroyed');const url=resolveAsset(file);const response=await fetcher(url,{method:'GET',credentials:'omit',cache:'force-cache'});if(!response.ok)throw Error('Asset unavailable '+file);const b=await response.arrayBuffer();if(await sha(b)!==hash)throw Error('Source content drift '+file);return b;}
 async function tex(meta,detail){const key=meta.pngSha256+':'+detail;let p=textures.get(key);if(!p){p=(async()=>{const b=await bytes(meta.file,meta.pngSha256),image=await decodeImage(b,detail==='original'?0:overviewTextureSize),texture=new T.Texture(image);texture.flipY=false;texture.colorSpace=T.NoColorSpace;texture.magFilter=meta.settings.m_FilterMode===0?T.NearestFilter:T.LinearFilter;texture.minFilter=texture.magFilter;texture.generateMipmaps=false;texture.wrapS=({0:T.RepeatWrapping,1:T.ClampToEdgeWrapping,2:T.MirroredRepeatWrapping})[meta.settings.m_WrapU]??T.ClampToEdgeWrapping;texture.wrapT=({0:T.RepeatWrapping,1:T.ClampToEdgeWrapping,2:T.MirroredRepeatWrapping})[meta.settings.m_WrapV]??T.ClampToEdgeWrapping;texture.needsUpdate=true;return texture;})();textures.set(key,p);p.catch(()=>textures.delete(key));}return p;}
 async function build(record,detail){const raw=await bytes(record.file,record.sha256),{doc,bin}=readGlb(raw),source=doc.asset?.extras;
  if(source?.sourceBundle!==record.bundle||(source.sourceBundleSha256||source.bundleSha256)!==record.bundleSha256||(record.prefab&&source.nativePrefab!==record.prefab))throw Error('Original prefab/source substitution');
  const group=new T.Group(),geometries=new Set(),materials=new Set(),omitted=[];
  const accessor=id=>{const a=doc.accessors[id],v=doc.bufferViews[a.bufferView],Ctor=({5126:Float32Array,5125:Uint32Array,5123:Uint16Array,5121:Uint8Array})[a.componentType],width=({SCALAR:1,VEC2:2,VEC3:3,VEC4:4})[a.type];if(!Ctor||!width||v.byteStride)throw Error('Unsupported source accessor');return new T.BufferAttribute(new Ctor(raw,bin+(v.byteOffset||0)+(a.byteOffset||0),a.count*width),width,a.normalized||false);};
  const nodes=doc.nodes.map(()=>new T.Group());
  try{for(let i=0;i<doc.nodes.length;i++){const node=doc.nodes[i],root=nodes[i];root.name=node.name||'';root.userData=node.extras||{};if(node.matrix){root.matrix.fromArray(node.matrix);root.matrixAutoUpdate=false;}else{if(node.translation)root.position.fromArray(node.translation);if(node.rotation)root.quaternion.fromArray(node.rotation);if(node.scale)root.scale.fromArray(node.scale);}
   if(node.mesh!==undefined)for(const p of doc.meshes[node.mesh].primitives){const native=doc.materials[p.material]?.extras?.nativeMaterial;if(!native)throw Error('Missing native material receipt');const geometry=new T.BufferGeometry();geometries.add(geometry);for(const [name,id] of Object.entries(p.attributes)){const attribute=({POSITION:'position',NORMAL:'normal',TEXCOORD_0:'uv',TEXCOORD_1:'uv1',COLOR_0:'sourceColor'})[name];if(attribute)geometry.setAttribute(attribute,accessor(id));}geometry.setIndex(accessor(p.indices));const material=await createNativeMaterial({THREE:T,native,glb:doc,texture:m=>tex(m,detail),lightmap:node.extras?.nativeLightmap,lighting,hasVertexColor:!!geometry.getAttribute('sourceColor')});
    if(!material){omitted.push({node:root.name,shader:native.shader,reason:native.shader.includes('Additive')?'original COLOR input absent; no invented default':'unsupported native program/binding'});geometry.dispose();geometries.delete(geometry);continue;}
    materials.add(material);const mesh=new T.Mesh(geometry,material);mesh.name=root.name;root.add(mesh);
   }
   for(const child of node.children||[])root.add(nodes[child]);}
   for(const id of doc.scenes[doc.scene||0].nodes)group.add(nodes[id]);group.updateMatrixWorld(true);return {group,geometries,materials,omitted,record,detail};
  }catch(e){for(const g of geometries)g.dispose();for(const m of materials)m.dispose();throw e;}
 }
 async function acquire(record,{signal,detail='overview'}={}){if(destroyed)throw Error('Cache destroyed');if(signal?.aborted)throw abort();const key=record.sha256+':'+detail;let e=entries.get(key);if(!e){e={refs:0,promise:null};entries.set(key,e);loads++;e.promise=build(record,detail).finally(()=>loads--);e.promise.catch(()=>entries.delete(key));}e.refs++;
  try{const resource=await e.promise;if(['prefab','bundle','bundleSha256','file'].some(k=>resource.record[k]!==record[k]))throw Error('Cached source identity drift');if(signal?.aborted)throw abort();let released=false;return {object:resource.group.clone(true),omitted:resource.omitted,release(){if(!released){released=true;e.refs--;}}};}catch(error){e.refs--;throw error;}
 }
 return {acquire,stats:()=>({entries:entries.size,textures:textures.size,leases:[...entries.values()].reduce((s,e)=>s+e.refs,0),loads}),async destroy(){if(loads||[...entries.values()].some(e=>e.refs))throw Error('Release views and finish loads before destroying shared cache');destroyed=true;for(const e of entries.values()){const r=await e.promise;for(const g of r.geometries)g.dispose();for(const m of r.materials)m.dispose();}for(const p of textures.values()){const t=await p;t.dispose();t.image?.close?.();}entries.clear();textures.clear();}};
}

/** Optional geometry-based display reservation for this exact original room.
 * Rays must hit source floor (Y near expected authored floor); tall architecture
 * rejects the cell. This is APP exhibition placement, not native docking/nav. */
export function createSourceBayPredicate(T,room,{floorY=0,tolerance=.15}={}){
 const ray=new T.Raycaster(),down=new T.Vector3(0,-1,0);room.updateMatrixWorld(true);
 return ({rect,height,clearance})=>{for(const x of [rect.minX,(rect.minX+rect.maxX)/2,rect.maxX])for(const z of [rect.minZ,(rect.minZ+rect.maxZ)/2,rect.maxZ]){ray.set(new T.Vector3(x,floorY+height+clearance+1,z),down);const hits=ray.intersectObject(room,true).filter(h=>h.face&&Math.abs(h.face.normal.clone().transformDirection(h.object.matrixWorld).y)>.5);if(!hits.length||Math.abs(hits[0].point.y-floorY)>tolerance)return false;}return true;};
}

export function createShipHangarView({THREE:T,catalogue,cache,parent,layoutOptions={},onStatus=()=>{}}){
 if(!catalogue?.models||!cache||!parent)throw Error('Pinned catalogue/cache/parent required');const root=new T.Group(),fleet=new T.Group(),jobs=new Set();root.name='original-imperial-fleet-exhibition';root.add(fleet);parent.add(root);let generation=0,disposed=false,privateMode=false,roomLease=null,leases=[],projection=null,layout=null,zone='hangar';
 const release=()=>{for(const l of leases)l.release();leases=[];fleet.clear();};
 const visibility=()=>{if(roomLease)roomLease.object.visible=zone==='hangar';for(const child of fleet.children)child.visible=zone==='fleet'||child.userData.zone===zone;};
 async function show(next,{signal,detailDefinition=null}={}){if(disposed)throw Error('View disposed');if(privateMode){onStatus({state:'private'});return;}const token=++generation;release();projection=next;layout=null;if(!next?.ready){onStatus({state:'unavailable',reason:next?.reason});return;}if(next.sourceConfirmed!==true||next.ships.some(s=>s.available&&s.modelSha256!==catalogue.models[s.prefab]?.sha256))throw Error('Confirmed projection/model identity required');const staged=[];
  try{if(!roomLease){const l=await cache.acquire(catalogue.room,{signal});if(token!==generation||disposed){l.release();return;}roomLease=l;root.add(l.object);}
   const accept=layoutOptions.accept||createSourceBayPredicate(T,roomLease.object,layoutOptions);layout=layoutOwnedShips(next,catalogue,{...layoutOptions,accept});
   for(const place of layout.placements){if(signal?.aborted)throw abort();const model=catalogue.models[place.prefab];const l=await cache.acquire(model,{signal,detail:place.definition===detailDefinition?'original':'overview'});staged.push(l);if(token!==generation||disposed)throw abort();l.object.position.fromArray(place.position);l.object.userData={...l.object.userData,...place};fleet.add(l.object);}
   if(token!==generation||disposed)throw abort();leases=staged;visibility();onStatus({state:'ready',uniqueShips:next.uniqueShips,ownerships:next.ownerships,displayed:leases.length,layout,omitted:leases.flatMap(l=>l.omitted)});
  }catch(error){for(const l of staged){fleet.remove(l.object);l.release();}if(token===generation){fleet.clear();onStatus({state:error.name==='AbortError'?'cancelled':'error',reason:error.message});}if(error.name!=='AbortError')throw error;}
 }
 return {root,setProjection(next,options){const job=show(next,options);jobs.add(job);job.then(()=>jobs.delete(job),()=>jobs.delete(job));return job;},setZone(value){if(!['hangar','outer-preview','fleet'].includes(value))throw Error('Unknown zone');zone=value;visibility();},async inspect(definition,options={}){if(!projection?.ships.some(s=>s.definition===definition&&s.available))throw Error('Not in owned projection');await this.setProjection(projection,{...options,detailDefinition:definition});if(!layout)return;const place=layout.placements.find(p=>p.definition===definition);this.setZone(place.zone);for(const child of fleet.children)child.visible=child.userData.definition===definition;},frame(camera,{definition,padding=1.1}={}){root.updateMatrixWorld(true);const box=new T.Box3();for(const child of fleet.children)if(definition?child.userData.definition===definition:child.visible)box.expandByObject(child);if(box.isEmpty())return null;const sphere=box.getBoundingSphere(new T.Sphere()),distance=sphere.radius*padding/Math.sin(camera.fov*Math.PI/360);camera.position.copy(sphere.center).add(new T.Vector3(1,.65,1).normalize().multiplyScalar(distance));camera.near=Math.max(.01,distance/2000);camera.far=distance*8+sphere.radius;camera.lookAt(sphere.center);camera.updateProjectionMatrix();return {min:box.min.toArray(),max:box.max.toArray(),target:sphere.center.toArray(),radius:sphere.radius};},setPrivacy(hidden){privateMode=!!hidden;root.visible=!hidden;if(hidden){generation++;release();projection=null;layout=null;}},cancel(){generation++;release();},async settled(){await Promise.allSettled([...jobs]);},dispose(){if(disposed)return;disposed=true;generation++;release();roomLease?.release();roomLease=null;root.removeFromParent();root.clear();},get layout(){return layout;}};
}

/** Parent injects its existing orbit/input implementation; no second loop. */
export function attachHangarControls({createControls,camera,element,target=[0,0,0]}){const controls=createControls(camera,element);controls.target.fromArray(target);controls.enableDamping=false;controls.update();let disposed=false;return {update(){if(!disposed)controls.update();},setEnabled(value){if(!disposed)controls.enabled=!!value;},dispose(){if(!disposed){disposed=true;controls.dispose();}}};}
