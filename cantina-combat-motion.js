import * as T from 'three';
import {prepareClip,curveValue,clipRoles} from './manual-battle/character.js';

// Sample the same attack curves as the manual scene on the guest's own skeleton.
// Discard root travel. The room, not the clip, decides how far a lunge can go.
const joints=/^(?:pelvic|spine[12]|neck|head|(?:Left|Right)_(?:clav|shldr|elbw|wrst|hip|knee|ankle|ball))JNT$/;
export function compileCombatClips(data){
 const clips={};
 for(const [role,name] of Object.entries(clipRoles(data))){
  const clip=data.clips[name];if(!clip||role==='idle'||role==='special')continue;
  const curves=prepareClip(clip),tracks=[];
  for(const b of clip.bindings){
   const bone=data.nodes[b.node]?.name;
   if(!joints.test(bone)||b.attribute!==2&&!(bone==='pelvicJNT'&&b.attribute===1))continue;
   const sample=(t,i)=>curveValue(clip,curves,Math.min(clip.duration-.0001,t*clip.duration),b.start+i);
   tracks.push({bone,height:b.attribute===1,sample});
  }
  clips[role]={name,tracks};
 }
 return clips;
}

function sampleNativeTrack(track,progress,duration,index){
 const times=Array.isArray(track.times)?track.times:[],values=Array.isArray(track.values)?track.values:[];
 if(!times.length)return 0;
 const width=track.property==='quaternion'?4:3,time=T.MathUtils.clamp(progress,0,1)*Math.max(0,duration),last=times.length-1;
 if(time<=times[0])return Number(values[index]??0);
 if(time>=times[last])return Number(values[last*width+index]??0);
 let next=1;while(next<times.length&&times[next]<time)next++;
 const previous=next-1,span=Math.max(1e-8,times[next]-times[previous]),alpha=(time-times[previous])/span;
 return T.MathUtils.lerp(Number(values[previous*width+index]??0),Number(values[next*width+index]??0),alpha);
}

// The attack exporter emits sampled native tracks rather than the older
// streamed-curve format used by the opening-battle fixtures. Keep both
// compilers available so the fallback remains deterministic for incomplete
// catalogue entries and old tests/fixtures.
export function compileNativeAttackClip(data){
 const duration=Number(data?.duration)||0,tracks=[];
 for(const track of data?.tracks||[]){
  if(!joints.test(track?.bone)||!['quaternion','position'].includes(track?.property))continue;
  tracks.push({bone:track.bone,height:track.property==='position'&&track.bone==='pelvicJNT',sample:(t,i)=>sampleNativeTrack(track,t,duration,i)});
 }
 return {name:data?.name||'native-attack',duration,tracks,source:'native-attack'};
}

let libraryPromise;
async function readJson(url,label){
 const response=await fetch(url);if(!response.ok)throw Error(`${label} unavailable`);return response.json();
}
async function loadNativeModel(library,key){
 if(!key||library.models.has(key)||library.missing.has(key))return;
 const manifestRow=library.manifest.models?.[key];
 if(!manifestRow){library.missing.add(key);return;}
 const result={basic:null,special:null};
 for(const role of ['basic','special']){
  const meta=manifestRow[role];if(!meta?.file)continue;
  const url=new URL(meta.file,library.manifestUrl);
  const assetRoot=new URL('.',library.manifestUrl).pathname;
  if(url.origin!==library.manifestUrl.origin||!url.pathname.startsWith(assetRoot))throw Error('Invalid native attack asset path');
  try{result[role]=compileNativeAttackClip(await readJson(url,`Native ${role} attack`));}
  catch(error){library.errors.set(`${key}:${role}`,String(error.message||error));}
 }
 library.models.set(key,result);
}
export async function loadCombatMotion(modelKeys=[]){
 const library=await (libraryPromise??=(async()=>{
  // Keep the catalogue and its relative attack files together. Vite hashes
  // imported JSON into /assets, while the native-scene plugin publishes this
  // package at the app root; resolving from the document base preserves both
  // paths and GitHub Pages-style subdirectory deployments.
  const appBase=typeof document==='undefined'?new URL('./',import.meta.url):document.baseURI;
  const manifestUrl=new URL('character-models/attack-manifest.json',appBase);
  const [manifest,legacy]=await Promise.all([
   readJson(manifestUrl,'Native attack catalogue'),
   Promise.all(['anakin','ventress'].map(async name=>compileCombatClips(await readJson(new URL(`./assets/${name}.json`,import.meta.url),`Fallback ${name} animation`))))
  ]);
  return {manifest,manifestUrl,models:new Map(),missing:new Set(),errors:new Map(),fallback:legacy};
 })().catch(error=>{libraryPromise=null;throw error;}));
 await Promise.all([...new Set(modelKeys.filter(Boolean))].map(key=>loadNativeModel(library,key)));
 return library;
}

function legacyBank(row,library){
 const definition=String(row?.entry?.definition||''),fallback=library?.fallback?.[/ASAJ|AHSOKA|VENTRESS|GRIEVOUS/.test(definition)?1:0]||{};
 return {basic:fallback.attack||null,special:fallback.attack||null,hit:fallback.hit||null,death:fallback.death||null,source:'fallback'};
}
export function selectCombatBank(row,library){
 const fallback=Array.isArray(library)?legacyBank(row,{fallback:library}):legacyBank(row,library),native=library?.models?.get(row?.entry?.modelKey);
 return {basic:native?.basic||fallback.basic,special:native?.special||fallback.special,hit:fallback.hit,death:fallback.death,
  source:native?'native-with-fallback':'fallback',nativeBasic:Boolean(native?.basic),nativeSpecial:Boolean(native?.special),modelKey:row?.entry?.modelKey||''};
}

const clamp=T.MathUtils.clamp;

// Measure the mounted weapon once on its own rig. Rifle and pistol meshes
// point along the joint's local +X axis, with different barrel lengths.
function findMuzzle(root,weapon){
 if(!weapon)return null;
 const descendant=node=>{for(let n=node;n;n=n.parent)if(n===weapon)return true;return false;};
 const inv=weapon.matrixWorld.clone().invert(),v=new T.Vector3(),points=[];
 let length=0;
 root.traverse(mesh=>{
  if(!mesh.isMesh)return;
  const mounted=descendant(mesh),bound=mesh.skeleton?.bones.map(descendant);
  if(!mounted&&!bound?.some(Boolean))return;
  const {position,skinIndex}=mesh.geometry.attributes;
  if(!position)return;
  for(let i=0;i<position.count;i++){
   if(!mounted&&!bound[skinIndex.getX(i)])continue;
   mesh.getVertexPosition(i,v);v.applyMatrix4(mesh.matrixWorld).applyMatrix4(inv);
   if(v.x<=.09||v.x>2.5)continue;
   points.push(v.clone());length=Math.max(length,v.x);
  }
 });
 const tip=points.filter(p=>p.x>=length-.018);
 if(!tip.length)return null;
 return tip.reduce((v,p)=>v.add(p),new T.Vector3()).divideScalar(tip.length);
}
export function bindCombatMotion(row,unit,clips){
 const root=row.anchor,bones=new Map(),base=new Map();
 root.traverse(n=>{const name=n.userData.nativeBoneName;if(name)bones.set(name,n);});
 const joint=name=>bones.get(name+'JNT'),hip=joint('pelvic'),wrist=joint('Right_wrst'),chest=joint('spine2');
 const humanoid=Boolean(hip&&chest&&wrist&&joint('Right_hip')&&joint('Right_knee')&&joint('Left_ankle'));
 const def=row.entry.definition;
 const weapon=joint('Right_wpn'),mounted=weapon?.children.map(n=>n.userData.nativeBoneName||n.name).join(' ')||'';
 const rifle=/\brfl_|_rfl_|rifle/i.test(mounted);
 const blaster=rifle||/\bpst_|_pst_|pistol|blaster/i.test(mounted);
 root.updateWorldMatrix(true,true);
 const muzzle=blaster?findMuzzle(root,weapon):null;
 const melee=humanoid&&!blaster&&(/stf_|swd_|sbr_|staff/i.test(mounted)||/JEDI|SITH|KENOBI|VADER|AHSOKA|MAUL|ASAJ|MACEWINDU|ANAKIN|SAVAGE|REY$|ZEBS3|LOGRAY|PAPLOO|GAMORREAN|NIGHTSISTER|KYLO|DARKTROOPER|MAGNAGUARD|CHIRPA|DATHCHA|TUSKENRAIDER|GRIEVOUS/.test(def)
  ||unit.categories?.some(c=>/^affiliation_(jedi|sith|inquisitorius)$/.test(c)));
 const bank=selectCombatBank(row,clips);
 function save(n){if(!base.has(n))base.set(n,{matrix:n.matrix.clone(),auto:n.matrixAutoUpdate});n.matrixAutoUpdate=false;}
 function restore(){
  if(!base.size)return;
  for(const [n,s] of base){n.matrix.copy(s.matrix);n.matrixAutoUpdate=s.auto;n.matrixWorldNeedsUpdate=true;}
  base.clear();root.updateMatrixWorld(true);
 }
 function pose(n,change){
  if(!n)return;
  const p=new T.Vector3(),q=new T.Quaternion(),s=new T.Vector3();
  save(n);n.matrix.decompose(p,q,s);change(p,q);n.matrix.compose(p,q.normalize(),s);n.matrixWorldNeedsUpdate=true;
 }
 function native(role,t,weight){
  const clip=bank[role]||bank.basic;
  if(!humanoid||!weight||!clip?.tracks?.length)return false;
  for(const {bone,height,sample} of clip.tracks){
   const node=bones.get(bone);if(!node)continue;
   pose(node,(p,q)=>{
    if(height){p.y*=T.MathUtils.lerp(1,clamp(sample(t,1)/sample(0,1),.25,1.35),weight);return;}
    const dest=new T.Quaternion(sample(t,0),sample(t,1),sample(t,2),sample(t,3)).normalize();
    q.slerp(dest,weight);
   });
  }
  root.updateMatrixWorld(true);return true;
 }
 // Solve the two arm directions in parent space so mirrored rigs keep their handedness.
 function direct(node,child,point,weight){
  if(!node||!child)return;
  const inv=node.parent.matrixWorld.clone().invert(),start=node.getWorldPosition(new T.Vector3()).applyMatrix4(inv);
  const current=child.getWorldPosition(new T.Vector3()).applyMatrix4(inv).sub(start).normalize();
  const desired=point.clone().applyMatrix4(inv).sub(start).normalize();
  const turn=new T.Quaternion().setFromUnitVectors(current,desired);
  pose(node,(_,q)=>q.slerp(turn.multiply(q),weight));node.updateMatrixWorld(true);
 }
 function muzzlePoint(){
  return muzzle?weapon.localToWorld(muzzle.clone()):point(wrist||chest);
 }
 function aimWeapon(target,kick,weight){
  if(!muzzle)return;
  const inv=wrist.parent.matrixWorld.clone().invert();
  const origin=point(wrist).applyMatrix4(inv);
  const current=muzzlePoint().applyMatrix4(inv).sub(origin).normalize();
  const goal=target.clone().sub(point(wrist)).normalize();
  goal.y+=kick*.09;
  const local=goal.transformDirection(inv);
  const turn=new T.Quaternion().setFromUnitVectors(current,local);
  pose(wrist,(_,q)=>q.slerp(turn.multiply(q),weight));wrist.updateMatrixWorld(true);
 }
 function supportRifle(weight){
  const shoulder=joint('Left_shldr'),elbow=joint('Left_elbw'),hand=joint('Left_wrst');
  if(!shoulder||!elbow||!hand||!muzzle)return;
  const start=point(shoulder),grip=weapon.localToWorld(new T.Vector3(Math.min(.24,muzzle.x*.57),0,-.025));
  const upper=start.distanceTo(point(elbow)),lower=point(elbow).distanceTo(point(hand));
  const dir=grip.clone().sub(start),d=clamp(dir.length(),.001,upper+lower-.001);
  dir.normalize();
  const along=(upper*upper+d*d-lower*lower)/(2*d);
  const down=new T.Vector3(0,-1,0).addScaledVector(dir,dir.y).normalize();
  const bend=start.clone().addScaledVector(dir,along).addScaledVector(down,Math.sqrt(Math.max(0,upper*upper-along*along)));
  direct(shoulder,elbow,bend,weight);direct(elbow,hand,grip,weight);
 }
 function fire(target,t,weight){
  const kick=Math.sin(Math.PI*clamp((t-.45)/.25,0,1));
  pose(chest,(_,q)=>q.multiply(new T.Quaternion().setFromEuler(new T.Euler(.08*weight,.09*weight,kick*.12))));
  root.updateMatrixWorld(true);
  const shoulder=joint('Right_shldr'),elbow=joint('Right_elbw');
  if(!shoulder||!elbow||!wrist)return false;
  const origin=shoulder.getWorldPosition(new T.Vector3()),aim=target.clone().sub(origin).normalize();
  const bend=origin.clone().addScaledVector(aim,rifle ? .1 : 1).addScaledVector(new T.Vector3(0,1,0),-(rifle ? 1 : .34)-kick*.33);
  direct(shoulder,elbow,bend,weight);
  direct(elbow,wrist,elbow.getWorldPosition(new T.Vector3()).add(aim).addScaledVector(new T.Vector3(0,1,0),.2+kick*.52),weight);
  aimWeapon(target,kick,weight);
  if(rifle)supportRifle(weight);
  return true;
 }
 function point(node){return (node||row.head).getWorldPosition(new T.Vector3());}
 const fallbackName=melee?bank.basic?.name:wrist?'aim-and-fire':'mounted-fire';
 const attackNameFor=role=>bank[role]?.name||fallbackName;
 return {restore,melee,humanoid,chest:()=>point(chest),hand:()=>point(wrist||chest),muzzle:muzzlePoint,
  attackName:fallbackName,attackNameFor,source:bank.source,modelKey:bank.modelKey,
  attack(t,target,role='basic'){
   const w=T.MathUtils.smoothstep(t,0,.21)*(1-T.MathUtils.smoothstep(t,.78,1));
   if(((role==='special'?bank.nativeSpecial:bank.nativeBasic)||bank.source==='fallback'&&melee)&&native(role,t,w))return true;
   return melee?false:fire(target,t,w);
  },
  react(t){return native('hit',t,.42*Math.sin(Math.PI*t));},
  hit(t,dead){return native(dead?'death':'hit',t,dead?T.MathUtils.smoothstep(t,0,.16):Math.sin(Math.PI*t));}
 };
}
