// Verbatim four-lane arithmetic replay for verification, not arbitrary rig admission.
const f=Math.fround,shuffle=(v,m)=>[0,1,2,3].map(i=>v[(m>>(i*2))&3]);
const add=(a,b)=>a.map((v,i)=>f(v+b[i])),mul=(a,b)=>a.map((v,i)=>f(v*b[i]));
export function float32Hex(values){const b=new ArrayBuffer(values.length*4),v=new DataView(b);values.forEach((x,i)=>{if(!Number.isFinite(x))throw TypeError('Finite original float32 input required');v.setFloat32(i*4,x,true);});return [...new Uint8Array(b)].map(x=>x.toString(16).padStart(2,'0')).join('');}
export function replayNativeLocal(position,quaternion,scale,proof){
 const q=quaternion.map(f),s=scale.map(f),square=mul(q,q),pair=add(shuffle(square,0x39),square),norm=add(shuffle(pair,0x4e),pair),unit=q.map((v,i)=>norm[i]>proof.epsilon?f(v/f(Math.sqrt(norm[i]))):(i===3?1:0)),c=proof.constants;
 let x1=c.x10,x2=shuffle(unit,0x71),x3=shuffle(unit,0xdb),x0=shuffle(unit,0xaa),x7=shuffle(unit,0x8e),x5=shuffle(unit,0xaa),x6=shuffle(unit,0x55),x4=mul(shuffle(unit,0),c.xMultiply);
 x1=mul(x1,x0);x0=mul(shuffle(unit,0),c.x13);x5=mul(x5,c.x14);x6=mul(x6,c.x11);x0=mul(x0,x2);x5=mul(x5,x3);x6=mul(x6,x2);x5=add(x5,x0);x1=mul(x1,x7);x0=mul(shuffle(unit,0x55),c.yMultiply);x6=add(x6,x1);x4=mul(x4,x7);x5=add(x5,c.x12);x0=mul(x0,x3);x6=add(x6,c.x9);const col1=mul(Array(4).fill(s[1]),x5);x4=add(x4,x0);const col0=mul(Array(4).fill(s[0]),x6);x4=add(x4,c.x15);const col2=mul(Array(4).fill(s[2]),x4);
 return {nativeStoredQuaternion:unit,nativeLocalMatrix:[...col0.slice(0,3),0,...col1.slice(0,3),0,...col2.slice(0,3),0,...position.map(f),1]};
}
