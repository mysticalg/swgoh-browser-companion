// Pure viewport layout. x/y always mean a label's bottom-center, never an actor
// position. The returned anchor is the untouched projected head position.
const MARGIN=8,GAP=6,HEAD_PAD=2,MAX_LABELS=12,MAX_SEARCH=192,MAX_CANDIDATES=768;
const finite=Number.isFinite,compare=(a,b)=>a<b?-1:a>b?1:0;
const clamp=(value,min,max)=>Math.max(min,Math.min(max,value));
const rectangle=(x,y,width,height)=>({left:x-width/2,top:y-height,right:x+width/2,bottom:y,width,height});
const overlaps=(a,b)=>a.left<b.right+GAP&&a.right>b.left-GAP&&a.top<b.bottom+GAP&&a.bottom>b.top-GAP;
const accountFor=label=>{
 const value=label.accountId??label.accountKey??label.allyCode??label.account?.allyCode??label.account?.id;
 return typeof value==='string'&&value.length||typeof value==='number'&&finite(value)?String(value):String(label.id);
};
function reservedRectangle(value,width,height){
 if(!value||typeof value!=='object')return null;
 const left=value.left??value.x,top=value.top??value.y,right=value.right??(left+value.width),bottom=value.bottom??(top+value.height);
 if(![left,top,right,bottom].every(finite)||right<=left||bottom<=top||right<0||left>width||bottom<0||top>height)return null;
 return {left:Math.max(0,left),top:Math.max(0,top),right:Math.min(width,right),bottom:Math.min(height,bottom)};
}
function heap(){
 const values=[],before=(a,b)=>a.cost<b.cost||a.cost===b.cost&&(a.y<b.y||a.y===b.y&&(a.x<b.x||a.x===b.x&&a.order<b.order));
 return {
  get size(){return values.length;},
  push(value){let i=values.length;values.push(value);while(i){const parent=(i-1)>>1;if(!before(value,values[parent]))break;values[i]=values[parent];i=parent;}values[i]=value;},
  pop(){const first=values[0],last=values.pop();if(values.length){let i=0;while(true){let child=i*2+1;if(child>=values.length)break;if(child+1<values.length&&before(values[child+1],values[child]))child++;if(!before(values[child],last))break;values[i]=values[child];i=child;}values[i]=last;}return first;},
 };
}
function priorOffset(label,previous){
 const previousPlacement=previous instanceof Map?previous.get(label.id):previous?.[label.id];
 if(previousPlacement?.accountId!==undefined&&previousPlacement.accountId!==label.accountId)return null;
 const offset=label.previousOffset??previousPlacement?.offset??(previousPlacement?.anchor?{x:previousPlacement.x-previousPlacement.anchor.x,y:previousPlacement.y-previousPlacement.anchor.y}:null);
 return offset&&finite(offset.x)&&finite(offset.y)?offset:null;
}
function place(label,obstacles,width,height,previous){
 const minX=MARGIN+label.width/2,maxX=width-MARGIN-label.width/2,minY=MARGIN+label.height,maxY=height-MARGIN;
 if(minX>maxX||minY>maxY)return {hidden:true,reason:'label-too-large',searchAttempts:0};
 const previousOffset=priorOffset(label,previous),queue=heap(),visited=new Set();let order=0,attempts=0;
 const candidate=(x,y)=>{x=clamp(x,minX,maxX);y=clamp(y,minY,maxY);return {x,y,box:rectangle(x,y,label.width,label.height)};};
 const clear=value=>!obstacles.some(rect=>overlaps(value.box,rect));
 const cost=value=>{const dx=value.x-label.x,dy=value.y-(label.y-GAP-HEAD_PAD);return Math.hypot(dx*1.05,dy)+(dy>0?24+dy*.2:0)+(previousOffset?Math.hypot(dx-previousOffset.x,value.y-label.y-previousOffset.y)*4:0);};
 // A valid old offset wins even if an actor moves a few pixels closer to a gap.
 // Thus movement follows its actor instead of repeatedly repacking by distance.
 if(previousOffset){const old=candidate(label.x+previousOffset.x,label.y+previousOffset.y);if(clear(old))return {...old,searchAttempts:1};}
 function push(x,y){
  if(visited.size>=MAX_CANDIDATES||!finite(x)||!finite(y))return;
  const value=candidate(x,y),key=value.x.toFixed(3)+','+value.y.toFixed(3);if(visited.has(key))return;visited.add(key);
  value.cost=cost(value);value.order=order++;queue.push(value);
 }
 push(label.x,label.y-GAP-HEAD_PAD);if(previousOffset)push(label.x+previousOffset.x,label.y+previousOffset.y);
 while(queue.size&&attempts<MAX_SEARCH){
  const value=queue.pop();attempts++;const hits=obstacles.filter(rect=>overlaps(value.box,rect));
  if(!hits.length)return {...value,searchAttempts:attempts};
  // Exact obstacle edges offer short offsets without a large viewport grid.
  for(const rect of hits){push(value.x,rect.top-GAP);push(value.x,rect.bottom+GAP+label.height);push(rect.left-GAP-label.width/2,value.y);push(rect.right+GAP+label.width/2,value.y);}
 }
 // Dense head clusters can produce many tiny edge alternatives. A fixed 5x7
 // local lattice supplies a bounded fallback without searching the whole screen.
 let fallback=null;
 for(const dx of [0,-1,1,-2,2])for(const dy of [0,-1,-2,-3,1,2,3]){
  const value=candidate(label.x+dx*(label.width+GAP),label.y-GAP-HEAD_PAD+dy*(label.height+GAP));attempts++;
  if(clear(value)){value.cost=cost(value);if(!fallback||value.cost<fallback.cost)fallback=value;}
 }
 if(fallback)return {...fallback,searchAttempts:attempts};
 return {hidden:true,reason:'insufficient-space',searchAttempts:attempts};
}

/** labels: {id, accountId?, x, y, width, height, previousOffset?}.
 * x/y are actual projected head anchors; callers filter occlusion/depth first.
 * Options.previous may be this function's previous output (object or Map).
 * Hidden captions never get fabricated projected positions. No DOM/state/timers.
 */
export function layoutCantinaLabels(labels,{width,height,reserved=[],previous}={}){
 const placements=Object.create(null);if(!Array.isArray(labels))return placements;
 const viewport=finite(width)&&finite(height)&&width>0&&height>0,records=[],counts=new Map();
 for(const label of labels){
  if(!label||!['string','number'].includes(typeof label.id)||typeof label.id==='number'&&!finite(label.id)||!String(label.id).length)continue;
  const id=String(label.id);counts.set(id,(counts.get(id)||0)+1);records.push({...label,id,accountId:accountFor(label)});
 }
 records.sort((a,b)=>Number(!(a.representative===true||a.role==='account'))-Number(!(b.representative===true||b.role==='account'))||compare(a.accountId,b.accountId)||compare(a.id,b.id));
 const occupied=Array.isArray(reserved)&&viewport?reserved.map(rect=>reservedRectangle(rect,width,height)).filter(Boolean):[],heads=[],headAccounts=new Set();
 for(const label of records){
  if(headAccounts.has(label.accountId)||counts.get(label.id)>1)continue;headAccounts.add(label.accountId);
  if(heads.length<MAX_LABELS&&viewport&&finite(label.x)&&finite(label.y)&&label.x>=0&&label.x<=width&&label.y>=0&&label.y<=height&&label.visible!==false&&label.offscreen!==true&&finite(label.width)&&finite(label.height)&&label.width>0&&label.height>0)heads.push({left:label.x-HEAD_PAD,top:label.y-HEAD_PAD,right:label.x+HEAD_PAD,bottom:label.y+HEAD_PAD});
 }
 const accounts=new Set();let considered=0;
 for(const label of records){
  if(counts.get(label.id)>1){placements[label.id]={id:label.id,hidden:true,reason:'duplicate-label-id',searchAttempts:0};continue;}
  const anchor=finite(label.x)&&finite(label.y)?{x:label.x,y:label.y}:undefined,base={id:label.id,accountId:label.accountId,...(anchor?{anchor}:{})};
  const duplicateAccount=accounts.has(label.accountId);accounts.add(label.accountId);
  let reason=!viewport?'invalid-viewport':counts.get(label.id)>1?'duplicate-label-id':!anchor?'invalid-anchor':label.visible===false||label.offscreen===true||label.x<0||label.x>width||label.y<0||label.y>height?'offscreen':!finite(label.width)||!finite(label.height)||label.width<=0||label.height<=0?'invalid-size':null;
  if(!reason&&duplicateAccount)reason='duplicate-account';
  if(!reason&&considered>=MAX_LABELS)reason='layout-capacity';
  if(reason){placements[label.id]={...base,hidden:true,reason,searchAttempts:0};continue;}
  considered++;
  const result=place(label,[...occupied,...heads],width,height,previous);
  if(result.hidden){placements[label.id]={...base,...result};continue;}
  const {x,y,box,searchAttempts}=result;
  placements[label.id]={...base,x,y,hidden:false,box,offset:{x:x-label.x,y:y-label.y},lineStart:{x:clamp(label.x,box.left,box.right),y:clamp(label.y,box.top,box.bottom)},searchAttempts};
  occupied.push(box);
 }
 return placements;
}
