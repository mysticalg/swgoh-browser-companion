import test from 'node:test';
import assert from 'node:assert/strict';
import {createSoundPreferences,syncSoundPreferences} from '../sound-preferences.js';
import {restorePrivateBrowserPreferences} from '../private-browser-preferences.js';

function storage(values={}){const rows=new Map(Object.entries(values));return {getItem:key=>rows.get(key)??null,setItem:(key,value)=>rows.set(key,String(value))};}
function output(){let stops=0;const audio={volume:.45,setVolume(value){this.volume=value;},stop(){stops++;}},attributes={};return {audio,button:{textContent:'',setAttribute(key,value){attributes[key]=value;}},attributes,stops:()=>stops};}

test('async imported mute and zero effects volume update the existing label and audio without unmuting',async()=>{
 const saved=storage(),preferences=createSoundPreferences({storage:saved}),view=output();let enabled;
 const sync=()=>syncSoundPreferences({...view,preferences:preferences.read(),onEnabled:value=>{enabled=value;}});
 sync();assert.equal(view.button.textContent,'Sound on');
 await restorePrivateBrowserPreferences({location:new URL('https://private.invalid/game/'),document:{querySelector:()=>({content:'/game/'})},storage:saved,fetcher:async()=>Response.json({schema:1,values:{'swgoh-sound-enabled':'false','swgoh-sfx-volume':'0'}})});
 assert.deepEqual(sync(),{enabled:false,effectsVolume:0});assert.equal(enabled,false);assert.equal(view.button.textContent,'Sound off');assert.equal(view.attributes['aria-pressed'],'false');assert.equal(view.audio.volume,0);assert.equal(view.stops(),1);
 assert.equal(saved.getItem('swgoh-sound-enabled'),'false');assert.equal(saved.getItem('swgoh-sfx-volume'),'0');
});

test('normal setting changes re-read stored state and keep effects volume independent of the Sound toggle',()=>{
 const saved=storage({'swgoh-sound-enabled':'false','swgoh-sfx-volume':'.2'}),preferences=createSoundPreferences({storage:saved}),view=output();let enabled=true;
 const sync=()=>syncSoundPreferences({...view,preferences:preferences.read(),onEnabled:value=>{enabled=value;}});
 sync();assert.equal(enabled,false);assert.equal(view.audio.volume,.2);
 saved.setItem('swgoh-sound-enabled','true');sync();assert.equal(enabled,true);assert.equal(view.button.textContent,'Sound on');assert.equal(view.audio.volume,.2);
 saved.setItem('swgoh-sfx-volume','0');sync();assert.equal(enabled,true);assert.equal(view.audio.volume,0);assert.equal(saved.getItem('swgoh-sound-enabled'),'true');
 saved.setItem('swgoh-sound-enabled','false');sync();assert.equal(view.button.textContent,'Sound off');assert.equal(view.audio.volume,0);
});

test('a newer device mute survives preference import, and unavailable storage retains the known mute and volume',async()=>{
 const saved=storage({'swgoh-sound-enabled':'false','swgoh-sfx-volume':'0'}),preferences=createSoundPreferences({storage:saved}),view=output();
 await restorePrivateBrowserPreferences({location:new URL('https://private.invalid/game/'),document:{querySelector:()=>({content:'/game/'})},storage:saved,fetcher:async()=>Response.json({schema:1,values:{'swgoh-sound-enabled':'true','swgoh-sfx-volume':'1'}})});
 syncSoundPreferences({...view,preferences:preferences.read()});assert.equal(view.button.textContent,'Sound off');assert.equal(view.audio.volume,0);
 saved.getItem=()=>{throw Error('Unavailable');};
 assert.deepEqual(syncSoundPreferences({...view,preferences:preferences.read()}),{enabled:false,effectsVolume:0});assert.equal(view.button.textContent,'Sound off');
});

test('failed preference writes preserve explicit session toggles and volume until a stored change arrives',()=>{
 const saved=storage({'swgoh-sound-enabled':'false','swgoh-sfx-volume':'.2'}),preferences=createSoundPreferences({storage:saved}),view=output();
 const sync=()=>syncSoundPreferences({...view,preferences:preferences.read()});
 sync();saved.setItem=()=>{throw Error('Read-only');};
 preferences.setEnabled(true);sync();assert.equal(view.button.textContent,'Sound on');assert.equal(saved.getItem('swgoh-sound-enabled'),'false');
 preferences.setEffectsVolume(0);sync();assert.equal(view.audio.volume,0);assert.equal(saved.getItem('swgoh-sfx-volume'),'.2');
 preferences.setEnabled(false);sync();preferences.setEnabled(true);sync();assert.equal(view.button.textContent,'Sound on');assert.equal(view.audio.volume,0);
 preferences.refresh('swgoh-sound-enabled');sync();assert.equal(view.button.textContent,'Sound off');assert.equal(view.audio.volume,0);
 preferences.refresh('swgoh-sfx-volume');sync();assert.equal(view.audio.volume,.2);
});
