// Independent original native local-matrix replay -> original raw weighted
// vertices, compared with the immutable baked walk BEFORE APP root support.
import fs from 'node:fs/promises';import * as T from 'three';import {createHash} from 'node:crypto';import {readRig} from './owned-pose-rig.mjs';
const base='assets/cantina/mandalorian-relaxed-walk/',old='assets/cantina/mandalorian-locomotion/',read=async p=>JSON.parse(await fs.readFile(p));
const meta=await read(base+'target.json'),blob=await fs.readFile(base+'target-native.f32'),skin=await read(old+'source/native-skin.json'),walk=await read(old+'walk.json'),r=readRig(await fs.readFile(old+'mandalorian.glb')),N=r.names.get('unit.char_mandalorian_pre').matrixWorld.clone();
const sha=b=>createHash('sha256').update(b).digest('hex');if(sha(blob)!==meta.sha256||meta.avatarTreeSha256!=='be0263ba487c47458b5a97d3fd9014c85efd6a75093033126a0a963941a7f5f3'||blob.length!==meta.frames*meta.matrixCount*64)throw Error('Original native trace identity/dimensions');
const frames=[],partErrors={};let maxVertexError=0,worst=null;
for(let frame=0;frame<meta.frames;frame++){
 const worlds=new Map(),byBone=new Map();for(let i=0;i<meta.hierarchy.length;i++){
  const n=meta.hierarchy[i],local=new T.Matrix4().fromArray(Array.from({length:16},(_,k)=>blob.readFloatLE((frame*meta.matrixCount+i)*64+k*4))),parent=n.path.includes('/')?n.path.slice(0,n.path.lastIndexOf('/')):n.path?'':null;
  if(parent!==null){if(!worlds.has(parent))throw Error('Exact original parent path absent');local.premultiply(worlds.get(parent));}worlds.set(n.path,local);byBone.set(n.bone,byBone.has(n.bone)?null:local);
 }
 r.apply(walk,meta.times[frame]);const actual=new Map();r.vertices((v,p,i)=>{if(!actual.has(p.node.name))actual.set(p.node.name,[]);actual.get(p.node.name)[i]=v.clone();});let error=0;
 for(const part of skin.parts){const matrices=part.bones.map((name,i)=>{if(!byBone.get(name))throw Error('No unique exact native weighted bone '+name);return byBone.get(name).clone().multiply(new T.Matrix4().fromArray(part.bindposes[i]));});for(let i=0;i<part.positions.length;i++){const p=new T.Vector3(),v=new T.Vector3(...part.positions[i]);for(let k=0;k<part.weights[i].length;k++)if(part.weights[i][k])p.addScaledVector(v.clone().applyMatrix4(matrices[part.indices[i][k]]),part.weights[i][k]);p.applyMatrix4(N);const e=p.distanceTo(actual.get(part.name)[i]);partErrors[part.name]=Math.max(partErrors[part.name]??0,e);error=Math.max(error,e);if(e>maxVertexError){maxVertexError=e;worst={time:meta.times[frame],part:part.name,vertex:i,originalNative:p.toArray(),bakedSource:actual.get(part.name)[i].toArray()};}}}
 frames.push({time:meta.times[frame],maxVertexError:error});
}
const goldens=await read(base+'target-goldens.json');for(const g of goldens){const i=meta.times.indexOf(g.time);if(i<0||sha(blob.subarray(i*meta.matrixCount*64,(i+1)*meta.matrixCount*64))!==g.localMatricesSha256)throw Error('Native original matrix golden substitution');}
const result={scope:'Original native matrix trace, original source vertices/weights/binds, exact corrected model; BEFORE any APP root support. Retains existing source sampler/baked-pose differences; this is not a bit-parity claim.',nativeTraceSha256:sha(blob),modelSha256:sha(await fs.readFile(old+'mandalorian.glb')),frames:meta.frames,goldenFramesMatched:goldens.length,maxVertexError,partErrors,worst,perFrame:frames};await fs.writeFile('work/shared-humanoid-walk/native-replay-comparison.json',JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify({frames:meta.frames,maxVertexError,partErrors,worst}));
