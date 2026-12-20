// Results are hints only: the scene rechecks current bodies and furniture.
export function createModernAccountRouteHints(geometry){
 const worker=new Worker(new URL('./modern-account-route-worker.js',import.meta.url),{type:'module'}),cache=new Map(),actors=new Map(),inFlight=new Map(),pending=new Map();
 let dead=false,requests=0,responses=0,maxPending=0;
 const quarter=v=>Math.round(v*4)/4;
 worker.postMessage({type:'init',geometry});
 worker.onmessage=({data})=>{if(dead)return;responses++;const actor=pending.get(data.key);pending.delete(data.key);inFlight.delete(actor);if(!cache.has(data.key))return;const route=data.route;if(route)route.partial=data.partial;cache.set(data.key,{ready:true,route});};
 return {find(from,to,options){
  if(dead)return null;if(!actors.has(from.key))actors.set(from.key,actors.size+1);const actor=actors.get(from.key),key=JSON.stringify([actor,quarter(from.x),quarter(from.z),from.height,quarter(to.x),quarter(to.z),options.radius,options.allowPartial,(options.extraObstacles||[]).map(b=>b.radius?[quarter(b.x),quarter(b.z),b.radius]:[b.minX,b.maxX,b.minZ,b.maxZ].map(quarter))]);
  // Undefined means pending; null is a completed search with no path.
  if(cache.has(key)){const row=cache.get(key);return row.ready?row.route||null:undefined;}
  // At most one pending request per actor and four in the Worker inbox.
  if(inFlight.has(actor)||pending.size>=4)return undefined;
  if(cache.size>=64){const old=[...cache].find(([,v])=>v.ready);if(old)cache.delete(old[0]);else return undefined;}
  cache.set(key,{ready:false,route:null});inFlight.set(actor,key);pending.set(key,actor);requests++;maxPending=Math.max(maxPending,pending.size);
  worker.postMessage({type:'route',key,height:from.height,from:{x:from.x,z:from.z},to:{x:to.x,z:to.z},options});return undefined;
 },diagnostics:()=>({requests,responses,pending:pending.size,maxPending,cached:cache.size,disposed:dead}),dispose(){if(dead)return;dead=true;cache.clear();actors.clear();inFlight.clear();pending.clear();worker.terminate();}};
}
