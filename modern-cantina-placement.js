import * as THREE from 'three';
import {createCantinaFloor} from './cantina-floor.js';
import {createCantinaNavigation} from './cantina-navigation.js';
import {sweptActorClear} from './cantina-wander.js';
import {sourceFootprint,boxPolygon,circlePolygon,convexHull,polygonsSeparated,polygonCoveredByTriangles,polygonTriangleIntersection,polygonArea,expandSourcePolygon} from './modern-source-footprint.js';

const floorIds=new Set(['912','757','1688']);
const physical=/table|bar(?!.*floor)|counter|stool|wall|door|crate|rail|step/i;
const nonphysical=/floor|projector|hologram|holo_.*(?:mesh|image)|icon|surface|light|shadow|fx_|vfx_|particle/i;
const visible=node=>{for(let p=node;p;p=p.parent)if(!p.visible)return false;return true;};
const intersects=(a,b,pad=0)=>a.minX-pad<b.maxX&&a.maxX+pad>b.minX&&a.minZ-pad<b.maxZ&&a.maxZ+pad>b.minZ;
export const modernCircleBoxClear=(p,r,b)=>Math.hypot(Math.max(b.minX-p.x,0,p.x-b.maxX),Math.max(b.minZ-p.z,0,p.z-b.maxZ))>r;
export function modernSegmentBoxClear(a,b,r,box){const x=(box.minX+box.maxX)/2,z=(box.minZ+box.maxZ)/2;return sweptActorClear({...a,presentationScale:1},b,{x,z,presentationScale:1,fixedFootprint:{minX:box.minX-x,maxX:box.maxX-x,minZ:box.minZ-z,maxZ:box.maxZ-z,yaw:0}},r+.03);}
export const MODERN_ACTOR_ZONE=Object.freeze({minX:-9,maxX:6.5,minZ:-10.5,maxZ:12.5});
function selectedBounds(mesh){
 const bounds=new THREE.Box3(),projected=[],v=new THREE.Vector3(),index=mesh.geometry.index,position=mesh.geometry.attributes.position;
 mesh.skeleton?.update();for(let i=0;i<(index?.count||position.count);i++){const n=index?index.getX(i):i;if(mesh.isSkinnedMesh)mesh.getVertexPosition(n,v);else v.fromBufferAttribute(position,n);bounds.expandByPoint(v.applyMatrix4(mesh.matrixWorld));if(!mesh.isSkinnedMesh)projected.push({x:v.x,z:v.z});}if(projected.length)bounds.sourcePolygon=convexHull(projected);return bounds;
}

/** Native room units and its one existing Z reflection only. These are local
 * standing placements, not a recovered NavMesh, entrance or arrival route. */
export function createModernPlacementEvidence(room){
 if(!room?.root?.isObject3D||room.root.scale.distanceTo(new THREE.Vector3(1,1,1))>1e-9)throw TypeError('Original scale-one Modern room required');
 room.root.updateMatrixWorld(true);const floors=[],obstacles=[],overviewBounds=new THREE.Box3(),v=new THREE.Vector3();
 room.root.traverse(mesh=>{
  if(!mesh.isMesh||!visible(mesh))return;
  // Original static batches share one full attribute buffer across selected
  // submeshes. Box3.setFromObject includes unused batch vertices: bounds must
  // follow this exact draw's referenced indices, not the entire room buffer.
  const box=selectedBounds(mesh);if(box.isEmpty())return;
  if(floorIds.has(mesh.userData.nativeNodeId)){
   const position=mesh.geometry.attributes.position,index=mesh.geometry.index,triangles=[];
   for(let i=0;i<(index?.count||position.count);i+=3){const t=[];for(let j=0;j<3;j++){v.fromBufferAttribute(position,index?index.getX(i+j):i+j).applyMatrix4(mesh.matrixWorld);t.push(v.toArray());}if(t.every(p=>Math.abs(p[1]-box.max.y)<.035))triangles.push(t);}
   const floor=createCantinaFloor(triangles,{cellSize:1,heightTolerance:.035});if(floor.triangles)floors.push({id:mesh.userData.nativeNodeId,name:mesh.name,floor,y:floor.floorY,bounds:box.clone(),triangles:triangles.map(t=>t.map(([x,,z])=>({x,z})))});return;
  }
  if(mesh.isSkinnedMesh||physical.test(mesh.name)&&!nonphysical.test(mesh.name))obstacles.push({name:mesh.name,nodeId:mesh.userData.nativeNodeId,minX:box.min.x,maxX:box.max.x,minZ:box.min.z,maxZ:box.max.z,minY:box.min.y,maxY:box.max.y,polygon:box.sourcePolygon?.length>=3?box.sourcePolygon:null});
  if(mesh.isSkinnedMesh||/table|counter/i.test(mesh.name)&&!nonphysical.test(mesh.name))overviewBounds.union(box);
 });
 if(!floors.some(f=>f.id==='912'))throw Error('Native Modern main-floor triangles unavailable');
 const markers=room.getMarkers(),C=new THREE.Matrix4().fromArray(markers.nativeToRoomMatrix),focus=markers.markers.find(m=>m.nodeId===markers.centralBoardNodeId),target=focus?new THREE.Vector3().setFromMatrixPosition(new THREE.Matrix4().fromArray(focus.worldMatrix)).applyMatrix4(C):null;
 if(!target)throw Error('Native Modern table marker unavailable');
 const placed=[],audits=[];let reservationEpoch=0;
 const highest=point=>floors.filter(f=>f.floor.contains(point,0)).sort((a,b)=>b.y-a.y)[0];
 function sourceSweepClear(poly,{y,height,padding=0,sourceFloor='912'}={}){
  const floor=floors.find(f=>f.id===sourceFloor&&Math.abs(f.y-y)<.035);if(!floor)return false;
  const region={minX:Math.min(...poly.map(p=>p.x)),maxX:Math.max(...poly.map(p=>p.x)),minZ:Math.min(...poly.map(p=>p.z)),maxZ:Math.max(...poly.map(p=>p.z))};
  if(obstacles.some(o=>o.maxY>y+.08&&o.minY<y+height&&intersects(region,o,padding+.05)&&!polygonsSeparated(poly,o.polygon||boxPolygon(o),padding+.05)))return false;
  const padded=expandSourcePolygon(poly,padding+.02);if(!polygonCoveredByTriangles(padded,floor.triangles))return false;
  if(floors.some(f=>f.y>y+.035&&region.maxX+padding>=f.bounds.min.x&&region.minX-padding<=f.bounds.max.x&&region.maxZ+padding>=f.bounds.min.z&&region.minZ-padding<=f.bounds.max.z&&f.triangles.some(t=>polygonTriangleIntersection(padded,t).length>=3&&polygonArea(polygonTriangleIntersection(padded,t))>1e-7)))return false;
  return true;
 }
 function chooseSource({footprint,radius,height,index,travel}){
  const barMarker=markers.markers.find(m=>m.name==='home_bar_floor_01');
  const bar=barMarker?new THREE.Vector3().setFromMatrixPosition(new THREE.Matrix4().fromArray(barMarker.worldMatrix)).applyMatrix4(C):null;
  const audit={radius,height,index,travel,shape:'complete source envelope rectangle',rejected:0,chosen:null};audits.push(audit);if(audits.length>24)audits.shift();let best=null,score=-Infinity;
  const existingClear=poly=>placed.every(other=>polygonsSeparated(poly,other.reservedPolygon||(other.footprint?sourceFootprint(other):circlePolygon(other)),.1));
  candidates:for(let i=0;i<768;i++){const n=i+index*43+1,p=bar&&i<384?{x:bar.x+1.1+6.8*((n*.618033988749895)%1),z:bar.z-5.6+11.2*((n*.414213562373095)%1)}:{x:MODERN_ACTOR_ZONE.minX+(MODERN_ACTOR_ZONE.maxX-MODERN_ACTOR_ZONE.minX)*((n*.618033988749895)%1),z:MODERN_ACTOR_ZONE.minZ+(MODERN_ACTOR_ZONE.maxZ-MODERN_ACTOR_ZONE.minZ)*((n*.414213562373095)%1)},floor=highest(p);if(!floor||travel&&floor.id!=='912')continue;
   const preferred=Math.atan2(p.x-target.x,p.z-target.z);for(const offset of [0,Math.PI/2,-Math.PI/2,Math.PI]){const pose={...p,y:floor.y,height,yaw:preferred+offset,footprint,sourceFloor:floor.id},poly=sourceFootprint(pose);if(!sourceSweepClear(poly,pose)||!existingClear(poly)){audit.rejected++;continue;}
    let reservedPolygon=null,routeTarget=null;
    if(travel){const startCircle=circlePolygon({...pose,radius});if(!sourceSweepClear(startCircle,pose)||!existingClear(startCircle))continue;
     for(const distance of [3,2,1.5]){for(let heading=0;heading<8;heading++){const a=preferred+heading*Math.PI/4,end={x:p.x+Math.sin(a)*distance,z:p.z+Math.cos(a)*distance},corridor=convexHull([...startCircle,...circlePolygon({...end,radius})]);if(sourceSweepClear(corridor,pose)&&existingClear(corridor)){reservedPolygon=corridor;routeTarget=end;break;}}if(routeTarget)break;}
     if(!routeTarget)continue;
    }
    const separation=placed.length?Math.min(...placed.map(o=>Math.hypot(p.x-o.x,p.z-o.z))):3,s=Math.min(separation,2.2)-(bar ? .55*Math.hypot(p.x-bar.x-2.8,p.z-bar.z):0)+(routeTarget?Math.hypot(routeTarget.x-p.x,routeTarget.z-p.z)*.2:0);if(s>score){score=s;best={...pose,radius,reservedPolygon,routeTarget,source:'Complete original source idle/run/bridge envelope; authored local route'};if(travel)break candidates;}}
  }
  if(best){placed.push(best);audit.chosen={x:best.x,y:best.y,z:best.z,yaw:best.yaw,floor:best.sourceFloor};}return best;
 }
 function support(point,radius){const center=highest(point);if(!center||!center.floor.contains(point,radius))return null;for(let i=0;i<8;i++){const a=i*Math.PI/4,p=highest({x:point.x+Math.cos(a)*radius,z:point.z+Math.sin(a)*radius});if(!p||Math.abs(p.y-center.y)>.035)return null;}return center;}
 const groundY=floors.find(f=>f.id==='912').y,walkFloors=floors.filter(f=>f.y>=groundY-.035&&f.y-groundY<=.35).sort((a,b)=>Number(b.id==='912')-Number(a.id==='912')),walkTriangles=walkFloors.flatMap(f=>f.triangles);
 function bodyFloor(p){const f=highest(p);return f&&f.y>=groundY-.035&&f.y-groundY<=.35?{id:f.id,y:f.y}:null;}
 function bodySweepClear(poly,{height,padding=0,from,to,bodyRadius=.35}={}){const region={minX:Math.min(...poly.map(p=>p.x)),maxX:Math.max(...poly.map(p=>p.x)),minZ:Math.min(...poly.map(p=>p.z)),maxZ:Math.max(...poly.map(p=>p.z))};if(obstacles.some(o=>o.maxY>groundY+.08&&o.minY<groundY+.35+height&&intersects(region,o,padding+.04)&&!polygonsSeparated(poly,o.polygon||boxPolygon(o),padding+.04)))return false;if(from&&to){const steps=Math.max(1,Math.ceil(Math.hypot(to.x-from.x,to.z-from.z)/.2));for(let i=0;i<=steps;i++){const p={x:from.x+(to.x-from.x)*i/steps,z:from.z+(to.z-from.z)*i/steps};if(!bodyFloor(p)||![0,1,2,3,4,5,6,7].every(j=>bodyFloor({x:p.x+Math.cos(j*Math.PI/4)*bodyRadius,z:p.z+Math.sin(j*Math.PI/4)*bodyRadius})))return false;}return true;}return poly.every(bodyFloor);}
 const navigationCache=new Map();function navigationForHeight(height){if(navigationCache.has(height))return navigationCache.get(height);const bounds={minX:Math.min(...walkFloors.map(f=>f.bounds.min.x)),maxX:Math.max(...walkFloors.map(f=>f.bounds.max.x)),minZ:Math.min(...walkFloors.map(f=>f.bounds.min.z)),maxZ:Math.max(...walkFloors.map(f=>f.bounds.max.z))},solid=obstacles.filter(o=>o.maxY>groundY+.08&&o.minY<groundY+.35+height),nav=createCantinaNavigation({floorRegions:[bounds],obstacles:[],floorContains:(p,r)=>Boolean(bodyFloor(p))&&[0,1,2,3,4,5,6,7].every(i=>Boolean(bodyFloor({x:p.x+Math.cos(i*Math.PI/4)*r,z:p.z+Math.sin(i*Math.PI/4)*r})))&&solid.every(o=>modernCircleBoxClear(p,r+.04,o)||polygonsSeparated(circlePolygon({...p,radius:r}),o.polygon||boxPolygon(o),.04)),padding:0,cellSize:.7,maxNodes:4096});navigationCache.set(height,nav);return nav;}

 function choose({radius,height=2,index=0,travel=false,footprint=null}={}){
  if(!Number.isFinite(radius)||radius<=0||!Number.isFinite(height)||height<=0)return null;
  if(footprint)return chooseSource({radius,height,index,travel,footprint});
  const audit={radius,height,index,travel,floorRejected:0,navigationRejected:0,propRejected:0,actorRejected:0,blockers:{},chosen:null};audits.push(audit);if(audits.length>24)audits.shift();
  const candidates=[];
  // Side regions of the actual camera-facing table/bar area. They are bounded
  // authored presentation choices; every candidate still needs source floor.
  for(let i=0;i<768;i++){const n=i+index*43+1;candidates.push({x:MODERN_ACTOR_ZONE.minX+(MODERN_ACTOR_ZONE.maxX-MODERN_ACTOR_ZONE.minX)*((n*.618033988749895)%1),z:MODERN_ACTOR_ZONE.minZ+(MODERN_ACTOR_ZONE.maxZ-MODERN_ACTOR_ZONE.minZ)*((n*.414213562373095)%1)});}
  let best=null,score=-Infinity;
  for(const p of candidates){const floor=support(p,radius+.06);if(!floor){audit.floorRejected++;continue;}if(travel&&(floor.id!=='912'||!navigationForHeight(height).isWalkable(p,radius))){audit.navigationRejected++;continue;}const box={minX:p.x-radius,maxX:p.x+radius,minZ:p.z-radius,maxZ:p.z+radius};
   const blocker=obstacles.find(o=>o.maxY>floor.y+.08&&o.minY<floor.y+height&&!modernCircleBoxClear(p,radius+.08,o));if(blocker){audit.propRejected++;audit.blockers[blocker.name]=(audit.blockers[blocker.name]||0)+1;continue;}
   if(placed.some(o=>o.reservedPolygon?!polygonsSeparated(circlePolygon({...p,radius}),o.reservedPolygon,.15):Math.hypot(p.x-o.x,p.z-o.z)<radius+o.radius+.15)){audit.actorRejected++;continue;}
   const separation=placed.length?Math.min(...placed.map(o=>Math.hypot(p.x-o.x,p.z-o.z))):3,near=Math.hypot(p.x-target.x,p.z-target.z),candidateScore=Math.min(separation,4)-Math.max(0,near-6)*.5;
   if(candidateScore>score){score=candidateScore;best={...p,y:floor.y,sourceFloor:floor.id,radius,height,yaw:Math.atan2(p.x-target.x,p.z-target.z),source:'local placement on native floor; authored navigation, no native arrival/NavMesh claim'};}
  }
  if(best){placed.push(best);audit.chosen={x:best.x,y:best.y,z:best.z,floor:best.sourceFloor};}return best;
 }
 function reserveSourceActors(poses){
  if(!Array.isArray(poses)||!poses.length||poses.length>4||poses.some(p=>!p||!['x','y','z','yaw','height','radius'].every(k=>Number.isFinite(p[k]))||p.height<=0||p.radius<=0||!p.footprint||!['minX','maxX','minZ','maxZ'].every(k=>Number.isFinite(p.footprint[k]))||p.footprint.minX>=p.footprint.maxX||p.footprint.minZ>=p.footprint.maxZ||typeof p.sourceFloor!=='string'))return null;
  const rows=poses.map(p=>({...p,footprint:{...p.footprint},source:'Reserved complete original role/own-pose body and weapons'})),epoch=reservationEpoch;let released=false;
  const shape=p=>p.reservedPolygon||(p.footprint?sourceFootprint(p):circlePolygon(p));
  function safe(){return !released&&reservationEpoch===epoch&&rows.every((p,i)=>sourceSweepClear(shape(p),p)&&placed.filter(o=>!rows.includes(o)).every(o=>polygonsSeparated(shape(p),shape(o),.1))&&rows.every((o,j)=>i===j||polygonsSeparated(shape(p),shape(o),.1)));}
  if(!safe())return null;placed.push(...rows);
  return {fullFootprintReserved:true,poses:rows,valid:safe,release(){if(released)return;released=true;for(const row of rows){const i=placed.indexOf(row);if(i>=0)placed.splice(i,1);}}};
 }
 return {choose,sourceSweepClear,bodySweepClear,bodyFloor,reserveSourceActors,navigationForHeight,sourceGeometry:()=>({floors:floors.map(f=>({id:f.id,y:f.y,triangles:structuredClone(f.triangles)})),obstacles:structuredClone(obstacles)}),reset(){reservationEpoch++;placed.length=0;},floors:floors.map(f=>({id:f.id,y:f.y,triangles:f.floor.triangles})),obstacles,markers,
  overviewBounds,diagnostics:()=>({coordinateBasis:'Modern native world units; unchanged scale-one root and one source Z reflection',floors:floors.map(f=>({id:f.id,y:f.y,triangles:f.floor.triangles})),obstacles:obstacles.length,placements:placed.map(p=>({...p})),choices:audits.map(a=>({...a})),navigation:'authored collision-safe routes on original main-floor triangles; no recovered NavMesh or step transitions',entry:markers.entry})};
}

/** Explicit local review overview from actual room/actor bounds. This does not
 * identify the game's current Cinemachine state or change room/model scales. */
export function fitModernOverview(camera,bounds,{quaternion=camera.quaternion,padding=1.12}={}){
 if(!bounds?.isBox3||bounds.isEmpty()||!(camera.aspect>0))throw TypeError('Actual relevant source content bounds required');
 camera.quaternion.copy(quaternion);const center=bounds.getCenter(new THREE.Vector3()),inverse=quaternion.clone().invert(),tan=Math.tan(THREE.MathUtils.degToRad(camera.fov/2)),horizontal=tan*camera.aspect*.75;let distance=0;
 for(const x of [bounds.min.x,bounds.max.x])for(const y of [bounds.min.y,bounds.max.y])for(const z of [bounds.min.z,bounds.max.z]){const p=new THREE.Vector3(x,y,z).sub(center).applyQuaternion(inverse);distance=Math.max(distance,p.z+Math.abs(p.x)/horizontal,p.z+Math.abs(p.y)/(tan*.88));}
 const forward=new THREE.Vector3(0,0,-1).applyQuaternion(quaternion);camera.position.copy(center).addScaledVector(forward,-(distance*padding+.2));camera.updateProjectionMatrix();camera.updateMatrixWorld(true);return center;
}
