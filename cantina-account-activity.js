// Consumes already-published status only. No timer, request or account mutation.
const code=v=>String(v||'').replace(/\D/g,'');
const pathRows=value=>Array.isArray(value)?value:typeof value==='string'?[value]:[];
export function accountActivities(status={}){
 const result=new Map(),independent=Object.entries(status.accountRuns||{}).filter(([,run])=>run?.running===true).flatMap(([allyCode,run])=>(run.accounts?.length?run.accounts:[{}]).map(row=>({...row,allyCode:row.allyCode||allyCode,operationProgress:row.operationProgress||run.operationProgress,path:row.path||run.path,current:row.current||run.current})));
 const rows=[...(status.multiRun?.running?status.multiRun.accounts||[]:[]),...independent];
 if(!rows.length&&status.busy)rows.push({allyCode:status.profile?.allyCode,current:status.operationProgress?.current,path:status.operationProgress?.path});
 for(const row of rows){const id=code(row.allyCode),text=[row.operationProgress?.current,row.current,...pathRows(row.operationProgress?.path||row.path)].join(' ').trim();if(id.length!==9||row.ok!=null||/^(waiting|queued|finished|completed|cancelled|needs attention)/i.test(text))continue;
 const activity=/coliseum/i.test(text)?'coliseum':/challenge/i.test(text)?'challenges':/arena/i.test(text)?'arena':/guild|territory|raid/i.test(text)?'guild':/event|conquest/i.test(text)?'events':/shop|store|shipment|reward|inbox/i.test(text)?'shop':/farm|battle|energy|quest|daily|upgrade/i.test(text)?'campaign':null;
 if(activity)result.set(id,activity);
 }return result;
}
export function activityDestinations(markers,transform){
 const names={coliseum:'home_holotable_events',events:'home_holotable_events',guild:'home_holotable_events',challenges:'home_holotable_campaign',campaign:'home_holotable_campaign',arena:'env_holotable_table_pre',shop:'env_campaign_table_pre'},result={};
 for(const [activity,name]of Object.entries(names)){const m=markers.find(m=>m.name===name);if(!m?.worldMatrix)continue;const center=transform({x:m.worldMatrix[12],z:m.worldMatrix[14]});result[activity]=[1.7,2.7,3.7].flatMap(radius=>Array.from({length:16},(_,i)=>{const a=i*Math.PI/8;return {x:center.x+Math.cos(a)*radius,z:center.z+Math.sin(a)*radius,lookX:center.x,lookZ:center.z};}));}return result;
}
/** Authored social destinations around the original bar and central tables. */
export function idleDestinations(markers,transform){
 const center=name=>{const m=markers.find(m=>m.name===name);return m?.worldMatrix?transform({x:m.worldMatrix[12],z:m.worldMatrix[14]}):null;},bar=center('home_bar_floor_01'),table=center('home_holotable_campaign');
 const ring=(c,radii)=>c?radii.flatMap(radius=>Array.from({length:20},(_,i)=>{const a=i*Math.PI/10;return {x:c.x+Math.cos(a)*radius,z:c.z+Math.sin(a)*radius,lookX:c.x,lookZ:c.z};})):[];
 // Approach from the customer side. Leave room for stools and other guests.
 const counter=bar?[1.35,1.65,2.05].flatMap(dx=>Array.from({length:17},(_,i)=>({x:bar.x+dx,z:bar.z-3.6+i*.45,lookX:bar.x,lookZ:bar.z-3.6+i*.45}))):[];
 const social=[...ring(bar,[3,4.5]),...ring(table,[2,3.4]),...ring(center('env_holotable_table_pre'),[2.3,3.4])].filter(p=>!bar||p.x>bar.x+1&&Math.abs(p.z-bar.z)<6);
 return {bar:counter,social};
}
