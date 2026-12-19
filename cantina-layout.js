// Standing areas in the extracted room's centered, 0.72-scale coordinates.
// Each location looks toward a nearby table or the bar, never toward a line.
export const CANTINA_SPOTS=[
 {name:'Bar, left',x:-4.1,z:3.45,lookX:-3.8,lookZ:7},
 {name:'Bar, center',x:-.1,z:3.45,lookX:0,lookZ:7},
 {name:'Arena holotable',x:-12.1,z:3.4,lookX:-8,lookZ:2.6},
 {name:'Light and dark tables',x:-11,z:-5.1,lookX:-5.7,lookZ:-4.3},
 {name:'Mod table',x:6.6,z:-2.65,lookX:6.5,lookZ:1.5},
 {name:'Bar, right end',x:5.7,z:5.6,lookX:2,lookZ:7},
 {name:'Tournament table, front',x:5.7,z:-12.9,lookX:5.7,lookZ:-8.1},
 {name:'Side table',x:-17.4,z:1.45,lookX:-17.8,lookZ:-1.1},
 {name:'Tournament table, right',x:10.5,z:-8.2,lookX:5.7,lookZ:-8.1},
 {name:'Campaign table, front',x:-5.6,z:-9,lookX:-5.6,lookZ:-4.5},
 {name:'Left conversation area',x:-14.8,z:3.25,lookX:-12,lookZ:3.4},
 {name:'Central walkway',x:.2,z:-9,lookX:1,lookZ:-5},
];
export function furnitureCollider(name){return /table|bar_mesh|barstool|crate|drum|ropepost|curtain|wall|booth|misc/i.test(name)&&!/^icon_|surface|projector/i.test(name);}
export function avatarFootprint(spot,halfX=.55,halfZ=.55,padding=.15){
 const yaw=Math.atan2(spot.x-spot.lookX,spot.z-spot.lookZ),c=Math.abs(Math.cos(yaw)),s=Math.abs(Math.sin(yaw));
 const x=c*halfX+s*halfZ+padding,z=s*halfX+c*halfZ+padding;
 return {minX:spot.x-x,maxX:spot.x+x,minZ:spot.z-z,maxZ:spot.z+z,yaw};
}
export function overlaps(a,b){return a.minX<b.maxX&&a.maxX>b.minX&&a.minZ<b.maxZ&&a.maxZ>b.minZ;}
export function chooseCantinaSpot(index,footprint,obstacles,placed,accept=()=>true){
 const preferred=CANTINA_SPOTS.map((_,i)=>CANTINA_SPOTS[(i+index)%CANTINA_SPOTS.length]);
 for(const spot of preferred){
  const bounds=avatarFootprint(spot,footprint?.halfX,footprint?.halfZ);
  if(accept(spot)&&![...obstacles,...placed].some(other=>overlaps(bounds,other)))return {...spot,bounds,yaw:bounds.yaw};
 }
 // Table/bar edge candidates follow actual extracted obstacle locations. A
 // low-discrepancy floor sample replaces the old row-by-row grid overflow.
 const fallback=[],pad=Math.max(footprint?.halfX||.55,footprint?.halfZ||.55)+.45;
 for(const box of obstacles.filter(b=>/table|bar_mesh/i.test(b.name||''))){const x=(box.minX+box.maxX)/2,z=(box.minZ+box.maxZ)/2;for(const [px,pz] of [[box.minX-pad,z],[box.maxX+pad,z],[x,box.minZ-pad],[x,box.maxZ+pad]])fallback.push({name:'Beside '+box.name,x:px,z:pz,lookX:x,lookZ:z,context:true});}
 for(let i=0;i<320;i++){const n=i+index*37+1,x=-18+29*((n*.618033988749895)%1),z=-13+17*((n*.414213562373095)%1),focus=CANTINA_SPOTS.reduce((a,b)=>Math.hypot(b.x-x,b.z-z)<Math.hypot(a.x-x,a.z-z)?b:a);fallback.push({name:'Clear floor near '+focus.name,x,z,lookX:focus.lookX,lookZ:focus.lookZ});}
 let chosen=null,best=-Infinity;
 for(const spot of fallback){const bounds=avatarFootprint(spot,footprint?.halfX,footprint?.halfZ);if(!accept(spot)||[...obstacles,...placed].some(other=>overlaps(bounds,other)))continue;const separation=placed.length?Math.min(...placed.map(b=>Math.hypot(spot.x-(b.minX+b.maxX)/2,spot.z-(b.minZ+b.maxZ)/2))):3;const score=Math.min(6,separation)+(spot.context?1:0);if(score>best){chosen={...spot,bounds,yaw:bounds.yaw};best=score;}}
 if(chosen)return chosen;
 return null;
}
