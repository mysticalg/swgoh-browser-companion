// Pure sampling of extracted Unity curves. The parent supplies the playback clock.
// No timers, audio contexts, lifecycle, account state, or app mounting here.
export function sampleCurve(curve, time) {
  if (!Number.isFinite(time)) throw new TypeError('Finite source time required');
  const keys = curve?.m_Curve;
  if (!Array.isArray(keys) || !keys.length) throw new TypeError('Native curve keys required');
  for (let i = 0; i < keys.length; i++) {
    const k = keys[i];
    if (![k.time, k.value].every(Number.isFinite) || (i && k.time < keys[i-1].time)) {
      throw new TypeError('Invalid native curve order or values');
    }
    if (k.weightedMode) throw new RangeError('Weighted native tangents require an explicit weighted evaluator');
  }
  if (time <= keys[0].time) return keys[0].value;
  if (time >= keys.at(-1).time) return keys.at(-1).value;
  const at = keys.findIndex(k => k.time > time);
  const a = keys[at-1], b = keys[at], dt = b.time-a.time;
  if (!Number.isFinite(a.outSlope) || !Number.isFinite(b.inSlope)) return a.value;
  const u = (time-a.time)/dt, u2=u*u, u3=u2*u;
  return (2*u3-3*u2+1)*a.value + (u3-2*u2+u)*dt*a.outSlope
    + (-2*u3+3*u2)*b.value + (u3-u2)*dt*b.inSlope;
}

export function sampleTween(tween, seconds) {
  if (!Number.isFinite(seconds) || !Number.isFinite(tween.duration) || tween.duration <= 0) {
    throw new TypeError('Finite time and positive native duration required');
  }
  if (tween.method !== 0 || tween.style !== 0) {
    throw new RangeError('Only extracted linear-method/once-style tweens supported');
  }
  const t = Math.min(1, Math.max(0, (seconds-tween.delay)/tween.duration));
  return tween.from + (tween.to-tween.from)*sampleCurve(tween.animationCurve,t);
}

export function sampleCinemaClip(clip, cutsceneTime, cutsceneDuration) {
  if (![cutsceneTime,cutsceneDuration].every(Number.isFinite) || cutsceneDuration < 0) {
    throw new TypeError('Explicit native enclosing cutscene duration required');
  }
  // Enclosing cutscene can stop before the last stored key. Do not turn 5s keys
  // in a 0.5s cutscene into a fabricated five-second screen dwell.
  const local = Math.min(clip.duration, Math.max(0, Math.min(cutsceneTime,cutsceneDuration)-clip.start));
  return clip.curves.map(c => ({type:c.Type,property:c.PropertyName,
    values:[1,2,3,4].filter(i=>c[`Curve${i}`]?.m_Curve?.length)
      .map(i=>sampleCurve(c[`Curve${i}`],local))}));
}

export function sampleRewardReveal(reveal, elapsed) {
  const d = reveal._rewardItemAnimationTime;
  if (!Number.isFinite(elapsed) || !(d>0)) throw new TypeError('Finite elapsed/native duration required');
  const t = Math.min(1,Math.max(0,elapsed/d));
  const value = sampleCurve(reveal._rewardItemScaleAnimCurve,t);
  // Native endpoints/overshoot are retained. Caller starts each cell when its
  // confirmed data is ready; no fabricated inter-cell delay is supplied.
  return {scale:['x','y','z'].map(k=>reveal._rewardItemStartScale[k]
    +(reveal._rewardItemEndScale[k]-reveal._rewardItemStartScale[k])*value),
    alpha:t===0?reveal._rewardItemStartAlpha:t===1?reveal._rewardItemEndAlpha:null,
    alphaStatus:'Native endpoints only; intermediate alpha easing needs controller proof'};
}

export function referenceRect(position,size,pivot,viewport=[1280,720]) {
  if (![...position,...size,...viewport].every(Number.isFinite)
      || !Number.isInteger(pivot) || pivot<0 || pivot>8) throw new TypeError('Valid native geometry required');
  const px=(pivot%3)/2, py=1-Math.floor(pivot/3)/2;
  return [viewport[0]/2+position[0]-size[0]*px,
    viewport[1]/2-position[1]-size[1]*(1-py),...size];
}
