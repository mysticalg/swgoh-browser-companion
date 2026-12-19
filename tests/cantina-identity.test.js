import test from 'node:test';import assert from 'node:assert/strict';import {accountActorIdentity,selectedCantinaPortrait} from '../cantina-identity.js';import {selectWanderingPatrons} from '../cantina-roster-patrons.js';
const catalogue={units:{AHSOKATANO:'ahsoka',HANSOLO:'han',JEDIKNIGHTCONSULAR:'jediconsular',VISASMARR:'visas_marr'},playerPortraits:{PLAYERPORTRAIT_VISAS:'visas_marr'},portraits:{},portraitAliases:{}};
test('selected account portrait never silently becomes another owned visitor',()=>{const a={allyCode:'111222333',rosterConfirmed:true,ownedDefinitions:['AHSOKATANO'],portraitId:'PLAYERPORTRAIT_VISAS',fallbackDefinition:'AHSOKATANO'};const id=accountActorIdentity(a,catalogue);assert.equal(id.modelKey,'visas_marr');assert.equal(id.definition,'VISASMARR');assert.equal(id.source,'selected-account-portrait');const missing=accountActorIdentity({...a,portraitId:'PLAYERPORTRAIT_KELDOR'},catalogue);assert.equal(missing.modelKey,'');assert.equal(missing.modelMissing,true);assert.notEqual(missing.definition,'AHSOKATANO');});
test('explicit Consular portrait spelling and absent-portrait fallback are identified',()=>{const known=accountActorIdentity({portraitId:'PLAYERPORTRAIT_JEDICONSULAR',portraitTexture:'tex.vanity_jediconsular'},catalogue);assert.equal(known.definition,'JEDIKNIGHTCONSULAR');const fallback=accountActorIdentity({fallbackDefinition:'HANSOLO'},catalogue);assert.equal(fallback.modelKey,'han');assert.equal(fallback.source,'confirmed-owned-roster-fallback');});
test('baseline owned extras diversify actual models and exclude account representatives',()=>{const accounts=Array.from({length:4},(_,i)=>({allyCode:String(111222333+i),rosterConfirmed:true,ownedDefinitions:['AHSOKATANO','VADER','JEDIKNIGHTCONSULAR','HANSOLO','PRINCESSLEIA','MACEWINDU']}));const excluded=new Map(accounts.map(a=>[a.allyCode,new Set(['AHSOKATANO'])]));const rows=selectWanderingPatrons(accounts,{excludeByAccount:excluded});assert.equal(rows.length,4);assert.equal(new Set(rows.map(r=>r.modelKey)).size,4);assert.ok(rows.every(r=>r.definition!=='AHSOKATANO'&&r.role==='owned-extra'&&r.account.ownedDefinitions.includes(r.definition)));});


test('missing selected portrait metadata agrees with the existing account picture cache without proving ownership',()=>{
 const definitions={PLAYERPORTRAIT_VISAS:{texture:'tex.vanity_visas'}};
 assert.deepEqual(selectedCantinaPortrait({reported:'',cached:'playerportrait:PLAYERPORTRAIT_VISAS',definitions}),{portraitId:'PLAYERPORTRAIT_VISAS',portraitSource:'last-confirmed-local'});
 assert.equal(selectedCantinaPortrait({reported:'PLAYERPORTRAIT_KELDOR',cached:'playerportrait:PLAYERPORTRAIT_VISAS',definitions}).portraitId,'PLAYERPORTRAIT_KELDOR');
 for(const reported of [0,'0'])assert.equal(selectedCantinaPortrait({reported,cached:'playerportrait:PLAYERPORTRAIT_VISAS',definitions}).portraitId,'');
 assert.equal(selectedCantinaPortrait({cached:'charui_ahsoka',definitions}).portraitId,'');
 assert.equal(selectedCantinaPortrait({cached:'playerportrait:UNKNOWN',definitions}).portraitId,'');
 const identity=accountActorIdentity({portraitId:'PLAYERPORTRAIT_VISAS',portraitSource:'last-confirmed-local',ownedDefinitions:[]},catalogue);
 assert.equal(identity.definition,'VISASMARR');assert.match(identity.selectionReason,/last confirmed/);
});
