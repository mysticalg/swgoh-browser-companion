import fs from 'node:fs';
import * as T from 'three';
import {readRig} from './owned-pose-rig.mjs';
import {prepareRoom,makeRoomPlanner,phaseBounds} from '../work/cantina-activation-arrivals/room-proof.mjs';
const rig=readRig(fs.readFileSync('assets/cantina/cantina.glb')),parts=new Map();
rig.vertices((v,p,i)=>{if(!parts.has(p))parts.set(p,[]);parts.get(p)[i]=v.clone();});
const root=new T.Group();
for(const [part,vertices] of parts){
 const geometry=new T.BufferGeometry();
 geometry.setAttribute('position',new T.Float32BufferAttribute(vertices.flatMap(v=>v.toArray()),3));
 geometry.setIndex([...part.indices]);
 const mesh=new T.Mesh(geometry,new T.MeshBasicMaterial());mesh.name=part.node.name;root.add(mesh);
}
const donor=JSON.parse(fs.readFileSync('assets/cantina/mandalorian-relaxed-walk/donor.json'));
const normalization=JSON.parse(fs.readFileSync('assets/roster-room-source-evidence/catalogue.json')).models.mandalorian.exporterNormalizationScale;
const outer=Math.hypot(...donor.sourceActorRootWorld.slice(0,3))*.72/normalization;
const data=JSON.parse(fs.readFileSync('work/cantina-activation-arrivals/motion-bounds.json'));
const room=prepareRoom(root),planner=makeRoomPlanner(room,phaseBounds(data,['native_run'],outer),{
 destinationEnvelope:phaseBounds(data,['native_run','exit','idle'],outer),
});
const plan=planner.plan(),report={outerScale:outer,room:room.proof,checks:planner.checks,plan};
fs.writeFileSync('work/cantina-activation-arrivals/room-check.json',JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify({safeRoute:!!plan,depth:plan?.depth,distance:plan?.distance,checks:planner.checks}));
if(!plan)process.exitCode=1;
