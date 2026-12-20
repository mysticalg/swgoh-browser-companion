const EPS=1e-7;
const finite=value=>typeof value==='number'&&Number.isFinite(value);
const point=p=>p&&finite(p.x)&&finite(p.z);
const box=b=>b&&['minX','maxX','minZ','maxZ'].every(k=>finite(b[k]))&&b.minX<b.maxX&&b.minZ<b.maxZ;
const distance=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);
export function inflateNavigationBox(b,radius){return {minX:b.minX-radius,maxX:b.maxX+radius,minZ:b.minZ-radius,maxZ:b.maxZ+radius};}
export function segmentBoxInterval(a,b,rect){
 let lo=0,hi=1;
 for(const [key,min,max] of [['x','minX','maxX'],['z','minZ','maxZ']]){const delta=b[key]-a[key];if(Math.abs(delta)<EPS){if(a[key]<rect[min]-EPS||a[key]>rect[max]+EPS)return null;continue;}let first=(rect[min]-a[key])/delta,last=(rect[max]-a[key])/delta;if(first>last)[first,last]=[last,first];lo=Math.max(lo,first);hi=Math.min(hi,last);if(lo>hi+EPS)return null;}
 return [lo,hi];
}
function insideUnionSegment(a,b,regions,radius){
 const intervals=regions.map(region=>({minX:region.minX+radius,maxX:region.maxX-radius,minZ:region.minZ+radius,maxZ:region.maxZ-radius})).filter(box).map(region=>segmentBoxInterval(a,b,region)).filter(Boolean).sort((x,y)=>x[0]-y[0]);let covered=0;
 for(const [start,end] of intervals){if(start>covered+EPS)return false;covered=Math.max(covered,end);if(covered>=1-EPS)return true;}return false;
}
/** Explicit verified floor coverage only; absent floor evidence is a stationary fallback. */
export function createCantinaNavigation({floorRegions=[],obstacles=[],floorContains=null,cellSize=.65,padding=.08,maxNodes=4096,maxSearch=8192}={}){
 const regions=floorRegions.filter(box).map(b=>({...b})),walls=obstacles.filter(box).map(b=>({...b})),cache=new Map();
 const bounds=regions.length?{minX:Math.min(...regions.map(b=>b.minX)),maxX:Math.max(...regions.map(b=>b.maxX)),minZ:Math.min(...regions.map(b=>b.minZ)),maxZ:Math.max(...regions.map(b=>b.maxZ))}:null;
 function isSegmentClear(a,b,radius=.5,extra=[]){
  if(!point(a)||!point(b)||!finite(radius)||radius<0||!regions.length)return false;const margin=radius+padding;
  if(!insideUnionSegment(a,b,regions,margin))return false;
  for(const obstacle of [...walls,...extra]){
   if(point(obstacle)&&finite(obstacle.radius)){
    const dx=b.x-a.x,dz=b.z-a.z;
    const t=Math.max(0,Math.min(1,((obstacle.x-a.x)*dx+(obstacle.z-a.z)*dz)/(dx*dx+dz*dz||1)));
    if(Math.hypot(a.x+dx*t-obstacle.x,a.z+dz*t-obstacle.z)<=obstacle.radius+margin)return false;
   }else if(box(obstacle)&&segmentBoxInterval(a,b,inflateNavigationBox(obstacle,margin)))return false;
  }
  if(floorContains){const steps=Math.max(1,Math.ceil(distance(a,b)/Math.max(.08,Math.min(.2,cellSize/3))));for(let i=0;i<=steps;i++)if(!floorContains({x:a.x+(b.x-a.x)*i/steps,z:a.z+(b.z-a.z)*i/steps},margin))return false;}
  return true;
 }
 const isWalkable=(p,radius=.5,extra=[])=>isSegmentClear(p,p,radius,extra);
 function grid(radius){
  const key=String(radius);if(cache.has(key))return cache.get(key);if(!bounds)return null;
  let step=Math.max(.15,cellSize),cols=Math.floor((bounds.maxX-bounds.minX)/step)+1,rows=Math.floor((bounds.maxZ-bounds.minZ)/step)+1;
  if(cols*rows>maxNodes)return null;
  const nodes=new Map();for(let z=0;z<rows;z++)for(let x=0;x<cols;x++){const p={x:bounds.minX+x*step,z:bounds.minZ+z*step};if(isWalkable(p,radius))nodes.set(z*cols+x,{...p,index:z*cols+x,gx:x,gz:z});}
  const result={nodes,step,cols,rows,edges:new Map()};if(cache.size>=4)cache.delete(cache.keys().next().value);cache.set(key,result);return result;
 }
 function findPath(start,end,{radius=.5,extraObstacles=[],allowPartial=false}={}){
  if(!isWalkable(start,radius,extraObstacles)||!allowPartial&&!isWalkable(end,radius,extraObstacles))return null;
  if(isSegmentClear(start,end,radius,extraObstacles))return [{x:start.x,z:start.z},{x:end.x,z:end.z}];const graph=grid(radius);if(!graph)return null;const {nodes,step,cols}=graph;
  const nearby=p=>{const gx=Math.round((p.x-bounds.minX)/step),gz=Math.round((p.z-bounds.minZ)/step),found=[];for(let z=gz-2;z<=gz+2;z++)for(let x=gx-2;x<=gx+2;x++){const node=nodes.get(z*cols+x);if(node&&node.gx===x&&node.gz===z&&isSegmentClear(p,node,radius,extraObstacles))found.push(node);}return found.sort((a,b)=>distance(p,a)-distance(p,b)||a.index-b.index).slice(0,10);};
  const starts=nearby(start),goals=new Map(nearby(end).map(node=>[node.index,distance(node,end)]));if(!starts.length||!allowPartial&&!goals.size)return null;
  const open=new Map(),scores=new Map(),parents=new Map(),closed=new Set();for(const node of starts){const score=distance(start,node);scores.set(node.index,score);open.set(node.index,score+distance(node,end));}
  let finish=null,closest=null,closestDistance=distance(start,end),partial=false,iterations=0;
  while(open.size&&iterations++<maxSearch){let id=null,best=Infinity;for(const [candidate,score] of open)if(score<best-EPS||Math.abs(score-best)<EPS&&(id===null||candidate<id)){id=candidate;best=score;}open.delete(id);if(goals.has(id)){finish=id;break;}closed.add(id);const node=nodes.get(id),remaining=distance(node,end);if(remaining<closestDistance-.01){closestDistance=remaining;closest=id;}
   for(let dz=-1;dz<=1;dz++)for(let dx=-1;dx<=1;dx++){if(!dx&&!dz)continue;const other=nodes.get((node.gz+dz)*cols+node.gx+dx);if(!other||other.gx!==node.gx+dx||other.gz!==node.gz+dz||closed.has(other.index))continue;const edge=[Math.min(id,other.index),Math.max(id,other.index)].join(':');let clear=graph.edges.get(edge);if(clear===undefined){clear=isSegmentClear(node,other,radius);graph.edges.set(edge,clear);}if(!clear||extraObstacles.length&&!isSegmentClear(node,other,radius,extraObstacles))continue;const score=scores.get(id)+distance(node,other);if(score+EPS>=(scores.get(other.index)??Infinity))continue;scores.set(other.index,score);parents.set(other.index,id);open.set(other.index,score+distance(other,end));}
  }
  if(finish===null&&allowPartial&&closest!==null&&closestDistance<distance(start,end)-1){finish=closest;partial=true;}if(finish===null)return null;const route=partial?[]:[{x:end.x,z:end.z}];for(let id=finish;id!==undefined;id=parents.get(id)){const node=nodes.get(id);route.push({x:node.x,z:node.z});}route.push({x:start.x,z:start.z});route.reverse();
  const smooth=[route[0]];let at=0;while(at<route.length-1){let next=route.length-1;while(next>at+1&&!isSegmentClear(route[at],route[next],radius,extraObstacles))next--;smooth.push(route[next]);at=next;}if(partial)smooth.partial=true;return smooth;
 }
 return {bounds,isWalkable,isSegmentClear,findPath,safeTargets:(targets,radius=.5)=>targets.filter(p=>isWalkable(p,radius)),clearCache(){cache.clear();},get available(){return regions.length>0;}};
}
