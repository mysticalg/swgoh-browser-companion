// Independent, bounded replay of the selected original shader837 DXBC tokens.
// No assembly text or translated GLSL is consumed. This is a numeric instruction
// oracle, not a rasterizer: the caller supplies the actual texture sampling rule.
const nodeCrypto=globalThis.process?.versions?.node?await import('node:crypto'):null;

export const PLANET837_PROGRAMS=Object.freeze({
 vertex:Object.freeze({blob:2,bytes:2864,sha256:'c3d6be866d5b076527bc45f6e17fed20aaa55e239ca8625862f3c9658514c57e'}),
 fragment:Object.freeze({blob:6,bytes:3096,sha256:'c907b92c6a661ed4651ea9e243fe557190cae24b0396506b5d09fec5ad732f27'})
});
const OPS=new Map([
 [0,['add',3]],[14,['div',3]],[16,['dp3',3]],[17,['dp4',3]],
 [25,['exp',2]],[26,['frc',2]],[29,['ge',3]],[47,['log',2]],
 [50,['mad',4]],[51,['min',3]],[52,['max',3]],[54,['mov',2]],
 [55,['movc',4]],[56,['mul',3]],[62,['ret',0]],[65,['round_ni',2]],
 [68,['rsq',2]],[69,['sample',4]]
]);
const DECLARATIONS=new Map([[88,'resource'],[89,'constantbuffer'],[90,'sampler'],
 [95,'input'],[97,'input_siv'],[98,'input_ps'],[100,'input_ps_siv'],
 [101,'output'],[103,'output_siv'],[104,'temps']]);
const TYPES=new Map([[0,'r'],[1,'v'],[2,'o'],[4,'literal'],[6,'s'],[7,'t'],[8,'cb'],[13,'null']]);
const f=Math.fround,cast=new DataView(new ArrayBuffer(4));
export function planet837FloatFromBits(bits){cast.setUint32(0,bits>>>0,true);return cast.getFloat32(0,true);}
export function planet837FloatBits(value){cast.setFloat32(0,value,true);return cast.getUint32(0,true);}
export function planet837LiteralText(bits){
 const n=planet837FloatFromBits(bits);
 if(!Number.isFinite(n))throw Error('Nonfinite shader literal needs an explicit bit representation');
 if(Object.is(n,-0))return '-0.0';
 const text=String(n);return /[.eE]/.test(text)?text:text+'.0';
}
const freeze=value=>{if(value&&typeof value==='object'){for(const v of Object.values(value))freeze(v);Object.freeze(value);}return value;};
const fail=message=>{throw Error('Planet837 DXBC: '+message);};

function operand(words,cursor,end){
 if(cursor.i>=end)fail('truncated operand');
 const token=words[cursor.i++],components=token&3,selection=(token>>>2)&3,type=TYPES.get((token>>>12)&255),dimensions=(token>>>20)&3;
 if(!type)fail('unsupported operand register type '+((token>>>12)&255));
 if(components===3)fail('variable component count');
 let modifier=0,extended=Boolean(token>>>31);
 while(extended){
  if(cursor.i>=end)fail('truncated extended operand');
  const extra=words[cursor.i++];extended=Boolean(extra>>>31);
  if((extra&63)!==1||modifier)fail('unsupported extended operand');
  modifier=(extra>>>6)&255;if(modifier>3||(extra&0x7fffc000))fail('unsupported operand modifier');
 }
 const indices=[];
 for(let d=0;d<dimensions;d++){
  if(((token>>>(22+3*d))&7)!==0)fail('relative or 64-bit indexing is outside selected programs');
  if(cursor.i>=end)fail('truncated register index');indices.push(words[cursor.i++]);
 }
 let mask=[],swizzle=[];
 if(components===1){mask=[0];swizzle=[0,0,0,0];}
 else if(components===2){
  if(selection===0){mask=[0,1,2,3].filter(i=>token&(1<<(4+i)));swizzle=[0,1,2,3];}
  else if(selection===1)swizzle=[0,1,2,3].map(i=>(token>>>(4+2*i))&3);
  else if(selection===2)swizzle=Array(4).fill((token>>>4)&3);
  else fail('unsupported component selection');
 }
 let literalBits;
 if(type==='literal'){
  if(dimensions||![1,2].includes(components))fail('unsupported immediate32 layout');
  const count=components===1?1:4;if(cursor.i+count>end)fail('truncated immediate32');
  literalBits=Array.from(words.slice(cursor.i,cursor.i+count));cursor.i+=count;
  if(count===1)swizzle=[0,0,0,0];
 }
 const expected=type==='cb'?2:['r','v','o','s','t'].includes(type)?1:0;
 if(dimensions!==expected)fail('unexpected register index dimensions');
 const name=type==='literal'?'literal':type==='null'?'null':type==='cb'?`cb${indices[0]}[${indices[1]}]`:type+indices[0];
 return {type,name,indices,components,selection,mask,swizzle,modifier,...(literalBits?{literalBits}:{}),token};
}

/** Decode only the two admitted source programs. All data is copied and frozen. */
function decodeWithHash(bytes,{stage}={},sha256){
 if(!(bytes instanceof Uint8Array))throw TypeError('DXBC bytes must be a Uint8Array');
 const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength),u32=at=>{
  if(at<0||at+4>bytes.byteLength)fail('truncated container');return view.getUint32(at,true);
 },fourcc=at=>String.fromCharCode(...bytes.subarray(at,at+4));
 if(bytes.byteLength<36||fourcc(0)!=='DXBC'||u32(24)!==bytes.byteLength)fail('invalid container');
 const matched=Object.entries(PLANET837_PROGRAMS).find(([,p])=>p.sha256===sha256&&p.bytes===bytes.byteLength);
 if(!matched)fail('source SHA256 is not selected VS2 or PS6');
 const selectedStage=matched[0];if(stage!==undefined&&stage!==selectedStage)fail('requested stage does not match selected source');
 const count=u32(28);if(count>32||32+4*count>bytes.byteLength)fail('invalid chunk table');
 let shader;
 for(let i=0;i<count;i++){
  const offset=u32(32+i*4),length=u32(offset+4),name=fourcc(offset);
  if(offset<32+4*count||offset+8+length>bytes.byteLength)fail('invalid chunk range');
  if(name==='SHDR'||name==='SHEX'){
   if(shader||length%4)fail('invalid shader chunk');
   shader=Uint32Array.from({length:length/4},(_,i)=>u32(offset+8+i*4));
  }
 }
 if(!shader||shader.length<2||shader[1]!==shader.length)fail('missing or truncated shader');
 if(shader[0]!== (selectedStage==='vertex'?0x00010040:0x00000040))fail('source shader stage/model mismatch');
 const declarations=[],instructions=[];
 for(let at=2;at<shader.length;){
  const token=shader[at],opcode=token&0x7ff,length=(token>>>24)&127,end=at+length;
  if(token>>>31||!length||end>shader.length)fail('invalid or extended instruction');
  const cursor={i:at+1};
  if(DECLARATIONS.has(opcode)){
   const kind=DECLARATIONS.get(opcode),operands=kind==='temps'?[]:[operand(shader,cursor,end)];
   declarations.push({kind,opcode,token,wordOffset:at,operands,data:Array.from(shader.slice(cursor.i,end))});
  }else{
   const definition=OPS.get(opcode);if(!definition)fail('unsupported opcode '+opcode);
   const [op,arity]=definition,operands=Array.from({length:arity},()=>operand(shader,cursor,end));
   if(cursor.i!==end)fail('unexpected instruction payload for '+op);
   const saturate=Boolean(token&0x2000);
   if(saturate&&['ret','ge','movc','sample'].includes(op))fail('unsupported saturated instruction');
   if(op!=='ret'){
    const dst=operands[0];if(!['r','o'].includes(dst.type)||!dst.mask.length||dst.modifier||dst.selection!==0)fail('unsupported destination');
   }
   if(op==='sample'&&(operands[2].type!=='t'||operands[3].type!=='s'))fail('unsupported sample registers');
   instructions.push({op,opcode,saturate,operands,wordOffset:at,token});
  }
  at=end;
 }
 if(instructions.at(-1)?.op!=='ret'||instructions.slice(0,-1).some(i=>i.op==='ret'))fail('selected program must be straight-line with one final ret');
 return freeze({stage:selectedStage,source:{...matched[1],sha256},model:'4_0',declarations,instructions});
}

export function decodePlanet837Dxbc(bytes,options={}){
 if(!(bytes instanceof Uint8Array))throw TypeError('DXBC bytes must be a Uint8Array');
 if(!nodeCrypto)throw Error('Use compilePlanet837BrowserOracle for WebCrypto source admission');
 return decodeWithHash(bytes,options,nodeCrypto.createHash('sha256').update(bytes).digest('hex'));
}

// Arithmetic policy: f32 register inputs and one f32 rounding at each instruction
// result. MAD/dot use JS double intermediates, not a claim about a driver's FMA,
// reduction ordering or denormal handling. log/exp/rsq use JS transcendentals then
// f32; GPU approximate instructions require a declared numeric tolerance. Literal
// words, moves, comparison masks and MOVC selections retain their original bits.
function execute(program,{inputs={},cb={},sample,trace}={}){
 const registers=new Map(),outputs=new Map();
 const external=(source,name)=>{
  const row=source[name];if(!row||row.length!==4)throw Error('Planet837 oracle missing four-lane register '+name);
  return Array.from(row,n=>{if(typeof n!=='number')throw TypeError('Planet837 register lanes must be numbers');return planet837FloatBits(n);});
 };
 const read=op=>{
  let row;
  if(op.type==='literal')row=op.literalBits;
  else if(op.type==='cb')row=external(cb,op.name);
  else if(op.type==='v'){
   if(!registers.has(op.name))registers.set(op.name,external(inputs,op.name));row=registers.get(op.name);
  }else row=registers.get(op.name);
  if(!row)throw Error('Planet837 oracle read before write: '+op.name);
  return op.swizzle.map(i=>{
   let bits=row[i]>>>0;if(op.modifier===2||op.modifier===3)bits=(bits&0x7fffffff)>>>0;
   if(op.modifier===1||op.modifier===3)bits=(bits^0x80000000)>>>0;return bits;
  });
 };
 const write=(dst,bits)=>{
  const row=registers.get(dst.name)||[0,0,0,0];for(const lane of dst.mask)row[lane]=bits[lane]>>>0;
  registers.set(dst.name,row);if(dst.type==='o')outputs.set(dst.name,row);
 };
 for(const instruction of program.instructions){
  const {op,operands:o,saturate}=instruction;if(op==='ret')break;
  let result;
  if(op==='mov')result=read(o[1]);
  else if(op==='movc'){
   const a=read(o[1]),b=read(o[2]),c=read(o[3]);result=a.map((v,i)=>v!==0?b[i]:c[i]);
  }else if(op==='sample'){
   if(typeof sample!=='function')throw Error('Planet837 oracle requires a texture sampling callback');
   const uv=read(o[1]).map(planet837FloatFromBits),sampled=sample(o[2].indices[0],uv[0],uv[1],o[3].indices[0]);
   if(!sampled||sampled.length!==4)throw Error('Planet837 sample must return four numeric lanes');
   const bits=Array.from(sampled,n=>{if(typeof n!=='number')throw TypeError('Planet837 sample lanes must be numbers');return planet837FloatBits(n);});
   result=o[2].swizzle.map(i=>bits[i]);
  }else{
   const a=read(o[1]).map(planet837FloatFromBits),b=o[2]?read(o[2]).map(planet837FloatFromBits):null,c=o[3]?read(o[3]).map(planet837FloatFromBits):null;
   if(op==='ge')result=a.map((v,i)=>v>=b[i]?0xffffffff:0);
   else {
    let values;
    if(op==='dp3'||op==='dp4'){
     let sum=a[0]*b[0];for(let i=1;i<(op==='dp3'?3:4);i++)sum+=a[i]*b[i];values=Array(4).fill(sum);
    }else values=a.map((v,i)=>{
     switch(op){case'add':return v+b[i];case'div':return v/b[i];case'mul':return v*b[i];
      case'mad':return v*b[i]+c[i];case'min':return Number.isNaN(v)?b[i]:Number.isNaN(b[i])?v:Math.min(v,b[i]);
      case'max':return Number.isNaN(v)?b[i]:Number.isNaN(b[i])?v:Math.max(v,b[i]);
      case'exp':return 2**v;case'log':return Math.log2(v);case'rsq':return 1/Math.sqrt(v);
      case'frc':return v-Math.floor(v);case'round_ni':return Math.floor(v);default:throw Error('Unimplemented admitted opcode '+op);}
    });
    result=values.map(planet837FloatBits);
   }
  }
  if(saturate)result=result.map(bits=>{const n=planet837FloatFromBits(bits);return planet837FloatBits(Number.isNaN(n)?0:Math.min(1,Math.max(0,n)));});
  write(o[0],result);
  if(trace)trace(instruction,freeze({bits:[...registers.get(o[0].name)],value:registers.get(o[0].name).map(planet837FloatFromBits)}));
 }
 return Object.fromEntries([...outputs].map(([name,row])=>[name,row.map(planet837FloatFromBits)]));
}

/** The source program is shared immutably; every invocation owns its registers. */
export function compilePlanet837Oracle(bytes,options={}){
 const program=decodePlanet837Dxbc(bytes,options);
 return Object.freeze({program,execute:state=>execute(program,state)});
}

/** Browser fixture entry; the same decoder/VM, with browser-native source hash. */
export async function compilePlanet837BrowserOracle(bytes,options={}){
 if(!(bytes instanceof Uint8Array))throw TypeError('DXBC bytes must be a Uint8Array');
 const owned=new Uint8Array(bytes),digest=await globalThis.crypto.subtle.digest('SHA-256',owned);
 const sha256=[...new Uint8Array(digest)].map(v=>v.toString(16).padStart(2,'0')).join('');
 const program=decodeWithHash(owned,options,sha256);
 return Object.freeze({program,execute:state=>execute(program,state)});
}
