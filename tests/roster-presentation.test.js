import test from 'node:test';
import assert from 'node:assert/strict';
import {rosterFrame,rosterRelicBadge} from '../roster-presentation.js';
test('native roster frames follow gear and alignment without inventing relic ranks',()=>{
 assert.equal(rosterFrame({type:1,gear:7}),'TierHighlight7');
 assert.equal(rosterFrame({type:1,gear:13,alignment:2}),'TierHighlight13_light');
 assert.equal(rosterFrame({type:1,gear:13,alignment:3}),'TierHighlight13_dark');
 assert.equal(rosterFrame({type:2,gear:13}),null);
 assert.equal(rosterRelicBadge({type:1,relic:0,alignment:2}),null);
 assert.equal(rosterRelicBadge({type:1,relic:5,alignment:3}),'icon_relic_badge_DS');
});
