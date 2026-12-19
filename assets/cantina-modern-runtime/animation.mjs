// Native scalar banks: no sampled/generated gestures and no retargeting.
export function sampleScalar(channel,time){
 if(channel.kind==='constant')return channel.value;
 if(channel.kind==='dense'){
  const v=channel.values,x=Math.max(0,Math.min(v.length-1,(time-channel.begin)*channel.rate));
  const i=Math.floor(x);return v[i]+(v[Math.min(i+1,v.length-1)]-v[i])*(x-i);
 }
 const keys=channel.keys;if(!keys.length)throw new Error('Empty native streamed channel');
 let lo=0,hi=keys.length-1;
 while(lo<hi){const mid=Math.ceil((lo+hi)/2);if(keys[mid][0]<=time)lo=mid;else hi=mid-1;}
 const k=keys[lo],dt=Math.max(0,time-k[0]);return ((k[1]*dt+k[2])*dt+k[3])*dt+k[4];
}

function finiteSlope(value){return typeof value==='number'&&Number.isFinite(value);}
export function sampleLegacyCurve(curve,time,component=null){
 const keys=curve.m_Curve,get=v=>component?v[component]:v;
 if(time<=keys[0].time)return get(keys[0].value);
 if(time>=keys.at(-1).time)return get(keys.at(-1).value);
 let lo=0,hi=keys.length-1;
 while(hi-lo>1){const mid=(lo+hi)>>1;if(keys[mid].time<=time)lo=mid;else hi=mid;}
 const a=keys[lo],b=keys[hi],span=b.time-a.time,x=(time-a.time)/span;
 const va=get(a.value),vb=get(b.value),sa=get(a.outSlope),sb=get(b.inSlope);
 if(!finiteSlope(sa)||!finiteSlope(sb))return va;
 // These two installed legacy clips have unweighted or 1/3-weight keys.
 // Unsupported weighted Bezier curves must be rejected by the support test.
 return (2*x*x*x-3*x*x+1)*va+(x*x*x-2*x*x+x)*span*sa+(-2*x*x*x+3*x*x)*vb+(x*x*x-x*x)*span*sb;
}

export function nativeClipTime(clip,time){
 const length=clip.stop-clip.start;
 return clip.loop&&length>0?clip.start+((time%length)+length)%length:Math.max(clip.start,Math.min(clip.stop,clip.start+time));
}

export function applyNativeTracks(clip,time,nodes){
 const t=nativeClipTime(clip,time);let count=0;
 for(const track of clip.tracks){
  const object=nodes.get(track.nodeId);if(!object)throw new Error('Missing native track target '+track.nodeId);
  const value=track.channels.map(c=>sampleScalar(c,t));
  if(!value.every(Number.isFinite))throw new Error('Nonfinite native curve');
  if(track.attribute===1)object.position.fromArray(value);
  else if(track.attribute===2)object.quaternion.fromArray(value).normalize();
  else if(track.attribute===3)object.scale.fromArray(value);
  count++;
 }
 return count;
}
