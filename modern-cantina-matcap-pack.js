import {materialValues} from './assets/cantina-modern-matcap/adapter.mjs';

const buffers={'$Globals':0,UnityPerCamera:1,UnityLighting:2,UnityPerDraw:3,UnityPerFrame:4};
const finite=a=>Array.isArray(a)&&a.every(n=>Number.isFinite(n)&&Number.isFinite(Math.fround(n)));

/** Compile only the pinned native write metadata. Material/default values and
 * every named input are read again on each pack, in the factory's exact order.
 * The returned storage is private scratch, consumed synchronously by the owner.
 */
export function createModernMatcapConstantPacker(source,material,program){
 const names=new Map(source.shader.nameIndices.map(([name,index])=>[index,name])),writes=[];
 const add=(buffer,offset,count,name)=>{
  if(!Number.isInteger(buffer)||buffer<0||buffer>=5||!Number.isInteger(offset/4)||!Number.isInteger(count)||count<0||offset<0||offset/4+count>256)throw Error('Unsupported native MatCap constant layout');
  writes.push({buffer,offset:buffer*256+offset/4,count,name});
 };
 for(const active of [program].flat()){
  const common=source.shader.commonParameters[active.stage===15?'progVertex':'progFragment'];
  for(const b of common.m_ConstantBuffers){
   const buffer=buffers[names.get(b.m_NameIndex)];
   for(const p of b.m_VectorParams)add(buffer,p.m_Index,p.m_Dim*(p.m_ArraySize||1),names.get(p.m_NameIndex));
   for(const p of b.m_MatrixParams)add(buffer,p.m_Index,16,names.get(p.m_NameIndex));
  }
  for(const p of active.parameters.records){
   const a=p.followingInt32;
   if(a[0]===0&&a[1]===1&&a[3]===0&&a[4]===0)add(buffers[p.buffer],a[5],a[2],p.name);
   else if(a.slice(0,5).join(',')==='0,4,4,1,0')add(buffers[p.buffer],a[5],16,p.name);
  }
 }
 const data=new Float32Array(5*64*4);
 return named=>{
  data.fill(0);
  const values=materialValues(source,material);
  for(const {buffer,offset,count,name} of writes){
   const a=buffer===0&&values[name]?values[name]:named[name];
   // The native validator checks unused trailing lanes too, and rejects values
   // that are finite doubles but overflow Float32. Keep that exact contract.
   if(!finite(a)||a.length<count)throw Error('Required native input '+name+'['+count+']');
   for(let i=0;i<count;i++)data[offset+i]=Math.fround(a[i]);
  }
  return data;
 };
}

/** Native frame validation and per-material transaction boundaries are retained:
 * a failed pack changes no live rows for that material, while preceding materials
 * remain updated. Uniform containers/Vector4 values and textures keep their API.
 */
export function createModernMatcapPackedUpdate(source,nativeMaterials,selected,materials){
 const packers=nativeMaterials.map((material,i)=>createModernMatcapConstantPacker(source,material,selected[i]));
 return frame=>{
  if(frame?.output!=='raw-Gamma-no-encoding'||frame?.coordinates!=='Unity-local-LH/column-major/D3D-clip01'||!frame?.named||!frame.provenance)throw Error('Explicit source/App review frame provenance required');
  for(let i=0;i<materials.length;i++){
   const data=packers[i](frame.named);
   for(let c=0;c<5;c++)for(let row=0;row<64;row++)materials[i].uniforms['c'+c].value[row].fromArray(data,c*256+row*4);
  }
  return true;
 };
}
