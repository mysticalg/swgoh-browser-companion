// Minimal reference interpreter for the original straight-line ps_4_0 programs.
// Test-only. It does not generate assets or replace the runtime GLSL program.
export function evaluateNativePixelAssembly(assembly,{textures,constantBuffers}){
 const registers=new Map();
 const axes='xyzw';
 function read(token){
  if(token.startsWith('-'))return read(token.slice(1)).map(v=>-v);
  if(token.startsWith('l(')){const values=token.slice(2,-1).split(',').map(Number);return values.length===1?Array(4).fill(values[0]):values;}
  const match=/^(r\d+|cb\d+\[\d+\])(?:\.([xyzw]+))?$/.exec(token);
  if(!match)throw new Error('Unsupported reference operand '+token);
  const value=match[1].startsWith('cb')?constantBuffers[match[1]]:registers.get(match[1]);
  if(!value)throw new Error('Uninitialized native reference register '+token);
  const swizzle=match[2]||axes;return Array.from({length:4},(_,i)=>value[axes.indexOf(swizzle.length===1?swizzle:swizzle[i])]);
 }
 function store(token,value){const [name,mask=axes]=token.split('.'),dest=registers.get(name)||[0,0,0,0];for(const axis of mask)dest[axes.indexOf(axis)]=value[axes.indexOf(axis)];registers.set(name,dest);}
 let instructions=0;
 for(const line of assembly.split(/\r?\n/)){
  const text=line.trim();if(!text||text.startsWith('//')||text.startsWith('dcl_')||text==='ps_4_0')continue;
  if(text==='ret')break;
  const space=text.indexOf(' '),op=text.slice(0,space),tokens=text.slice(space+1).match(/l\([^)]*\)|[^,\s]+/g);
  if(!['sample','mul','add','mad'].includes(op))throw new Error('Unsupported native reference opcode '+op);
  if(op==='sample'){
   const resource=tokens[2].split('.')[0],value=textures[resource];if(!value)throw new Error('Missing reference texture '+resource);store(tokens[0],value);
  }else{
   const a=read(tokens[1]),b=read(tokens[2]),c=op==='mad'?read(tokens[3]):null;
   store(tokens[0],a.map((v,i)=>op==='add'?v+b[i]:v*b[i]+(c?c[i]:0)));
  }
  instructions++;
 }
 if(!registers.has('o0'))throw new Error('Native reference pixel program produced no output');
 return {rgba:registers.get('o0'),instructions};
}
