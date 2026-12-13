import test from 'node:test';import assert from 'node:assert/strict';
import {browserPreferenceKey,collectBrowserPreferences,restorePrivateBrowserPreferences} from '../private-browser-preferences.js';
const storage=rows=>{const map=new Map(Object.entries(rows));return {get length(){return map.size;},key:n=>[...map.keys()][n],getItem:k=>map.get(k)??null,setItem:(k,v)=>map.set(k,v)};};
test('export includes only companion history and presentation settings, never arbitrary browser credentials',()=>{
 const data=collectBrowserPreferences(storage({'swgoh-ui-setting-v1:smartcrystals':'750','swgoh-privacy-mode':'true','unrelated-password':'secret','authid':'secret'}));
 assert.deepEqual(data,{schema:1,values:{'swgoh-ui-setting-v1:smartcrystals':'750','swgoh-privacy-mode':'true'}});
});
test('real scene preferences are whitelisted without admitting arbitrary scene keys',()=>{
 assert.equal(browserPreferenceKey('swgoh-scene-view-v1'),true);assert.equal(browserPreferenceKey('swgoh-cantina-variant-v1'),true);assert.equal(browserPreferenceKey('swgoh-scene-credentials'),false);
});
test('visiting a staged empty server does not prevent the later completed migration',async()=>{
 const local=storage({});let saved={schema:1,values:{}};
 const context={location:new URL('https://private.invalid/game/'),document:{querySelector:()=>({content:'/game/'})},storage:local,fetcher:async()=>({ok:true,json:async()=>saved})};
 await restorePrivateBrowserPreferences(context);assert.equal(local.getItem('swgoh-private-preferences-imported-v1'),null);
 saved={schema:1,values:{'swgoh-cantina-variant-v1':'modern'}};assert.deepEqual(await restorePrivateBrowserPreferences(context),{imported:1});assert.equal(local.getItem('swgoh-cantina-variant-v1'),'modern');
});
test('private settings import precedes app startup once and preserves newer device choices',async()=>{
 const local=storage({'swgoh-privacy-mode':'false'}),calls=[];
 const context={location:new URL('https://private.invalid/game/'),document:{querySelector:()=>({content:'/game/'})},storage:local,fetcher:async url=>{calls.push(url);return {ok:true,json:async()=>({schema:1,values:{'swgoh-privacy-mode':'true','swgoh-ui-setting-v1:smartcrystals':'750','token':'never'}})};}};
 assert.deepEqual(await restorePrivateBrowserPreferences(context),{imported:1});assert.equal(local.getItem('swgoh-privacy-mode'),'false');assert.equal(local.getItem('token'),null);await restorePrivateBrowserPreferences(context);assert.equal(calls.length,1);assert.equal(calls[0],'/game/api/browser-settings');
});
