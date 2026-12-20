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
let library;
export function loadCombatMotion(){
 return library??=Promise.all([new URL('./assets/anakin.json',import.meta.url),new URL('./assets/ventress.json',import.meta.url)].map(async url=>{
  const response=await fetch(url);if(!response.ok)throw Error('Combat animation unavailable');
  return compileCombatClips(await response.json());
 })).catch(error=>{library=null;throw error;});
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
 const bank=clips[/ASAJ|AHSOKA|VENTRESS|GRIEVOUS/.test(def)?1:0];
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
  if(!humanoid||!weight)return false;
  for(const {bone,height,sample} of bank[role].tracks){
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
 return {restore,melee,humanoid,chest:()=>point(chest),hand:()=>point(wrist||chest),muzzle:muzzlePoint,
  attackName:melee?bank.attack.name:wrist?'aim-and-fire':'mounted-fire',
  attack(t,target){
   const w=T.MathUtils.smoothstep(t,0,.21)*(1-T.MathUtils.smoothstep(t,.78,1));
   return melee?native('attack',t,w):fire(target,t,w);
  },
  react(t){return native('hit',t,.42*Math.sin(Math.PI*t));},
  hit(t,dead){return native(dead?'death':'hit',t,dead?T.MathUtils.smoothstep(t,0,.16):Math.sin(Math.PI*t));}
 };
}
