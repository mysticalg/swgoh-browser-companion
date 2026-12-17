import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs';import {webcrypto,createHash} from 'node:crypto';
import {createDialogueAudio} from '../cantina-custom-interactions/audio/player.js';
import {SELECTED_DIALOGUE_PUBLICATION as publication} from '../cantina-custom-interactions/publication-selection.js';
const bytes=new Uint8Array([9,8,7]),sha=createHash('sha256').update(bytes).digest('hex'),id='a'.repeat(64);
test('selected Conversation 1 speech retains natural timing and generation tools cannot stretch it',()=>{
 const read=name=>JSON.parse(fs.readFileSync(new URL('../assets/cantina-custom-interactions/audio/'+name,import.meta.url)));
 const delivery=read('delivery-settings.json'),manifest=read('generated-manifest.json');
 assert.equal(delivery.timeStretchAllowed,false);assert.equal(delivery.playbackRate,1);assert.equal(delivery.baseTempo,1);assert.equal(delivery.turnGapSeconds,.8);
 assert.equal(manifest.entries.length,3);
 for(const row of manifest.entries){assert.equal(row.duration,row.unprocessedDuration);assert.equal(row.identity.engine.postprocess.tempo,1);assert.equal(row.identity.engine.postprocess.timeStretch,false);assert(!row.pacingApplied);}
 for(const name of ['audition','audition_pacing','audio']){const source=fs.readFileSync(new URL('../tools/cantina_custom_interactions_'+name+'.py',import.meta.url),'utf8');assert(!/atempo=|rubberband=/.test(source));}
});
function fixture(status='ready',onBeforePlay){
 const sources=[];const context={state:'running',createGain:()=>({gain:{value:1},connect(){},disconnect(){}}),decodeAudioData:async()=>({duration:2}),createBufferSource(){const s={connect(){},disconnect(){},start(){s.started=true;},stop(){s.stopped=true;}};sources.push(s);return s;}};
 const audio=createDialogueAudio({context,destination:{},baseURL:'https://private.invalid/audio/',manifest:{entries:[{id,speaker:'VADER',text:'Test speech.',file:'classic/'+id+'.mp3',sha256:sha,status,duration:2}]},fetcher:async()=>new Response(bytes),crypto:webcrypto,onBeforePlay});
 return {audio,context,sources};
}
test('cached original/generated dialogue uses shared context, validates hashes, and stops on mute/dispose',async()=>{
 const f=fixture(),turn={speaker:'VADER',definition:'VADER',text:'Test speech.',voiceMode:'speech'};assert.equal(f.audio.play(turn),null);await f.audio.preload([turn]);const playing=f.audio.play(turn);assert.equal(playing.duration,2);assert.equal(f.sources.length,1);f.audio.setMuted(true);assert(f.sources[0].stopped);assert.equal(f.audio.play(turn),null);f.audio.dispose();assert.equal(f.audio.inspect().cached,0);
});
test('audition-only and pending generated audio never enter playback; nonverbal actors are never forced into human speech',async()=>{
 for(const status of ['audition-only','pending-review']){const f=fixture(status);await f.audio.preload([{speaker:'VADER',text:'Test speech.'}]);assert.equal(f.audio.inspect().readyLines,0);assert.equal(f.audio.play({definition:'VADER',text:'Test speech.',voiceMode:'speech'}),null);f.audio.dispose();}
 const f=fixture();await f.audio.preload([{speaker:'VADER',text:'Test speech.'}]);assert.equal(f.audio.play({definition:'VADER',text:'Test speech.',voiceMode:'vocalization-subtitle'}),null);f.audio.dispose();
});
test('manual character sample priority can veto automatic speech without losing cached dialogue or captions',async()=>{
 const f=fixture('ready',()=>false),turn={speaker:'VADER',definition:'VADER',text:'Test speech.',voiceMode:'speech'};await f.audio.preload([turn]);assert.equal(f.audio.play(turn),null);assert.equal(f.sources.length,0);assert.equal(f.audio.inspect().cached,1);f.audio.dispose();
});
test('classic mappings keep the requested 30 Ewok sounds and the exact Vader/Old Ben encounter separate from unknown transcripts',()=>{
 const selected='../assets/cantina-custom-interactions/metadata/'+publication.revision+'/';
 const db=JSON.parse(fs.readFileSync(new URL(selected+'database.json',import.meta.url))),manifest=JSON.parse(fs.readFileSync(new URL(selected+'classic-manifest.json',import.meta.url)));
 const ewoks=manifest.clips.filter(c=>c.identityScope==='species-ewok');assert.equal(ewoks.length,30);assert.deepEqual(ewoks.map(c=>Number(c.label)).sort((a,b)=>a-b),Array.from({length:30},(_,i)=>i+1));assert(ewoks.every(c=>c.definitions.includes('WICKET')&&c.mappingReviewed));
 const empireEwoks=manifest.clips.filter(c=>c.identityScope==='species-ewok-empire-at-war');assert.equal(empireEwoks.length,34);assert(empireEwoks.every(c=>c.definitions.includes('WICKET')&&c.mappingReviewed));
 const trandoshan=manifest.clips.filter(c=>c.identityScope==='species-trandoshan-game-performance'||c.identityScope==='species-trandoshan-prequel-performance');assert.equal(trandoshan.length,71);assert(trandoshan.every(c=>c.definitions.includes('BOSSK')&&c.mappingReviewed));assert.equal(manifest.coverage.voiceboxReadySamples,1225);
 const waiting=manifest.clips.find(c=>c.sourceURL.endsWith('/vader/waiting.mp3'));assert(waiting);assert.equal(waiting.transcriptStatus,'verified');const exchange=db.exchanges.find(e=>e.id==='vader-waits-for-old-ben:forward');assert.equal(exchange.turns[0].classicAudioId,waiting.id);assert.equal(exchange.to,'OLDBENKENOBI');assert.equal(exchange.turns[0].kind,'quote');
 assert(manifest.clips.filter(c=>c.runtimeMapping==='edited-joke-excluded-from-character-pool').every(c=>!c.mappingReviewed));
});
