import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs/promises';
import {compileSmartRunNativePresentation,sampleRewardCurve} from '../smart-run-native-presentation.js';
const read=async name=>JSON.parse(await fs.readFile(new URL('../assets/smart-run-native-rewards/'+name,import.meta.url),'utf8'));
const input={manifest:await read('manifest.json'),rewardsLayout:await read('layout/rewards.json'),victoryLayout:await read('layout/victory.json'),currencyLayout:await read('layout/currencyCell.json'),rewardsAnimation:await read('animation/rewards.json'),victoryAnimation:await read('animation/victory.json'),rewardsPrefab:await read('prefabs/rewards.json')};
test('native window, Continue, clipping and starless main program use source fields',()=>{
 const p=compileSmartRunNativePresentation(input);assert.deepEqual(p.roles.window.authoredRectTopLeft,[227.5,30,825,660]);
 assert.equal(p.victoryDuration,3);assert.equal(p.buttonState._audioEventKey,'PLAY_UI_BATTLEVICTORY_CONTINUECLICKED');assert.equal(p.controller._rewardItemAnimationTime,Math.fround(.15));
 assert.equal(p.clip[2],753);assert.equal(p.clip[3],399);assert.equal(p.victoryEvents.length,1);assert.equal(p.victoryEvents[0].eventId,3083728376);
 assert(!p.victoryWidgets.some(w=>/star/i.test(w.name)));assert.equal(p.cellWidgets.length,3);assert.equal(p.sprite('panel_default').bordersLTRB[0],62);
});
test('original curves fade and move the celebration, reveal the title/items and hide',()=>{
 const p=compileSmartRunNativePresentation(input);assert.equal(p.sampleVictory(0).alpha,0);assert.equal(p.sampleVictory(.5).alpha,1);assert.equal(p.sampleVictory(3).alpha,0);
 assert.equal(p.sampleVictory(0).y,151.25);assert.equal(p.sampleVictory(1.3).y,0);
 assert.equal(p.sampleRewards(0).alpha,0);assert.equal(p.sampleRewards(1).alpha,1);assert.equal(p.sampleRewards(.5).titleAlpha,1);
 assert(p.sampleCell(.15*.7002913951873779).scale>1);assert.equal(p.sampleCell(1).scale,1);assert.equal(p.sampleCell(0).alpha,0);
 assert.equal(p.sampleHide(0),1);assert.equal(p.sampleHide(1),0);
});
test('weighted unknown curves are rejected; missing axes retain their explicit default',()=>{
 assert.equal(sampleRewardCurve(null,0,7),7);assert.throws(()=>sampleRewardCurve({m_Curve:[{time:0,value:1,weightedMode:1}]},0),/weighted/);
});
