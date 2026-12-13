import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {compileNativeToastPresentation,sampleNativeChannel,sampleNativeMix,spriteContentRect,nativeSlice,nativeColor} from '../quest-toast-native-presentation.js';
const read=async name=>JSON.parse(await fs.readFile(new URL(`../assets/quest-toast-native/${name}.json`,import.meta.url),'utf8'));
const [manifest,prefab,animation,soundCues]=await Promise.all(['manifest','prefab','animation-curves','sound-cues'].map(read));
const native=compileNativeToastPresentation({manifest,prefab,animation,soundCues});

test('native nine-slice fixed borders and separate trim padding are preserved',()=>{
 const standard=manifest.sprites.find(s=>s.id==='toast_bg_standard'),completed=manifest.sprites.find(s=>s.id==='toast_bg_completed'),check=manifest.sprites.find(s=>s.id==='checkmark_complete');
 assert.deepEqual(nativeSlice(standard,410,142),{slice:'64 78 70 78 fill',width:'64px 78px 70px 78px'});
 assert.equal(nativeSlice(completed,406,144).width,'72px 78px 72px 78px');assert.throws(()=>nativeSlice(completed,406,142),RangeError);
 const rect=spriteContentRect(check,64,60);assert.equal(rect.width,64*52/76);assert.equal(rect.x,64*12/76);assert.equal(rect.height,60*52/76);
});
test('native streamed cubic keys retain coefficients and ignore sentinel records',()=>{
 const channel={storage:'streamed',keys:[{time:-3.4028234663852886e38,value:900,coefficients:[0,0,0,900]},{time:0,value:5,coefficients:[2,3,4,5]},{time:1,value:14,coefficients:[0,0,0,14]},{time:Infinity,value:99,coefficients:[0,0,0,99]}]};
 assert.equal(sampleNativeChannel(channel,-1),5);assert.equal(sampleNativeChannel(channel,.5),8);assert.equal(sampleNativeChannel(channel,1.5),14);
 assert.equal(sampleNativeChannel({storage:'constant',value:.8},100),.8);
});
test('director bindings resolve native clip targets and original intro/outro alpha',()=>{
 assert.equal(native.sample('Toast_Intro',0).Visuals['mColor.a'],0);assert.ok(Math.abs(native.sample('Toast_Intro',.55).Visuals['mColor.a']-1)<.00001);
 assert.equal(native.sample('Toast_Outro',0).Visuals['mColor.a'],1);assert.ok(Math.abs(native.sample('Toast_Outro',.583333).Visuals['mColor.a'])<.00001);
 assert.equal(native.labels.title.mFontSize,24);assert.equal(native.labels.description.mFontSize,18);assert.equal(native.labels.count.mFontSize,20);
 assert.equal(native.controller._checkmarkClaimUnmetSpriteName,'checkmark_complete_blue');
 assert.equal(native.sample('Toast_Complete',.1)['Objective Desc']['mColor.a'],.8588235378265381);
 assert.equal(native.sample('Toast_Complete_Claim_Unmet',.1)['Objective Desc'],undefined);
});
test('serialized timings, unweighted Hermite mix slopes and cue identities are retained',()=>{
 assert.equal(native.duration('Toast_Intro'),.55);assert.equal(native.duration('Toast_Complete'),.75);assert.equal(native.duration('Toast_Complete_Claim_Unmet'),.75);assert.equal(native.duration('Toast_Progress'),.5833333333333334);
 assert.equal(native.introOffset(0),410);assert.equal(native.introOffset(.55),0);assert.ok(native.introOffset(.2)>0&&native.introOffset(.2)<410);
 assert.equal(sampleNativeMix({m_Curve:[{time:0,value:0,outSlope:0},{time:1,value:1,inSlope:0}]},.5),.5);
 const cues=native.programs.get('Toast_Progress').cues;assert.deepEqual(cues.map(c=>[c.id,c.offset]),[[774923230,1/60],[210683367,.25]]);
 assert.equal(nativeColor({'mColor.r':1,'mColor.g':.8,'mColor.b':.2,'mColor.a':.5}),'rgba(255,204,51,0.5)');
});
