import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {sampleCurve,sampleTween,sampleCinemaClip,sampleRewardReveal,referenceRect}
  from '../assets/smart-run-native-rewards/curves.mjs';
const base = new URL('../assets/smart-run-native-rewards/',import.meta.url);
const load = name=>JSON.parse(readFileSync(new URL(name,base),'utf8'));
const manifest = load('manifest.json');
const reward = load('animation/rewards.json');
const near = (a,b)=>assert.ok(Math.abs(a-b)<1e-6,`${a} != ${b}`);

test('every extracted payload matches the sealed manifest digest',()=>{
  for (const out of manifest.outputs) {
    const data=readFileSync(new URL(out.path,base));
    assert.equal(data.byteLength,out.bytes);
    assert.equal(createHash('sha256').update(data).digest('hex'),out.sha256);
  }
});
test('original shared fonts are reused with exact byte hashes',()=>{
  assert.equal(manifest.fonts.length,2);
  for (const font of manifest.fonts) {
    assert.equal(font.copied,false);
    assert.equal(createHash('sha256').update(readFileSync(new URL(font.path,base))).digest('hex'),font.sha256);
  }
});
test('mission reward frame and Continue use native dimensions and slice borders',()=>{
  assert.deepEqual(manifest.screens.rewards.roles.frame.authoredRectTopLeft,[227.5,30,825,660]);
  assert.deepEqual(manifest.screens.rewards.roles.continueButton.authoredRectTopLeft,[493,594,528,64]);
  assert.deepEqual(manifest.sprites.find(s=>s.id==='panel_default').bordersLTRB,[62,62,62,62]);
  assert.deepEqual(manifest.sprites.find(s=>s.id==='button_64').bordersLTRB,[36,36,0,0]);
});
test('NGUI pivot conversion preserves native title bottom pivot',()=>{
  assert.deepEqual(referenceRect([0,250],[777,64],7),[251.5,46,777,64]);
  assert.deepEqual(referenceRect([0,0],[825,660],4),[227.5,30,825,660]);
  assert.throws(()=>referenceRect([0,0],[1,1],9));
});
test('intro/outro sample exact original 0.3 second fades',()=>{
  const view=reward.viewControllers.find(x=>x.class==='BattlePveRewardView').data;
  const show=reward.tweens.find(t=>t.pathId===view._showAnims._tweeners[0].m_PathID).data;
  const hide=reward.tweens.find(t=>t.pathId===view._hideAnims._tweeners[0].m_PathID).data;
  near(sampleTween(show,0),0);near(sampleTween(show,show.duration),1);
  near(sampleTween(hide,0),1);near(sampleTween(hide,hide.duration),0);
  near(sampleTween(show,show.duration/2),.5);
});
test('reward cell preserves native overshoot at its exact key',()=>{
  const reveal=manifest.rewardCell.reveal;
  const middle=reveal._rewardItemScaleAnimCurve.m_Curve[1];
  near(sampleCurve(reveal._rewardItemScaleAnimCurve,middle.time),middle.value);
  assert.ok(sampleRewardReveal(reveal,middle.time*reveal._rewardItemAnimationTime).scale[0]>1.19);
  near(sampleRewardReveal(reveal,0).scale[0],.01);
  near(sampleRewardReveal(reveal,1).scale[0],1);
});
test('title source bounce samples keys and enclosing cutscene instead of fabricated 5s dwell',()=>{
  const clip=reward.cinemaCurves.find(c=>c.curves.some(v=>v.PropertyName==='localScale'));
  const curve=clip.curves[0].Curve1;
  near(sampleCurve(curve,0),3);
  near(sampleCurve(curve,curve.m_Curve[2].time),1.2000000476837158);
  near(sampleCinemaClip(clip,10,.5)[0].values[0],1);
  assert.equal(reward.cutscenes.find(c=>c.pathId===clip.cutscenePathId).duration,.5);
});
test('refuses weighted or malformed curves and unsupported tween methods',()=>{
  assert.throws(()=>sampleCurve({m_Curve:[{time:0,value:1,weightedMode:1}]},0));
  assert.throws(()=>sampleCurve({m_Curve:[]},0));
  assert.throws(()=>sampleCurve({m_Curve:[{time:0,value:1}]},NaN));
  assert.throws(()=>sampleTween({duration:1,method:1,style:0},0));
});
test('actual victory timeline has time-zero Wwise event plus exact star events',()=>{
  const victory=load('animation/victory.json');
  const start=victory.events.find(x=>x.eventName==='PLAY_UI_BATTLEHUDVIEW_VICTORY');
  assert.equal(start.time,0);assert.equal(start.eventId,3083728376);
  for (const [suffix,time] of [['01',.8],['02',1.2],['03',1.6]]) {
    assert.ok(victory.events.some(x=>x.eventName===`PLAY_UI_BATTLEVICTORY_STAR_${suffix}` && Math.abs(x.time-time)<1e-6));
  }
});
