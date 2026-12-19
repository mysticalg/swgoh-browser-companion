import test from 'node:test';import assert from 'node:assert/strict';
import {layoutSchoolPhoto,layoutResponsiveSchoolPhoto} from '../roster-room/layout.js';

const rows=Array.from({length:214},(_,i)=>({definition:'U'+String(i).padStart(3,'0'),measured:true,side:i<123?'light':i===123?'neutral':'dark',
  height:.8+i%20*.07,radius:1.5+i%4*.1,bounds:{min:[-.22-i%3*.03,-.01,-.35-i%4*.1],max:[.25+i%4*.04,1+i%20*.07,1.1+i%4*.1]}}));
function separated(a,b){const A=a.envelope,B=b.envelope;return a.x+A.maxX<=b.x+B.minX+1e-10||b.x+B.maxX<=a.x+A.minX+1e-10||a.z+A.maxZ<=b.z+B.minZ+1e-10||b.z+B.maxZ<=a.z+A.minZ+1e-10;}
test('compact posed envelopes preserve all214 identities, full held props and shortest-front order without intersections',()=>{
  for(const viewport of[{width:980,height:620},{width:1920,height:1080},{width:390,height:740}]){
    const layout=layoutResponsiveSchoolPhoto(rows,viewport),placed=Object.values(layout.placements);assert.equal(placed.length,214);
    for(const a of placed)for(const b of placed){if(a.definition!==b.definition)assert(separated(a,b),a.definition+' intersects '+b.definition);if(a.side===b.side&&a.row<b.row)assert(a.height<=b.height);}
    for(const row of rows){const p=layout.placements[row.definition];assert.equal(p.envelope.minZ,row.bounds.min[2]);assert.equal(p.envelope.maxZ,row.bounds.max[2]);assert.equal(p.height,row.height);assert.equal(p.radius,row.radius);}
  }
});
test('long forward props do not manufacture broad shoulders, and exact body envelopes touch without scaling',()=>{
  const sample=rows.slice(0,2).map((row,i)=>({...row,definition:'A'+i,height:2,radius:3,bounds:{min:[-.25,0,-.2],max:[.25,2,3]}}));
  const precise=layoutSchoolPhoto(sample),circular=layoutSchoolPhoto(sample.map(({bounds,...row})=>row));
  assert(Math.abs(precise.placements.A1.x-precise.placements.A0.x-.5)<1e-10);
  assert(precise.groups.light.width<circular.groups.light.width*.2);
  assert.equal(precise.placements.A0.envelope.maxZ,3);
  assert.equal(circular.placements.A0.envelope.source,'inclusive-radius');
});
test('row staggering uses measured cells, is deterministic and never changes source scale/props',()=>{
  const before=structuredClone(rows),a=layoutSchoolPhoto(rows,{maxColumns:6}),b=layoutSchoolPhoto([...rows].reverse(),{maxColumns:6});
  assert.deepEqual(a,b);assert.deepEqual(rows,before);
  const line=Object.values(a.placements).filter(p=>p.side==='light'&&p.row===1),first=Object.values(a.placements).filter(p=>p.side==='light'&&p.row===0);
  const midpoint=r=>(Math.min(...r.map(p=>p.x+p.envelope.minX))+Math.max(...r.map(p=>p.x+p.envelope.maxX)))/2;
  assert(midpoint(line)>midpoint(first));
});

test('verified body edges touch while full weapon geometry remains in framing and row depth',()=>{
 const sample=rows.slice(0,2).map((r,i)=>({...r,definition:'B'+i,height:2,radius:3,bounds:{min:[-2,0,-.5],max:[2,2,3]},bodyBounds:{verified:true,min:[-.3,0,-.2],max:[.3,2,.2]}}));
 const l=layoutSchoolPhoto(sample),a=l.placements.B0,b=l.placements.B1;
 assert(Math.abs((a.x+.3)-(b.x-.3))<1e-10);assert.equal(a.envelope.minZ,-.5);assert.equal(a.envelope.maxZ,3);
 assert(l.bounds.min[0]<=a.x-2);assert(l.bounds.max[0]>=b.x+2);assert.equal(a.height,2);
 assert.throws(()=>layoutSchoolPhoto(sample.map(r=>({...r,bodyBounds:{...r.bodyBounds,verified:false}}))),/Verified measured body/);
});
