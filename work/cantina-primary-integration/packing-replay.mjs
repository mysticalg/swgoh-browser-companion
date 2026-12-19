// CPU-only replay of actual source-floor geometry and actual admitted idle
// envelopes. No renderer, model reload, account input or game requests.
import fs from 'node:fs/promises';import {createHash} from 'node:crypto';import assert from 'node:assert/strict';import * as THREE from 'three';
import {createModernPlacementEvidence} from '../../modern-cantina-placement.js';
import {nativeSourcePackingPriority} from '../../cantina-confirmed-population.js';
const filename=process.argv[2]||'work/cantina-relationships-qa/packing-input.json',bytes=await fs.readFile(filename),input=JSON.parse(bytes),catalogue=JSON.parse(await fs.readFile('assets/roster-room-source-evidence/catalogue.json'));
assert.equal(input.rows.length,32);assert(input.markers&&input.geometry?.floors?.length);
const root=new THREE.Group(),material=new THREE.MeshBasicMaterial();
for(const floor of input.geometry.floors){const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.BufferAttribute(new Float64Array(floor.triangles.flatMap(t=>t.flatMap(p=>[p.x,floor.y,p.z]))),3));const mesh=new THREE.Mesh(geometry,material);mesh.name='Original floor '+floor.id;mesh.userData.nativeNodeId=floor.id;root.add(mesh);}
for(const [index,box] of input.geometry.obstacles.entries()){const geometry=new THREE.BufferGeometry(),vertices=[];for(const x of [box.minX,box.maxX])for(const y of [box.minY,box.maxY])for(const z of [box.minZ,box.maxZ])vertices.push(x,y,z);geometry.setAttribute('position',new THREE.BufferAttribute(new Float64Array(vertices),3));const mesh=new THREE.Mesh(geometry,material);mesh.name='wall original collider '+index;root.add(mesh);}
const room={root,getMarkers:()=>input.markers},placement=createModernPlacementEvidence(room),source={coverage:()=>input.rows.map(r=>({definition:r.definition,modelKey:r.sourceContract.modelKey})),sourceReceipt:record=>catalogue.models[record.modelKey]};
const priority=row=>nativeSourcePackingPriority(source,row),cycles=[];
for(const seed of [0,1,2]){placement.reset();const rows=[...input.rows].sort((a,b)=>Number(b.mobile)-Number(a.mobile)||priority(b)-priority(a));let placed=0;const missing=[];
 for(let index=0;index<rows.length;index++){const row=rows[index],args={radius:row.sourceRadius,height:row.sourceHeight,index:index+seed*37,footprint:row.footprint};const spot=row.mobile&&placement.choose({...args,travel:true})||placement.choose(args);if(spot)placed++;else missing.push(row.definition);}
 cycles.push({seed,chosenActors:rows.length,placed,missing});assert.equal(placed,32,'Same chosen cohort must fit source floor for seed '+seed+': '+missing.join(','));
}
const result={schema:1,inputSha256:createHash('sha256').update(bytes).digest('hex'),buildIndexSha256:input.buildIndexSha256,actors:32,cycles,qualification:'Three deterministic placement phases of the SAME actual source-idle cohort and native room triangles/obstacle boxes; no reroll, model/body/weapon shrinking or GPU/model reconstruction. Not proof of every possible future roster combination.'};
await fs.writeFile('work/cantina-primary-integration/packing-report.json',JSON.stringify(result,null,2));console.log(JSON.stringify(result));root.traverse(n=>n.geometry?.dispose());material.dispose();
