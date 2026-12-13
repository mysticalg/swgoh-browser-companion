import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import {createDialogueDatabase} from '../cantina-custom-interactions/database.js';import {appendRelationshipExpansion,relationshipExpansion} from '../cantina-custom-interactions/relationship-expansion.js';
test('relationship expansion preserves all existing identities/scene IDs and adds coherent original exchanges in both directions',()=>{
 const raw=JSON.parse(fs.readFileSync(new URL('../assets/cantina-custom-interactions/database.json',import.meta.url))),before=JSON.stringify(raw),expanded=appendRelationshipExpansion(raw),db=createDialogueDatabase(expanded);
 assert.equal(JSON.stringify(raw),before);assert.equal(expanded.exchanges.length,raw.exchanges.length+8);assert.deepEqual(expanded.exchanges.slice(0,raw.exchanges.length),raw.exchanges);
 for(const p of relationshipExpansion.pairs)for(const reverse of [false,true]){const from=reverse?p.b:p.a,to=reverse?p.a:p.b,e=db.lookup(from,to);assert.equal(e.from,from);assert.equal(e.to,to);assert.deepEqual(e.turns.map(t=>t.text),reverse?p.ba:p.ab);assert(e.turns.every(t=>t.kind==='original'));assert.equal(e.conditions.canonMeetingClaim,false);assert.equal(expanded.sources[e.source].verified,'2026-12-13');}
 assert.throws(()=>appendRelationshipExpansion(expanded),/collision/);
});
