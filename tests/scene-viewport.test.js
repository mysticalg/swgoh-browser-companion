import test from 'node:test';
import assert from 'node:assert/strict';
import {sceneViewport} from '../scene-viewport.js';
test('hidden Roster-to-Cantina target uses existing logical renderer dimensions without unhiding',()=>{
 const canvas={hidden:true,clientWidth:0,clientHeight:0,width:2922,height:1644};
 const renderer={getSize:target=>target.set(1461,822)};
 assert.deepEqual(sceneViewport(canvas,renderer),{width:1461,height:822});assert.equal(canvas.hidden,true);
});
test('visible canvas resize wins, mixed missing dimensions fall back, no invented one-pixel aspect',()=>{
 assert.deepEqual(sceneViewport({clientWidth:980,clientHeight:620},{getSize(){throw Error('unused');}}),{width:980,height:620});
 assert.deepEqual(sceneViewport({clientWidth:390,clientHeight:0},{getSize:t=>t.set(980,740)}),{width:390,height:740});
 assert.deepEqual(sceneViewport({ownerDocument:{defaultView:{innerWidth:1280,innerHeight:720}}}),{width:1280,height:720});
 assert.throws(()=>sceneViewport({clientWidth:0,clientHeight:0}),/viewport unavailable/);
});
