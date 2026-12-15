import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {compilePlanet837Oracle,compilePlanet837BrowserOracle,decodePlanet837Dxbc,planet837FloatBits,planet837FloatFromBits,planet837LiteralText,PLANET837_PROGRAMS} from '../tools/planet837-dxbc-oracle.mjs';

const files={vertex:new URL('./fixtures/planet837-vs2.dxbc',import.meta.url),fragment:new URL('./fixtures/planet837-ps6.dxbc',import.meta.url)};
const load=async stage=>compilePlanet837Oracle(await readFile(files[stage]),{stage});
const constants=sizes=>Object.fromEntries(sizes.flatMap((size,bank)=>Array.from({length:size},(_,row)=>[`cb${bank}[${row}]`,[0,0,0,0]])));
const vertexFixture=()=>{
 const cb=constants([14,6,46,4,21]);
 for(let i=0;i<5;i++)cb[`cb0[${i}]`]=[2,3,.125,.25];
 cb['cb0[6]']=[.25,.5,.75,0];cb['cb0[13]']=[2,0,0,0];
 cb['cb1[4]']=[0,0,4,0];cb['cb1[5]']=[1,0,0,0];cb['cb2[0]']=[0,0,1,0];
 for(let i=0;i<4;i++){
  const row=[0,0,0,0];row[i]=1;cb[`cb3[${i}]`]=[...row];cb[`cb4[${17+i}]`]=[...row];
 }
 return {cb,inputs:{v0:[0,0,0,1],v2:[0,0,1,0],v3:[.25,.75,0,0]}};
};
const fragmentFixture=()=>{
 const cb=constants([19,7]);
 cb['cb0[0]']=[1,1,0,0];cb['cb0[1]']=[1,1,0,0];cb['cb0[4]']=[1,1,0,0];
 cb['cb0[13]']=[0,1,0,0];cb['cb0[14]']=[1,1,1,0];cb['cb0[16]']=[.5,1,1,0];
 cb['cb0[17]']=[1,1,1,0];cb['cb1[6]']=[0,1,0,0];
 const inputs={v1:[.25,.5,.75,.875],v2:[.125,.25,.375,.5],v3:[.5,.625,0,0],v4:[1,1,1,0],v5:[.25,.5,0,1]};
 return {cb,inputs,sample:texture=>texture===0?[.25,.5,.75,1]:[0,0,0,0]};
};

test('admits only the exact original VS2/PS6 and independently decodes their token programs',async()=>{
 for(const stage of ['vertex','fragment']){
  const bytes=await readFile(files[stage]),program=decodePlanet837Dxbc(bytes,{stage});
  assert.equal(program.source.sha256,PLANET837_PROGRAMS[stage].sha256);
  assert.equal(program.stage,stage);assert.equal(program.model,'4_0');
  assert.equal(program.instructions.at(-1).op,'ret');assert.ok(program.instructions.length>50);
  assert.ok(Object.isFrozen(program));assert.ok(Object.isFrozen(program.instructions[0].operands));
  assert.throws(()=>decodePlanet837Dxbc(bytes,{stage:stage==='vertex'?'fragment':'vertex'}),/stage/);
  const corrupt=Buffer.from(bytes);corrupt[corrupt.length-5]^=1;
  assert.throws(()=>compilePlanet837Oracle(corrupt),/SHA256/);
 }
 assert.throws(()=>compilePlanet837Oracle(new Uint8Array(0)),/container/);
 assert.throws(()=>compilePlanet837Oracle([]),/Uint8Array/);
});

test('literal UInt32 words survive decoding instead of rounded disassembly decimals',async()=>{
 const vs=(await load('vertex')).program,ps=(await load('fragment')).program;
 const literals=program=>program.instructions.flatMap(i=>i.operands.flatMap(o=>o.literalBits||[]));
 assert.ok(literals(vs).includes(0x3ed55555)); // native 0.4166666567325592
 assert.ok(literals(vs).includes(0x3f870a3d)); // native 1.0549999475479126
 assert.ok(literals(ps).includes(0x3ecccccd)); // native 0.4000000059604645
 for(const [program,bits,value] of [[vs,0x3ed55555,.4166666567325592],[vs,0x3f870a3d,1.0549999475479126],
  [vs,0xbd6147ae,-.054999999701976776],[ps,0x3ecccccd,.4000000059604645],[ps,0x3e4ccccd,.20000000298023224]]){
  assert.ok(literals(program).includes(bits));assert.equal(planet837FloatFromBits(bits),value);
 }
 assert.notEqual(planet837FloatFromBits(0x3ed55555),Number('0.416667'));
 for(const bits of [...new Set([...literals(vs),...literals(ps)])])assert.equal(planet837FloatBits(Number(planet837LiteralText(bits))),bits);
 assert.equal(planet837LiteralText(0x80000000),'-0.0');assert.ok(Object.is(planet837FloatFromBits(0x80000000),-0));
 assert.throws(()=>planet837LiteralText(0x7f800000),/Nonfinite/);
});

test('browser WebCrypto admission uses the same pinned decoder and independent VM',async()=>{
 for(const stage of ['vertex','fragment']){
  const bytes=await readFile(files[stage]),browser=await compilePlanet837BrowserOracle(bytes,{stage}),node=compilePlanet837Oracle(bytes,{stage});
  assert.deepEqual(browser.program,node.program);
  const fixture=stage==='vertex'?vertexFixture():fragmentFixture();assert.deepEqual(browser.execute(fixture),node.execute(fixture));
  const bad=Buffer.from(bytes);bad[bad.length-5]^=1;await assert.rejects(compilePlanet837BrowserOracle(bad),/SHA256/);
 }
});

test('VS masked destinations, cb register banks and swizzles reproduce a simple native transform',async()=>{
 const oracle=await load('vertex'),fixture=vertexFixture(),out=oracle.execute(fixture);
 assert.deepEqual(out.o0,[0,0,0,1]);
 assert.deepEqual(out.o1,[.625,2.5,.625,2.5]);assert.deepEqual(out.o2,[.625,2.5,.625,2.5]);
 assert.deepEqual(out.o3,[.625,2.5,0,0]);assert.deepEqual(out.o4,[.25,.5,.75,0]);
 assert.deepEqual(out.o5,[.5,.5,0,1]);
 // Matrices are constant-buffer columns; the original token order includes W.
 fixture.cb['cb3[3]']=[2,4,8,1];fixture.cb['cb1[4]']=[2,4,12,0];
 assert.deepEqual(oracle.execute(fixture).o0,[2,4,8,1]);
});

test('PS sample instructions preserve distinct texture/sampler registers and masked arithmetic',async()=>{
 const oracle=await load('fragment'),fixture=fragmentFixture(),calls=[];
 const sample=fixture.sample;fixture.sample=(t,u,v,s)=>{calls.push({t,u,v,s});return sample(t,u,v,s);};
 const out=oracle.execute(fixture);
 assert.deepEqual(out.o0,[.25,.5,.75,1]);assert.equal(calls.length,11);
 assert.deepEqual(calls.map(({t,s})=>[t,s]),[[3,4],[1,1],[0,0],[3,4],[2,5],[4,2],[4,2],[4,2],[5,3],[6,6],[6,6]]);
 assert.deepEqual([calls[0].u,calls[0].v],[.75,.875]);
 assert.deepEqual([calls[3].u,calls[3].v],[.75,.875]);
 assert.deepEqual([calls[8].u,calls[8].v],[.375,.5]);
 assert.equal(oracle.program.instructions.find(i=>i.op==='mul'&&i.saturate).operands[0].mask[0],0);
});

test('GE retains a raw comparison mask and MOVC handles positive, negative and signed-zero alpha phases',async()=>{
 const oracle=await load('fragment');
 for(const [y,alpha] of [[0,.75],[-0,.75],[1,.75],[-1,-.25],[3,1.75],[-3,-1.25]]){
  const fixture=fragmentFixture();fixture.inputs.v5[1]=y;fixture.cb['cb0[18]'][0]=.25;
  let comparison;
  fixture.trace=(instruction,row)=>{if(instruction.op==='ge')comparison=row.bits[0];};
  assert.equal(oracle.execute(fixture).o0[3],alpha,'screen y='+y);
  assert.equal(comparison,y>=0?0xffffffff:0);
 }
});

test('source neg/absolute modifiers, saturation and Float32 writes are live every invocation',async()=>{
 const oracle=await load('fragment'),fixture=fragmentFixture();
 const before=structuredClone({inputs:fixture.inputs,cb:fixture.cb});
 const first=oracle.execute(fixture),second=oracle.execute(fixture);
 assert.deepEqual(first,second);assert.notStrictEqual(first.o0,second.o0);
 assert.deepEqual(fixture.inputs,before.inputs);assert.deepEqual(fixture.cb,before.cb);
 fixture.cb['cb0[5]'][0]=1;fixture.sample=t=>t===1?[.1,.2,.3,1]:t===3?[1,1,1,1]:[0,0,0,0];
 fixture.cb['cb0[16]'][1]=4;
 // Height threshold clips to one, selecting the zero sea color instead of base.
 assert.deepEqual(oracle.execute(fixture).o0,[0,0,0,1]);
 assert.deepEqual(first.o0,[.25,.5,.75,1]);
 const modifiers=new Set(oracle.program.instructions.flatMap(i=>i.operands.map(o=>o.modifier)));
 assert.ok(modifiers.has(1));assert.ok(modifiers.has(2));
});

test('missing source inputs/samplers fail explicitly without mutating reusable program or caller rows',async()=>{
 const vertex=await load('vertex'),fragment=await load('fragment');
 assert.throws(()=>vertex.execute({}),/missing four-lane register/);
 const fixture=fragmentFixture();delete fixture.sample;
 assert.throws(()=>fragment.execute(fixture),/sampling callback/);
 fixture.sample=()=>[1,2,3];assert.throws(()=>fragment.execute(fixture),/four numeric lanes/);
 fixture.sample=()=>[1,2,'x',4];assert.throws(()=>fragment.execute(fixture),/numbers/);
 assert.deepEqual(vertex.execute(vertexFixture()).o0,[0,0,0,1]);
});
