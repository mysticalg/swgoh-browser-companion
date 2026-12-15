import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import * as THREE from 'three';
import {skipInactiveCantinaCaption,projectCantinaCaption,applyCantinaCaptionPlacement} from '../cantina-caption-projection.js';
import {createCantinaHoverLabels,placeCantinaHeadLabel} from '../cantina-custom-interactions/hover-labels.js';

function actor(index=0){
 const root=new THREE.Group(),anchor=new THREE.Group(),head=new THREE.Object3D();root.add(anchor);anchor.add(head);
 root.position.set(.2,-.1,.3);root.rotation.set(.1,.2,-.03);root.scale.set(1.1,.8,1.2);
 anchor.position.set((index%8)*.4-1.4,0,Math.floor(index/8)*.2);anchor.rotation.y=.3;head.position.set(.1,1.5,-.1);
 anchor.userData={allyCode:'account-'+index%8,actorId:'actor-'+index,nativeScale:{outerScale:.83}};
 root.updateMatrixWorld(true);return {root,anchor,head};
}
function camera(position=[0,2,10],orthographic=false){
 const value=orthographic?new THREE.OrthographicCamera(-5,5,3,-3,.1,100):new THREE.PerspectiveCamera(43,1.6,.1,100);
 value.position.fromArray(position);value.lookAt(0,1,0);value.updateMatrixWorld(true);return value;
}
function originalProjection(context,presentationCamera){
 if(!context)return new THREE.Vector3(0,0,2);
 const scale=context.anchor.userData.nativeScale?.outerScale||1;
 return (context.head||context.anchor).getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0,(context.head?.3:1.95)*scale,0)).project(presentationCamera);
}

test('current Modern matrices preserve exact head/fallback projection for perspective and orthographic cameras',()=>{
 for(const view of [camera(),camera([6,4,-8]),camera([-8,6,2]),camera([0,2,10],true)]){
  for(const withHead of [true,false]){
   const context=actor();if(!withHead)context.head=null;
   const expected=originalProjection(context,view);
   assert.deepEqual(projectCantinaCaption(context,view,true).toArray(),expected.toArray());
  }
 }
 assert.deepEqual(projectCantinaCaption(null,camera(),true).toArray(),[0,0,2]);
});

test('Modern projection never rewinds current ancestors; Classic/default refreshes stale world transforms',()=>{
 const context=actor(),view=camera(),expected=originalProjection(context,view);let walks=0;
 const original=context.head.getWorldPosition.bind(context.head);context.head.getWorldPosition=target=>{walks++;return original(target);};
 assert.deepEqual(projectCantinaCaption(context,view,true).toArray(),expected.toArray());assert.equal(walks,0);
 context.root.position.x+=2;
 const stale=projectCantinaCaption(context,view,true).toArray(),fresh=projectCantinaCaption(context,view).toArray();
 assert.equal(walks,1);assert.notDeepEqual(fresh,stale);assert.deepEqual(fresh,originalProjection(context,view).toArray());
});

test('hover defers a new extra until fresh coordinates exist, while accounts remain eligible',()=>{
 const record=account=>({element:{hidden:true,dataset:account?{cantinaAccount:'one'}:{},style:{left:'old',top:'old'}},anchor:{userData:{allyCode:'one',actorId:account?'account':'extra'}},line:{hidden:false}});
 const account=record(true),extra=record(false),gate=createCantinaHoverLabels({records:[account,extra],deferExtraReveal:true});
 gate.clear();assert.equal(account.element.hidden,false);assert.equal(skipInactiveCantinaCaption(account,gate),false);
 assert.equal(skipInactiveCantinaCaption(extra,gate),true);
 gate.setHovered(extra);assert.equal(extra.element.hidden,true);assert.equal(skipInactiveCantinaCaption(extra,gate),false);
 const reveals=[];let hidden=true;
 Object.defineProperty(extra.element,'hidden',{get:()=>hidden,set:value=>{hidden=value;if(!value)reveals.push({...extra.element.style});}});
 applyCantinaCaptionPlacement(extra,{x:211.8,y:305.4,hidden:false});
 assert.deepEqual(reveals,[{left:'212px',top:'305px'}]);assert.equal(extra.line.hidden,true);
 gate.clear();assert.equal(extra.element.hidden,true);assert.equal(account.element.hidden,false);
});

test('actual main caption loop skips 24 hidden extras and reactivates hover with unchanged visible placement',()=>{
 const source=readFileSync(new URL('../main.js',import.meta.url),'utf8'),start=source.indexOf('function layoutCantinaCaptions('),end=source.indexOf('\nfunction savedCantinaRoster',start);
 assert.ok(start>=0&&end>start);
 const counts={projection:0,query:0,anchor:0,walk:0},contexts=new Map(),view=camera(),records=[];
 for(let i=0;i<32;i++){
  const context=actor(i),note={hidden:true,textContent:''},reveals=[];let hidden=true;
  const element={dataset:i<8?{cantinaAccount:String(i+1)}:{},style:{left:'-1000px',top:'-1000px'},
   querySelectorAll(){counts.query++;return [];},querySelector(selector){counts.query++;assert.equal(selector,'.cantinamodernnote');return note;}};
  Object.defineProperty(element,'hidden',{get:()=>hidden,set:value=>{hidden=value;if(!value)reveals.push({...element.style});}});
  const original=context.head.getWorldPosition.bind(context.head);context.head.getWorldPosition=target=>{counts.walk++;return original(target);};
  contexts.set(context.anchor.userData.allyCode+':'+context.anchor.userData.actorId,context);
  records.push({element,anchor:context.anchor,head:context.head,line:{hidden:false},reveals});
 }
 const gate=createCantinaHoverLabels({records,deferExtraReveal:true});
 const state={privacyEnabled:()=>false,$:()=>({open:false}),manualBattleActive:false,clearCantinaHover:()=>gate.clear(),
  sceneViews:{isClassic:()=>false,getSelection:()=>({view:'cantina'}),getCamera:()=>view,getAnchor(account,id){counts.anchor++;return contexts.get(account+':'+id);}},
  camera:view,cantinaLabels:records.slice(0,8),cantinaExtraLabels:records.slice(8),cantinaHoverLabels:gate,
  cantinaReservedAt:0,cantinaLabelSizes:new WeakMap(),innerWidth:1280,innerHeight:800,wanderingActors:new Map(),
  skipInactiveCantinaCaption,placeCantinaHeadLabel,applyCantinaCaptionPlacement,
  projectCantinaCaption(...args){counts.projection++;return projectCantinaCaption(...args);}};
 vm.createContext(state);vm.runInContext(source.slice(start,end),state);
 const layout=(now,current=true)=>vm.runInContext(`layoutCantinaCaptions(${now},${current})`,state);
 const expected=item=>{
  const p=originalProjection(contexts.get(item.anchor.userData.allyCode+':'+item.anchor.userData.actorId),view),account=Boolean(item.element.dataset.cantinaAccount),placed=placeCantinaHeadLabel({x:(p.x*.5+.5)*1280,y:(-p.y*.5+.5)*800,width:account?180:120,height:account?92:18,offscreen:p.z< -1||p.z>1||Math.abs(p.x)>1||Math.abs(p.y)>1},{width:1280,height:800});
  return {left:Math.round(placed.x)+'px',top:Math.round(placed.y)+'px'};
 };
 layout(1);
 assert.deepEqual(counts,{projection:8,query:16,anchor:8,walk:0});
 for(const item of records.slice(0,8)){assert.equal(item.element.hidden,false);assert.deepEqual(item.element.style,expected(item));}
 for(const item of records.slice(8))assert.equal(item.element.hidden,true);
 counts.walk=0;
 const hovered=records[20];hovered.anchor.position.x+=.6;hovered.anchor.updateMatrixWorld(true);gate.setHovered(hovered);
 assert.equal(hovered.element.hidden,true);assert.deepEqual(hovered.reveals,[]);
 layout(2);
 assert.deepEqual(counts,{projection:17,query:34,anchor:17,walk:0});
 assert.equal(hovered.element.hidden,false);assert.deepEqual(hovered.reveals,[expected(hovered)]);
 gate.clear();layout(3);assert.equal(hovered.element.hidden,true);assert.equal(counts.projection,25);assert.equal(counts.query,50);
 counts.walk=0;layout(4,false);assert.equal(counts.walk,8,'an unrendered Modern frame retains safe ancestor-refresh fallback');
});

test('actual caption loop creates and corrects Modern note text without replacing unchanged text children',()=>{
 const source=readFileSync(new URL('../main.js',import.meta.url),'utf8'),start=source.indexOf('function layoutCantinaCaptions('),end=source.indexOf('\nfunction savedCantinaRoster',start);
 assert.ok(start>=0&&end>start);
 const contexts=new Map(),view=camera(),records=[],projections=[];let creations=0;
 function makeNote(initial=''){
  const note={style:{},hidden:true,writes:0,child:{text:initial}};
  Object.defineProperty(note,'textContent',{get:()=>note.child.text,set:value=>{note.writes++;note.child={text:value};}});
  return note;
 }
 for(let index=0;index<3;index++){
  const context=actor(index);context.anchor.userData.modelMissing=index===0;
  let note=index===1?makeNote('Old text'):null;
  const identity={append(value){note=value;}};
  const element={hidden:true,dataset:index<2?{cantinaAccount:String(index+1)}:{},style:{left:'-1000px',top:'-1000px'},
   querySelectorAll(){return [];},querySelector(selector){if(selector==='.cantinamodernnote')return note;assert.equal(selector,'.cantinaidentity');return identity;}};
  contexts.set(context.anchor.userData.allyCode+':'+context.anchor.userData.actorId,context);
  records.push({element,anchor:context.anchor,head:context.head,line:{hidden:true},note:()=>note});
 }
 const gate=createCantinaHoverLabels({records,deferExtraReveal:true});
 const state={privacyEnabled:()=>false,$:()=>({open:false}),manualBattleActive:false,clearCantinaHover:()=>gate.clear(),
  sceneViews:{isClassic:()=>false,getSelection:()=>({view:'cantina'}),getCamera:()=>view,getAnchor:(account,id)=>contexts.get(account+':'+id)},
  document:{createElement(tag){assert.equal(tag,'span');creations++;return makeNote();}},camera:view,
  cantinaLabels:records.slice(0,2),cantinaExtraLabels:records.slice(2),cantinaHoverLabels:gate,
  cantinaReservedAt:0,cantinaLabelSizes:new WeakMap(),innerWidth:1280,innerHeight:800,wanderingActors:new Map(),
  skipInactiveCantinaCaption,placeCantinaHeadLabel,applyCantinaCaptionPlacement,
  projectCantinaCaption(context,presentationCamera,current){projections.push([context.anchor.userData.actorId,current]);return projectCantinaCaption(context,presentationCamera,current);}};
 vm.createContext(state);vm.runInContext(source.slice(start,end),state);
 const layout=now=>vm.runInContext(`layoutCantinaCaptions(${now},true)`,state);
 const snapshot=()=>records.map(item=>({hidden:item.element.hidden,style:{...item.element.style},dataset:{...item.element.dataset},lineHidden:item.line.hidden,note:item.note()?{text:item.note().textContent,hidden:item.note().hidden}:null}));
 layout(1);
 assert.equal(creations,1,'only the missing active note is created');
 assert.equal(records[0].note().textContent,'Portrait only');assert.equal(records[0].note().hidden,false);
 assert.equal(records[1].note().textContent,'Portrait only');assert.equal(records[1].note().hidden,true);
 assert.equal(records[2].note(),null,'inactive extras still skip all decoration work');
 for(const item of records.slice(0,2)){
  const p=originalProjection(contexts.get(item.anchor.userData.allyCode+':'+item.anchor.userData.actorId),view);
  const placed=placeCantinaHeadLabel({x:(p.x*.5+.5)*1280,y:(-p.y*.5+.5)*800,width:180,height:92,offscreen:p.z< -1||p.z>1||Math.abs(p.x)>1||Math.abs(p.y)>1},{width:1280,height:800});
  assert.equal(item.element.hidden,false);assert.deepEqual(item.element.style,{left:Math.round(placed.x)+'px',top:Math.round(placed.y)+'px'});
  assert.equal(item.note().writes,1);
 }
 const visible=snapshot(),children=records.slice(0,2).map(item=>item.note().child);
 layout(2);
 assert.deepEqual(snapshot(),visible);
 for(const [index,item] of records.slice(0,2).entries()){assert.equal(item.note().writes,1);assert.equal(item.note().child,children[index],'unchanged text keeps its child identity');}
 records[0].note().textContent='External replacement';
 const externalChild=records[0].note().child;
 layout(3);
 assert.equal(records[0].note().textContent,'Portrait only');assert.equal(records[0].note().writes,3);
 assert.notEqual(records[0].note().child,externalChild);assert.equal(records[1].note().writes,1);
 assert.deepEqual(snapshot(),visible);
 assert.deepEqual(projections,Array.from({length:3},()=>[['actor-0',true],['actor-1',true]]).flat(),'every active caption is still projected on every frame');
 assert.equal(creations,1);
});
