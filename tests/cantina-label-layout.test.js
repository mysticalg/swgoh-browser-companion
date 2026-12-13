import test from 'node:test';
import assert from 'node:assert/strict';
import {layoutCantinaLabels} from '../cantina-label-layout.js';

const intersects=(a,b)=>a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top;
const rect=value=>({left:value.left??value.x,top:value.top??value.y,right:value.right??value.x+value.width,bottom:value.bottom??value.y+value.height});
function verify(labels,result,{width,height,reserved=[]}){
 const visible=Object.values(result).filter(p=>!p.hidden),accounts=new Set();
 for(const placement of visible){
  const input=labels.find(l=>String(l.id)===placement.id);assert.deepEqual(placement.anchor,{x:input.x,y:input.y});assert.equal(placement.x-input.width/2,placement.box.left);assert.equal(placement.y-input.height,placement.box.top);assert.ok(Math.abs(placement.box.right-placement.box.left-input.width)<1e-8);assert.ok(Math.abs(placement.box.bottom-placement.box.top-input.height)<1e-8);
  assert.ok(placement.box.left>=0&&placement.box.right<=width&&placement.box.top>=0&&placement.box.bottom<=height,JSON.stringify(placement));assert.ok(!accounts.has(placement.accountId));accounts.add(placement.accountId);
  for(const obstacle of reserved)assert.ok(!intersects(placement.box,rect(obstacle)),JSON.stringify({placement,obstacle}));
  assert.ok(placement.lineStart.x>=placement.box.left&&placement.lineStart.x<=placement.box.right&&placement.lineStart.y>=placement.box.top&&placement.lineStart.y<=placement.box.bottom);
  assert.ok(placement.lineStart.x===placement.box.left||placement.lineStart.x===placement.box.right||placement.lineStart.y===placement.box.top||placement.lineStart.y===placement.box.bottom);
  assert.ok(placement.searchAttempts<=227);
 }
 for(let i=0;i<visible.length;i++)for(let j=i+1;j<visible.length;j++)assert.ok(!intersects(visible[i].box,visible[j].box),JSON.stringify([visible[i],visible[j]]));
 return visible;
}
const reservations=(width,height)=>[
 {x:width-308,y:8,width:300,height:110},
 {x:8,y:155,width:188,height:160},
 {left:8,top:height-144,right:260,bottom:height-8},
 {x:width/2-198,y:height-68,width:396,height:60},
];
const clustered=(width,height,count=7)=>Array.from({length:count},(_,i)=>({id:'actor-'+i,accountId:'account-'+i,x:width*.77+(i%3)*8,y:height*.57+Math.floor(i/3)*8,width:170,height:66}));

test('seven clustered account representatives fit desktop viewports without caption/control overlap and preserve exact actor anchors',()=>{
 for(const [width,height] of [[1280,720],[980,620],[1920,1080]]){
  const labels=clustered(width,height),snapshot=structuredClone(labels),options={width,height,reserved:reservations(width,height)},result=layoutCantinaLabels(labels,options),visible=verify(labels,result,options);assert.deepEqual(labels,snapshot);
  assert.equal(visible.length,7,JSON.stringify(result));assert.ok(visible.every(p=>Math.hypot(p.offset.x,p.offset.y)<440));
  assert.deepEqual(layoutCantinaLabels([...labels].reverse(),options),result);
 }
});

test('the lower-left representative moves away from menu controls, top/side actors clamp fully inside and leaders end on the caption boundary',()=>{
 const options={width:1280,height:720,reserved:reservations(1280,720)},labels=[
  {id:'HandSolo',accountId:'one',x:125,y:630,width:174,height:72},
  {id:'top',accountId:'two',x:10,y:20,width:174,height:72},
  {id:'right',accountId:'three',x:1279,y:420,width:174,height:72},
 ];
 const result=layoutCantinaLabels(labels,options);assert.equal(verify(labels,result,options).length,3);assert.ok(result.HandSolo.y<options.reserved[2].top||result.HandSolo.box.left>=options.reserved[2].right);assert.notDeepEqual(result.HandSolo.anchor,result.HandSolo.lineStart);
});

test('previous offsets remain stable through small movement and repair small conflicts without jumping to another actor',()=>{
 const options={width:1280,height:720,reserved:[]},labels=clustered(1280,720),initial=layoutCantinaLabels(labels,options);
 const shifted=labels.map(label=>({...label,x:label.x+.4,y:label.y+.3})),next=layoutCantinaLabels(shifted,{...options,previous:initial});assert.equal(verify(shifted,next,options).length,7);
 for(const label of shifted){const old=initial[label.id],current=next[label.id];assert.ok(Math.abs(old.offset.x-current.offset.x)<1e-8);assert.ok(Math.abs(old.offset.y-current.offset.y)<1e-8);}
 const independentlyMoving=shifted.map((label,i)=>({...label,x:label.x+(i%2?.35:-.35),y:label.y+(i%3?.25:-.25)})),third=layoutCantinaLabels(independentlyMoving,{...options,previous:next});assert.equal(verify(independentlyMoving,third,options).length,7);
 for(const label of independentlyMoving)assert.ok(Math.hypot(third[label.id].x-next[label.id].x,third[label.id].y-next[label.id].y)<12,JSON.stringify({old:next[label.id],next:third[label.id]}));
});

test('one stable caption per account prefers its explicit representative and cannot reuse another account previous offset',()=>{
 const labels=[{id:'extra',accountId:'one',x:250,y:400,width:160,height:70},{id:'representative',accountId:'one',role:'account',x:600,y:400,width:160,height:70},{id:'other',accountId:'two',x:850,y:400,width:160,height:70}],options={width:1280,height:720},result=layoutCantinaLabels(labels,options);
 assert.equal(result.extra.hidden,true);assert.equal(result.extra.reason,'duplicate-account');assert.equal(verify(labels,result,options).length,2);assert.equal(result.representative.anchor.x,600);
 const previous={representative:{accountId:'someone-else',offset:{x:-300,y:-200}}};assert.deepEqual(layoutCantinaLabels(labels,{...options,previous}),result);
 const duplicates=[{...labels[0],id:'ambiguous'},{...labels[2],id:'ambiguous'}];const hidden=layoutCantinaLabels(duplicates,options);assert.equal(hidden.ambiguous.hidden,true);assert.equal(hidden.ambiguous.anchor,undefined);assert.deepEqual(layoutCantinaLabels([...duplicates].reverse(),options),hidden);
 const offscreen=[{...labels[1],offscreen:true},labels[0]],notReassigned=layoutCantinaLabels(offscreen,options);assert.equal(notReassigned.representative.reason,'offscreen');assert.equal(notReassigned.extra.reason,'duplicate-account');
});

test('offscreen, hidden and malformed input never receives an invented position; invalid obstacles do not poison valid captions',()=>{
 const labels=[{id:'outside',x:-1,y:50,width:80,height:30},{id:'depth-hidden',x:20,y:30,width:80,height:30,offscreen:true},{id:'invisible',x:20,y:30,width:80,height:30,visible:false},{id:'nan',x:NaN,y:50,width:80,height:30},{id:'size',x:50,y:50,width:Infinity,height:30},{id:'valid',x:200,y:180,width:120,height:40},{id:'__proto__',x:360,y:180,width:120,height:40},null,{x:50,y:50,width:20,height:20},{id:NaN,x:1,y:2}],options={width:600,height:400,reserved:[null,{x:0,y:0,width:Infinity,height:40},{left:20,top:20,right:10,bottom:10},{x:1000,y:1000,width:20,height:20}]};
 const result=layoutCantinaLabels(labels,options);assert.equal(result.outside.hidden,true);assert.equal(result.outside.x,undefined);assert.deepEqual(result.outside.anchor,{x:-1,y:50});assert.equal(result.nan.anchor,undefined);assert.equal(result.nan.x,undefined);assert.equal(result.size.hidden,true);assert.equal(result['__proto__'].hidden,false);assert.equal(result.valid.hidden,false);assert.equal(Object.getPrototypeOf(result),null);
 assert.equal(layoutCantinaLabels(labels,{width:NaN,height:400}).valid.reason,'invalid-viewport');assert.deepEqual(Object.keys(layoutCantinaLabels(null,options)),[]);
});

test('narrow or fully reserved viewports return explicit hidden results instead of overlaps, clipping, or fabricated locations',()=>{
 for(const options of [{width:390,height:280,reserved:[]},{width:320,height:240,reserved:[{x:0,y:0,width:320,height:240}]}]){
  const labels=clustered(options.width,options.height),result=layoutCantinaLabels(labels,options);verify(labels,result,options);assert.ok(Object.values(result).some(p=>p.hidden));for(const placement of Object.values(result))if(placement.hidden){assert.ok(['insufficient-space','label-too-large'].includes(placement.reason));assert.equal(placement.x,undefined);}
 }
 const oversized=layoutCantinaLabels([{id:'large',x:150,y:100,width:500,height:80}],{width:320,height:240});assert.equal(oversized.large.reason,'label-too-large');
});

test('twelve actors have bounded deterministic search and later actors are explicitly outside caption capacity',()=>{
 const labels=clustered(1280,720,12),options={width:1280,height:720,reserved:reservations(1280,720)},result=layoutCantinaLabels(labels,options);assert.equal(verify(labels,result,options).length,12,JSON.stringify(result));assert.ok(Object.values(result).reduce((sum,p)=>sum+p.searchAttempts,0)<=12*227);
 const extra={id:'zz-extra',accountId:'zz-extra',x:30,y:400,width:100,height:40},limited=layoutCantinaLabels([...labels,extra],options);assert.equal(limited['zz-extra'].reason,'layout-capacity');const reused=layoutCantinaLabels(labels,{...options,previous:new Map(Object.entries(result))});for(const label of labels){assert.equal(reused[label.id].x,result[label.id].x);assert.equal(reused[label.id].y,result[label.id].y);}
});
