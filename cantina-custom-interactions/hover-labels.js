/** Account plates stay visible; collected-unit names follow the hovered body. */
export function cantinaLabelKey(record) {
 const data=record?.anchor?.userData||{},account=data.allyCode??data.accountKey??record?.element?.dataset?.cantinaAccount,actor=data.actorId??data.instanceId??data.id;
 return account&&actor?`${account}:${actor}`:account?`account:${account}`:actor?`actor:${actor}`:'';
}
export function createCantinaHoverLabels({records=()=>[],deferExtraReveal=false}={}) {
 let hovered='';const list=()=>typeof records==='function'?records():records;
 const isHovered=record=>Boolean(hovered)&&cantinaLabelKey(record)===hovered;
 const shouldShow=(record,placed=true)=>Boolean(placed)&&(Boolean(record?.element?.dataset?.cantinaAccount)||isHovered(record));
 function apply(){for(const record of list()){const show=shouldShow(record);if(!show||!deferExtraReveal||record.element.dataset.cantinaAccount)record.element.hidden=!show;if(record.line)record.line.hidden=true;}}
 return {isHovered,shouldShow,setHovered(value){hovered=typeof value==='string'?value:cantinaLabelKey(value);apply();},clear(){hovered='';apply();}};
}
/** Bottom-centre stays above the head; only screen-edge clipping adjusts it. */
export function placeCantinaHeadLabel(request,{width,height}) {
 if(request.offscreen||![request.x,request.y,request.width,request.height,width,height].every(Number.isFinite))return {hidden:true};
 const half=Math.min(request.width/2,Math.max(0,width/2-8));
 return {hidden:false,x:Math.max(half+8,Math.min(width-half-8,request.x)),y:Math.max(request.height+8,Math.min(height-8,request.y-8))};
}
