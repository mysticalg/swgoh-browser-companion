import {Vector3} from 'three';

/** Inactive extras cannot contribute a visible caption this frame. */
export function skipInactiveCantinaCaption(record,hoverLabels){
 if(hoverLabels.shouldShow(record))return false;
 if(!record.element.hidden)record.element.hidden=true;
 if(record.line&&!record.line.hidden)record.line.hidden=true;
 return true;
}

/** Modern calls this after its owners/render have refreshed world matrices.
 * Classic calls before rendering and must still refresh the ancestor chain.
 */
export function projectCantinaCaption(context,camera,worldCurrent=false,target=new Vector3()){
 if(!context)return target.set(0,0,2);
 const node=context.head||context.anchor,scale=context.anchor.userData.nativeScale?.outerScale||1;
 if(worldCurrent)target.setFromMatrixPosition(node.matrixWorld);
 else node.getWorldPosition(target);
 target.y+=(context.head?.3:1.95)*scale;
 return target.project(camera);
}

/** Apply fresh coordinates before revealing a newly hovered extra. */
export function applyCantinaCaptionPlacement(record,placed){
 const {element,line}=record;
 if(placed.hidden){if(!element.hidden)element.hidden=true;}
 else{
  const x=Math.round(placed.x)+'px',y=Math.round(placed.y)+'px';
  if(element.style.left!==x)element.style.left=x;
  if(element.style.top!==y)element.style.top=y;
  if(element.hidden)element.hidden=false;
 }
 if(line&&!line.hidden)line.hidden=true;
}
