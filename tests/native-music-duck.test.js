import test from 'node:test';
import assert from 'node:assert/strict';
import {createNativeMusicDucker} from '../native-music-duck.js';
import {createAudioLayer} from '../cantina-audio-layer.js';

test('victory ducking restores the latest user volume without restarting music',async()=>{
 let starts=0;const media={play:async()=>{starts++;},pause(){},removeAttribute(){},load(){}};
 const layer=createAudioLayer({media,volume:.37}),duck=createNativeMusicDucker();
 const release=duck.add(layer);await layer.select('original.ogg');assert.equal(starts,1);
 duck.set('mission-complete',true);assert.equal(media.volume,0);
 layer.setVolume(.8);assert.equal(media.volume,0);
 duck.set('mission-complete',false);assert.equal(media.volume,.8);assert.equal(starts,1);
 layer.setVolume(0);duck.set('next',true);duck.set('next',false);assert.equal(media.volume,0);
 release();layer.destroy();
});
test('owners are independent, idempotent and cover layers created during a sting',()=>{
 const duck=createNativeMusicDucker(),values=[];duck.set('one',true);duck.set('one',true);
 const release=duck.add({setDucked:v=>values.push(v)});assert.deepEqual(values,[true]);
 duck.set('two',true);duck.set('one',false);assert.equal(duck.active,true);assert.equal(values.at(-1),true);
 duck.set('two',false);assert.equal(duck.active,false);assert.equal(values.at(-1),false);
 release();const before=values.length;duck.set('three',true);assert.equal(values.length,before);
});
