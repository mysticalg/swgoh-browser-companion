/** Project the actual lowest floor mesh, preserving holes and triangle edges. */
export function createCantinaFloor(triangles,{cellSize=2,heightTolerance=.08}={}){
 const heights=triangles.filter(t=>t?.length===3&&t.every(p=>p.length===3&&p.every(Number.isFinite))).map(t=>Math.max(...t.map(p=>p[1])));const floorY=heights.length?Math.min(...heights):NaN,buckets=new Map();let count=0;
 const key=(x,z)=>`${Math.floor(x/cellSize)},${Math.floor(z/cellSize)}`;
 for(const vertices of triangles){if(vertices?.length!==3||vertices.some(p=>p.length!==3||!p.every(Number.isFinite)||Math.abs(p[1]-floorY)>heightTolerance))continue;
  const [a,b,c]=vertices.map(([x,,z])=>({x,z})),denominator=(b.z-c.z)*(a.x-c.x)+(c.x-b.x)*(a.z-c.z);if(Math.abs(denominator)<1e-8)continue;const row={a,b,c,denominator};count++;
  for(let x=Math.floor(Math.min(a.x,b.x,c.x)/cellSize);x<=Math.floor(Math.max(a.x,b.x,c.x)/cellSize);x++)for(let z=Math.floor(Math.min(a.z,b.z,c.z)/cellSize);z<=Math.floor(Math.max(a.z,b.z,c.z)/cellSize);z++){const id=`${x},${z}`;if(!buckets.has(id))buckets.set(id,[]);buckets.get(id).push(row);}
 }
 const point=(x,z)=>(buckets.get(key(x,z))||[]).some(({a,b,c,denominator})=>{const u=((b.z-c.z)*(x-c.x)+(c.x-b.x)*(z-c.z))/denominator,v=((c.z-a.z)*(x-c.x)+(a.x-c.x)*(z-c.z))/denominator;return u>=-1e-6&&v>=-1e-6&&u+v<=1.000001;});
 return {floorY,triangles:count,contains(position,radius=0){if(!Number.isFinite(position?.x)||!Number.isFinite(position?.z)||!Number.isFinite(radius)||radius<0||!point(position.x,position.z))return false;if(radius)for(let i=0;i<8;i++){const angle=i*Math.PI/4;if(!point(position.x+Math.cos(angle)*radius,position.z+Math.sin(angle)*radius))return false;}return true;}};
}
