// Independent vector-register interpreter of the recorded native D3D assembly.
// f32 per instruction; transcendental/driver FMA bit parity is not asserted.
const f=Math.fround;
export function execute(assembly,{inputs={},cb={},sample}={}){
 const regs=Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,[...v]])),out={};
 const val=operand=>{let s=operand.trim(),negative=false,absolute=false;if(s.startsWith('-')){negative=true;s=s.slice(1);}if(s.startsWith('|')){absolute=true;s=s.slice(1,-1);}let value;
  if(s.startsWith('l('))value=s.slice(2,-1).split(',').map(Number);
  else {const match=/^(cb\d+\[\d+\]|[rov]\d+)(?:\.([xyzw]+))?$/.exec(s);if(!match)throw Error('Unsupported source operand '+s);const base=match[1].startsWith('cb')?cb[match[1]]:regs[match[1]];if(!base)throw Error('Unbound source register '+match[1]);value=(match[2]||'xyzw').split('').map(k=>base['xyzw'.indexOf(k)]);}
  if(value.length===1)value=Array(4).fill(value[0]);return Array.from({length:4},(_,i)=>{let n=value[i%value.length];if(absolute)n=Math.abs(n);return f(negative?-n:n);});};
 const put=(dst,value)=>{if(dst==='null')return;const [,name,mask='xyzw']=/^([ro]\d+)(?:\.([xyzw]+))?$/.exec(dst);const row=regs[name]??=[0,0,0,0];for(let i=0;i<mask.length;i++)row['xyzw'.indexOf(mask[i])]=f(value['xyzw'.indexOf(mask[i])]);if(name.startsWith('o'))out[name]=[...row];};
 for(const raw of assembly.split(/\r?\n/)){const line=raw.trim();if(!line||line.startsWith('//')||line.startsWith('dcl_')||/^[vp]s_/.test(line))continue;if(line==='ret')break;
  const [op,rest]=[line.slice(0,line.indexOf(' ')),line.slice(line.indexOf(' ')+1)],args=rest.split(/,\s*(?![^()]*\))/);const sat=op.endsWith('_sat'),kind=op.replace('_sat','');let dst=args[0],a,b,c,result;
  if(kind==='sample'){a=val(args[1]);const texture=Number(/^t(\d+)/.exec(args[2])[1]);result=sample(texture,a[0],a[1]);}
  else if(kind==='sincos'){a=val(args[2]);put(args[0],a.map(Math.sin));put(args[1],a.map(Math.cos));continue;}
  else{a=val(args[1]);if(args[2])b=val(args[2]);if(args[3])c=val(args[3]);switch(kind){
   case 'mov':result=a;break;case 'add':result=a.map((x,i)=>x+b[i]);break;case 'mul':result=a.map((x,i)=>x*b[i]);break;case 'mad':result=a.map((x,i)=>f(x*b[i])+c[i]);break;case 'div':result=a.map((x,i)=>x/b[i]);break;
   case 'dp3':result=Array(4).fill(f(f(a[0]*b[0])+f(a[1]*b[1]))+f(a[2]*b[2]));break;case 'rsq':result=a.map(x=>1/Math.sqrt(x));break;case 'log':result=a.map(Math.log2);break;case 'exp':result=a.map(x=>2**x);break;case 'frc':result=a.map(x=>x-Math.floor(x));break;case 'round_ni':result=a.map(Math.floor);break;case 'ge':result=a.map((x,i)=>x>=b[i]?1:0);break;case 'movc':result=a.map((x,i)=>x?b[i]:c[i]);break;default:throw Error('Unimplemented original instruction '+kind);
  }}if(sat)result=result.map(x=>Math.min(1,Math.max(0,x)));put(dst,result);
 }return out;
}
export function fragmentCB({tint,holo,effect,transparency,timeSeconds,height}){return {'cb0[0]':tint,'cb0[2]':holo,'cb0[3]':[transparency,0,effect,0],'cb1[0]':[f(timeSeconds/20),timeSeconds,timeSeconds*2,timeSeconds*3],'cb1[6]':[64,height,1+1/64,1+1/height]};}
