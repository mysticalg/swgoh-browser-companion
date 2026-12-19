import test from 'node:test';
import assert from 'node:assert/strict';
import {nativeCantinaChannels,loadNativeCantinaChannels,CANTINA_AUDIO_STATE} from '../native-cantina-audio.js';
const base='http://127.0.0.1:5185/local-native-audio/manifest.json',manifest={version:1,localOnly:true,stateEvent:{id:3554964874,group:804877345,state:1517901844},channels:{music:{eventId:935928438,url:'music.ogg'},ambience:{eventId:3554964874,url:'ambience.ogg'}}};
test('recovered Home Base state and music event resolve isolated local channels',()=>{
 assert.equal(CANTINA_AUDIO_STATE.musicContainerId,12003944);assert.deepEqual(nativeCantinaChannels(manifest,base),{music:'http://127.0.0.1:5185/local-native-audio/music.ogg',ambience:'http://127.0.0.1:5185/local-native-audio/ambience.ogg'});
 assert.deepEqual(nativeCantinaChannels({...manifest,stateEvent:{...manifest.stateEvent,state:0}},base),{});
});
test('remote sources, traversal and unverified manifests cannot become native audio',()=>{
 assert.deepEqual(nativeCantinaChannels(manifest,'https://example.com/local-native-audio/manifest.json'),{});
 assert.deepEqual(nativeCantinaChannels({...manifest,localOnly:false},base),{});
 assert.deepEqual(nativeCantinaChannels({...manifest,channels:{music:{eventId:935928438,url:'../assets/music.ogg'}}},base),{});
});
test('missing local cache fails quietly and public builds make no native audio request',async()=>{
 let requests=0;const fetcher=async()=>{requests++;return {ok:false};};assert.deepEqual(await loadNativeCantinaChannels({base,fetcher}),{});assert.equal(requests,1);assert.deepEqual(await loadNativeCantinaChannels({base:'https://example.com/manifest.json',fetcher}),{});assert.equal(requests,1);
 assert.deepEqual(await loadNativeCantinaChannels({base,fetcher:async()=>{throw Error('offline');}}),{});
});

test('opted-in private HTTPS app keeps native channels inside its authenticated prefix',async()=>{
 const privateBase='/game',privateOrigin='https://private.invalid',remote=privateOrigin+privateBase+'/local-native-audio/manifest.json',context={privateBase,privateOrigin};
 assert.deepEqual(nativeCantinaChannels(manifest,remote),{});
 assert.equal(nativeCantinaChannels(manifest,remote,context).music,privateOrigin+'/game/local-native-audio/music.ogg');
 for(const bad of ['https://elsewhere.invalid/game/local-native-audio/manifest.json',privateOrigin+'/other/local-native-audio/manifest.json'])assert.deepEqual(nativeCantinaChannels(manifest,bad,context),{});
 let requests=0;const result=await loadNativeCantinaChannels({base:remote,...context,fetcher:async()=>{requests++;return {ok:true,json:async()=>manifest};}});assert.equal(requests,1);assert.ok(result.ambience);
});
