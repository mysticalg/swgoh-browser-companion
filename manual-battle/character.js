import * as THREE from 'three';

// Local extracted Unity curve format, also sampled by the opening scene in main.js.
export function prepareClip(c) {
  const curves = Array.from({ length: c.streamCount }, () => []);
  for (const [time, keys] of c.streamed) for (const [i,a,b,cc,v] of keys)
    if (curves[i]) curves[i].push({ time,a,b,c:cc,v });
  return curves;
}
export function curveValue(c, curves, time, index) {
  if (index < c.streamCount) {
    const keys = curves[index]; if (!keys.length) return 0;
    let k = keys[0]; for (let j=1; j<keys.length && keys[j].time<=time; j++) k=keys[j];
    const t = Math.max(0,time-k.time); return ((k.a*t+k.b)*t+k.c)*t+k.v;
  }
  index -= c.streamCount;
  const d=c.dense, count=d.m_CurveCount;
  if (index >= count) return c.constant.data[index-count];
  const frame=Math.max(0,Math.min(d.m_FrameCount-1,(time-d.m_BeginTime)*d.m_SampleRate));
  const a=Math.floor(frame), b=Math.min(a+1,d.m_FrameCount-1);
  return THREE.MathUtils.lerp(d.m_SampleArray[a*count+index],d.m_SampleArray[b*count+index],frame-a);
}
export function clipRoles(data) {
  const names=Object.keys(data.clips);
  return { idle:names.find(n=>/idle/.test(n)), attack:names.find(n=>/attack|atk/.test(n)),
    special:names.find(n=>/special|spcl/.test(n)), hit:names.find(n=>/hit/.test(n)), death:names.find(n=>/death|dth/.test(n)) };
}
export function geometry(data, skin=false) {
  const g=new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.Float32BufferAttribute(data.position.flat(),3));
  if(data.normal.length) g.setAttribute('normal',new THREE.Float32BufferAttribute(data.normal.flat(),3));
  g.setIndex(data.index); if(!data.normal.length) g.computeVertexNormals();
  if(data.uv.length) g.setAttribute('uv',new THREE.Float32BufferAttribute(data.uv.flat(),2));
  if(skin) {
    g.setAttribute('skinIndex',new THREE.Uint16BufferAttribute(data.skinIndex.flat(),4));
    g.setAttribute('skinWeight',new THREE.Float32BufferAttribute(data.skinWeight.flat(),4));
  }
  return g;
}
export class PracticeCharacter {
  constructor(data, texture) {
    this.data=data; this.roles=clipRoles(data); this.cache=new Map(); this.group=new THREE.Group();
    const mirror=new THREE.Group(); mirror.scale.z=-1; this.group.add(mirror);
    this.nodes=data.nodes.map(n=>{const b=new THREE.Bone(); b.name=n.name; b.position.fromArray(n.position); b.quaternion.fromArray(n.rotation); b.scale.fromArray(n.scale); return b;});
    data.nodes.forEach((n,i)=>{(n.parent>=0?this.nodes[n.parent]:mirror).add(this.nodes[i]);});
    this.mesh=new THREE.SkinnedMesh(geometry(data,true),new THREE.MeshStandardMaterial({map:texture,roughness:.9,side:THREE.DoubleSide}));
    mirror.add(this.mesh); mirror.updateMatrixWorld(true);
    this.skeleton=new THREE.Skeleton(data.bones.map(i=>this.nodes[i]),data.bindPose.map(m=>new THREE.Matrix4().fromArray(m)));
    this.mesh.bind(this.skeleton,new THREE.Matrix4()); this.mesh.normalizeSkinWeights(); this.mesh.frustumCulled=false;
    this.ring=new THREE.Mesh(new THREE.RingGeometry(.65,.74,32),new THREE.MeshBasicMaterial({color:0xffffff,side:THREE.DoubleSide,depthWrite:false}));
    this.ring.rotation.x=-Math.PI/2; this.ring.position.y=.025; this.group.add(this.ring);
    this.play('idle');
  }
  play(role) {
    this.role=role; this.name=this.roles[role] ?? (role==='special'?this.roles.attack:this.roles.idle); this.time=0;
    this.sample(0);
  }
  sample(dt) {
    const c=this.data.clips[this.name]; if(!c) return;
    this.time+=dt;
    if(this.role!=='idle' && this.role!=='death' && this.time>=c.duration) { this.play('idle'); return; }
    const t=this.role==='idle'?this.time%c.duration:Math.min(this.time,Math.max(0,c.duration-.0001));
    if(!this.cache.has(this.name)) this.cache.set(this.name,prepareClip(c));
    const value=i=>curveValue(c,this.cache.get(this.name),t,i);
    for(const b of c.bindings) {
      if(b.node<0 || !this.nodes[b.node]) continue; const n=this.nodes[b.node];
      if(b.attribute===1) n.position.set(value(b.start),value(b.start+1),value(b.start+2));
      if(b.attribute===2) n.quaternion.set(value(b.start),value(b.start+1),value(b.start+2),value(b.start+3)).normalize();
      if(b.attribute===3) n.scale.set(value(b.start),value(b.start+1),value(b.start+2));
    }
  }
  dispose() {
    this.group.removeFromParent(); this.mesh.geometry.dispose(); this.mesh.material.dispose(); this.skeleton.dispose();
    this.ring.geometry.dispose(); this.ring.material.dispose(); this.cache.clear();
  }
}
