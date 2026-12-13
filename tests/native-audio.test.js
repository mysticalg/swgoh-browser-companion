import test from 'node:test';
import assert from 'node:assert/strict';
import {createNativeAudio,createRefillObserver} from '../native-audio-controller.js';
import {createAudioLayer} from '../cantina-audio-layer.js';
test('native samples are gesture-gated, cached, throttled and muted',async()=>{
 let on=true,time=0,fetches=0,starts=0,stops=0,decodes=0;
 const context={state:'running',destination:{},resume:async()=>{},createGain:()=>({gain:{value:0},connect(){}}),decodeAudioData:async()=>{decodes++;return {};},createBufferSource:()=>({connect(){},disconnect(){},start(){starts++;},stop(){stops++;}})};
 const audio=createNativeAudio({contextFactory:()=>context,fetchBuffer:async()=>{fetches++;return new ArrayBuffer(1);},urls:{'energy-refill':'sample'},enabled:()=>on,now:()=>time});
 assert.equal(audio.context,null);assert.equal(await audio.play('energy-refill'),false);assert.equal(fetches,0);await audio.unlock();assert.equal(audio.context,context);assert.equal(await audio.play('energy-refill'),true);assert.equal(await audio.play('energy-refill'),false);time=800;await audio.play('energy-refill');assert.equal(fetches,1);assert.equal(decodes,1);assert.equal(starts,2);on=false;audio.stop();assert.equal(stops,2);assert.equal(await audio.play('energy-refill'),false);audio.setVolume(10);assert.equal(audio.volume,1);
});
test('refill observer ignores history, duplicates and unsuccessful requests',()=>{
 const cues=[],observe=createRefillObserver(name=>cues.push(name)),row={id:1,level:'success',message:'Manual Regular refill verified · +120 energy'};observe([row]);observe([row,{...row,id:2,level:'warning'},{...row,id:3,message:'Refill requested'}]);assert.equal(cues.length,0);observe([{...row,id:4}]);observe([{...row,id:4}]);assert.equal(cues.length,1);
});

test('local tracks loop, respect volume, visibility and master mute',async()=>{
 let on=true,visible=true,plays=0,pauses=0;const media={play:async()=>{plays++;},pause(){pauses++;},removeAttribute(){},load(){}};
 const layer=createAudioLayer({media,enabled:()=>on,visible:()=>visible});await layer.select('local-native-audio/music.ogg');assert.equal(media.loop,true);assert.equal(plays,1);on=false;await layer.sync();assert.equal(plays,1);on=true;visible=false;await layer.sync();assert.equal(plays,1);visible=true;await layer.sync();assert.equal(plays,2);layer.setVolume(.7);assert.equal(media.volume,.7);layer.setLoop(false);assert.equal(media.loop,false);await layer.toggle();assert.equal(layer.playing,false);assert.ok(pauses>=3);layer.destroy();
});
test('autoplay rejection stays recoverable on a later user gesture',async()=>{
 let blocked=true,plays=0;const media={pause(){},play(){plays++;return blocked?Promise.reject(Error('gesture required')):Promise.resolve();},removeAttribute(){},load(){}};
 const layer=createAudioLayer({media});assert.equal(await layer.select('local-native-audio/music.ogg'),false);assert.equal(layer.playing,true);blocked=false;await layer.sync();assert.equal(plays,2);layer.destroy();
});
