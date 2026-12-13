import test from 'node:test';import assert from 'node:assert/strict';import {createParentAdapter} from '../cantina-custom-interactions/parent-adapter.js';
test('parent adapter suppresses hidden clicks and disposes injected view without owning audio resources',async()=>{
 let plays=0,disposed=0,stops=0;const adapter=createParentAdapter({database:{},characters:{},seed:'test',isOwned:()=>true,isCurrent:()=>true,safePairs:()=>[],requestConversation:()=>null,viewFactory:()=>({show(){},hide(){},update(){},dispose(){disposed++;}}),voicebox:{stop(){stops++;},playCharacter(){plays++;return null;}}});
 adapter.setActors([],'revision');assert.equal(adapter.frame(0),null);await adapter.clickCharacter({},'roster');assert.equal(plays,1);adapter.setPolicy({privacy:true});await adapter.clickCharacter({},'cantina');assert.equal(plays,1);assert.deepEqual(adapter.recommendCohort({}),[]);adapter.dispose();adapter.dispose();assert.equal(disposed,1);assert(stops>0);assert.equal(adapter.frame(1),null);
});
