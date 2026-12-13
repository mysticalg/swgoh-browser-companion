// Independent typed-vector-register replay of the PINNED original D3D programs.
// Integer indexing/masks retain raw bits; FP rounds each instruction to f32.
const f=Math.fround,tmp=new DataView(new ArrayBuffer(4)),bits=n=>{tmp.setFloat32(0,n,true);return tmp.getUint32(0,true);},float=n=>{tmp.setUint32(0,n>>>0,true);return tmp.getFloat32(0,true);};
export function executeMinimap(assembly,{inputs={},cb={},sample}={}){
 const regs=Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,v.map(bits)])),out={};
 const vector=(operand,integer=false)=>{
  let text=operand.trim(),negative=false,absolute=false;if(text.startsWith('-')){negative=true;text=text.slice(1);}if(text.startsWith('|')){absolute=true;text=text.slice(1,-1);}let values;
  if(text.startsWith('l(')){values=text.slice(2,-1).split(',').map(v=>{v=v.trim();return v.startsWith('0x')?Number.parseInt(v,16)>>>0:integer?Number(v)>>>0:bits(Number(v));});}
  else{const match=/^(cb\d+\[[^\]]+\]|[rov]\d+)(?:\.([xyzw]+))?$/.exec(text);if(!match)throw Error('Unsupported original operand '+text);let base=match[1],row;if(base.startsWith('cb')){base=base.replace(/\[(r\d+)\.([xyzw])\s*\+\s*(\d+)\]/,(_,r,c,n)=>'['+((regs[r]['xyzw'.indexOf(c)]|0)+Number(n))+']');row=cb[base]?.map(bits);}else row=regs[base];if(!row)throw Error('Missing original register '+base);values=(match[2]||'xyzw').split('').map(c=>row['xyzw'.indexOf(c)]);}
  if(values.length===1)values=Array(4).fill(values[0]);return Array.from({length:4},(_,i)=>{let v=values[i%values.length];if(integer)return v>>>0;v=float(v);if(absolute)v=Math.abs(v);return f(negative?-v:v);});
 };
 const put=(dst,v,raw=false)=>{if(dst==='null')return;const[,name,mask='xyzw']=/^([ro]\d+)(?:\.([xyzw]+))?$/.exec(dst),row=regs[name]??=[0,0,0,0];for(const c of mask){const i='xyzw'.indexOf(c);row[i]=raw?v[i]>>>0:bits(v[i]);}if(name.startsWith('o'))out[name]=row.map(float);};
 for(const raw of assembly.split(/\r?\n/)){
  const line=raw.trim();if(!line||line.startsWith('//')||line.startsWith('dcl_')||/^[vp]s_/.test(line))continue;if(line==='ret')break;
  const space=line.indexOf(' '),op=line.slice(0,space),args=line.slice(space+1).split(/,\s*(?![^()]*\))/),kind=op.replace('_sat',''),sat=op.endsWith('_sat');let result,rawResult=false;
  if(kind==='sample'){const uv=vector(args[1]);result=sample(Number(/^t(\d+)/.exec(args[2])[1]),uv[0],uv[1]);}
  else if(kind==='sincos'){const a=vector(args[2]);put(args[0],a.map(Math.sin));put(args[1],a.map(Math.cos));continue;}
  else if(['ftoi','ishl','iadd','and','ge'].includes(kind)){
   if(kind==='ge'){const a=vector(args[1]),b=vector(args[2]);result=a.map((v,i)=>v>=b[i]?0xffffffff:0);}
   else if(kind==='ftoi')result=vector(args[1]).map(v=>Math.trunc(v)>>>0);
   else{const a=vector(args[1],true),b=vector(args[2],true);result=a.map((v,i)=>kind==='ishl'?v<<(b[i]&31):kind==='and'?v&b[i]:(v+b[i])>>>0);}
   rawResult=true;
  }else{const a=vector(args[1]),b=args[2]?vector(args[2]):null,c=args[3]?vector(args[3]):null;
   switch(kind){case'mov':result=a;break;case'add':result=a.map((v,i)=>v+b[i]);break;case'mul':result=a.map((v,i)=>v*b[i]);break;case'mad':result=a.map((v,i)=>f(v*b[i])+c[i]);break;case'div':result=a.map((v,i)=>v/b[i]);break;case'dp3':result=Array(4).fill(f(f(a[0]*b[0])+f(a[1]*b[1]))+f(a[2]*b[2]));break;case'rsq':result=a.map(v=>1/Math.sqrt(v));break;case'log':result=a.map(Math.log2);break;case'exp':result=a.map(v=>2**v);break;case'frc':result=a.map(v=>v-Math.floor(v));break;case'round_ni':result=a.map(Math.floor);break;case'movc':{const condition=vector(args[1],true);result=b.map((v,i)=>condition[i]?v:c[i]);break;}default:throw Error('Unimplemented original opcode '+kind);}
  }
  if(sat&&!rawResult)result=result.map(v=>Math.min(1,Math.max(0,v)));put(args[0],result,rawResult);
 }return out;
}
