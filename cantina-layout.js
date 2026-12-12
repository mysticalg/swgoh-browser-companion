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
 // Overflow uses clear floor areas rather than stacking actors into furniture.
 const fallback=[];for(let z=-13;z<=4;z+=2.8)for(let x=-18;x<=11;x+=2.8)fallback.push({name:'Cantina floor',x,z,lookX:0,lookZ:6});
 for(const spot of [...preferred,...fallback]){
  const bounds=avatarFootprint(spot,footprint?.halfX,footprint?.halfZ);
  if(accept(spot)&&![...obstacles,...placed].some(other=>overlaps(bounds,other)))return {...spot,bounds,yaw:bounds.yaw};
 }
 return null;
}
