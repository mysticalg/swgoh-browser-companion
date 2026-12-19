// Bounded straight-line DXBC transcription. Reject, never approximate, new opcodes.
import fs from 'node:fs/promises';
import {createHash} from 'node:crypto';
const base='assets/cantina-modern-matcap/',sha=b=>createHash('sha256').update(b).digest('hex');
export function translate(asm,stage){
 const lines=asm.split(/\r?\n/).map(s=>s.trim()).filter(s=>s&&!s.startsWith('//')&&!s.startsWith('dcl_')&&!/^[vp]s_/.test(s));
 const reg=new Set([...asm.matchAll(/\b[rov]\d+\b/g)].map(m=>m[0]));
 const src=s=>{s=s.trim();let neg=false,abs=false;if(s[0]==='-'){neg=true;s=s.slice(1);}if(s[0]==='|'){abs=true;s=s.slice(1,-1);}let e;
  if(s.startsWith('l(')){let a=s.slice(2,-1).split(',').map(Number);while(a.length<4)a.push(a[a.length%a.length]??a[0]);e=`vec4(${a.map(v=>Number.isInteger(v)?v+'.0':v).join(',')})`;}
  else{const m=/^(cb\d+\[\d+\]|[rov]\d+)(?:\.([xyzw]+))?$/.exec(s);if(!m)throw Error('Unsupported operand '+s);let sw=m[2]||'xyzw';while(sw.length<4)sw+=sw;sw=sw.slice(0,4);e=m[1].replace('cb','c')+'.'+sw;}
  if(abs)e=`abs(${e})`;return neg?`-(${e})`:e;};
 const put=(d,e)=>{if(d==='null')return '';const [name,mask='xyzw']=d.split('.');return `${name}.${mask}=(${e}).${mask};`;};
 const body=[];
 for(const line of lines){if(line==='ret')break;const at=line.indexOf(' '),op=line.slice(0,at),args=line.slice(at+1).split(/,\s*(?![^()]*\))/),kind=op.replace('_sat',''),sat=op.endsWith('_sat');let e;
  if(kind==='sincos'){body.push(put(args[0],`sin(${src(args[2])})`),put(args[1],`cos(${src(args[2])})`));continue;}
  const a=src(args[1]),b=args[2]&&!['sample'].includes(kind)?src(args[2]):null,c=args[3]&&kind!=='sample'?src(args[3]):null;
  switch(kind){case 'mov':e=a;break;case 'add':e=`${a}+${b}`;break;case 'mul':e=`${a}*${b}`;break;case 'mad':e=`${a}*${b}+${c}`;break;case 'div':e=`${a}/${b}`;break;case 'max':e=`max(${a},${b})`;break;case 'dp3':case 'dp4':{const sw=kind==='dp3'?'xyz':'xyzw';e=`vec4(dot((${a}).${sw},(${b}).${sw}))`;break;}case 'rsq':e=`inversesqrt(${a})`;break;case 'log':e=`log2(${a})`;break;case 'exp':e=`exp2(${a})`;break;case 'frc':e=`fract(${a})`;break;case 'round_ni':e=`floor(${a})`;break;case 'ge':e=`vec4(greaterThanEqual(${a},${b}))`;break;case 'movc':e=`mix(${c},${b},notEqual(${a},vec4(0.0)))`;break;case 'sample':e=`texture2D(tex${/^t(\d+)/.exec(args[2])[1]},(${a}).xy)`;break;default:throw Error('Untranslated native opcode '+kind);}
  body.push(put(args[0],sat?`clamp(${e},0.0,1.0)`:e));
 }
 // GLSL shares uniform array types across stages; native D3D allows different
 // declared prefix lengths. Pad storage only, without changing any address/math.
 const cb=[...asm.matchAll(/dcl_constantbuffer CB(\d+)\[(\d+)\]/g)].map(m=>{const size=[16,8,48,12,24][+m[1]];if(+m[2]>size)throw Error('Unpinned native CB size');return `uniform vec4 c${m[1]}[${size}];`;}).join('\n');
 const textures=[...asm.matchAll(/dcl_resource_texture2d.* t(\d+)/g)].map(m=>`uniform sampler2D tex${m[1]};`).join('\n');
 const header=`${cb}\n${textures}\nvarying vec4 native1;\nvarying vec4 native2;\nvarying vec4 native3;\n`;
 let start,end;
 if(stage===15){start=`#include <common>\n#include <skinning_pars_vertex>\nuniform vec4 sourceColor;\nvoid main(){\nvec3 transformed=position;vec3 objectNormal=normal;\n#include <skinbase_vertex>\n#include <skinnormal_vertex>\n#include <skinning_vertex>\n`;end='native1=o1;native2=o2;native3='+ (reg.has('o3')?'o3':'vec4(0.0)')+';gl_Position=vec4(o0.xy,2.0*o0.z-o0.w,o0.w);';}
 else {start='void main(){';end='gl_FragColor=o0;';}
 const init=[...reg].sort().map(r=>{let v='vec4(0.0)';if(stage===15){if(r==='v0')v='vec4(transformed,1.0)';if(r==='v2')v='vec4(objectNormal,0.0)';if(r==='v3')v='vec4(uv,0.0,0.0)';if(r==='v7')v='sourceColor';}else if(/^v[123]$/.test(r))v='native'+r.slice(1);return `vec4 ${r}=${v};`;}).join('\n');
 return header+start+'\n'+init+'\n'+body.join('\n')+'\n'+end+'\n}';
}
if(process.argv[1]?.endsWith('cantina_modern_matcap_translate.mjs')){
 const bytes=await fs.readFile(base+'source.json'),s=JSON.parse(bytes),programs={};
 for(const p of s.programs){if(programs[p.file])continue;const asm=await fs.readFile(base+p.file,'utf8');programs[p.file]={stage:p.stage,assemblySha256:sha(asm),dxbcSha256:p.dxbcSha256,glsl:translate(asm,p.stage)};}
 await fs.writeFile(base+'programs.json',JSON.stringify({schema:'cantina-modern-matcap-programs/1',sourceSha256:sha(bytes),programs},null,2)+'\n');
 console.log(JSON.stringify({programs:Object.keys(programs).length,sourceSha256:sha(bytes)}));
}
