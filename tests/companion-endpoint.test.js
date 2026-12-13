import test from 'node:test';import assert from 'node:assert/strict';
import {companionEndpoint} from '../companion-endpoint.js';
const context=(url,base)=>({location:new URL(url),document:{querySelector:()=>base===undefined?null:{content:base}}});
test('local and existing bridge routing remain explicit',()=>{
 assert.deepEqual(companionEndpoint(context('http://127.0.0.1:5185/')),{local:true,privateServer:false,supported:true,apiBase:''});
 assert.equal(companionEndpoint(context('https://mysticalg.github.io/app/')).apiBase,'http://127.0.0.1:5185');
 assert.equal(companionEndpoint(context('https://unrelated.invalid/')).supported,false);
});
test('private HTTPS subpath uses only the opted-in same-origin prefix',()=>{
 assert.deepEqual(companionEndpoint(context('https://private.invalid/game/','/game/')),{local:false,privateServer:true,supported:true,apiBase:'/game'});
 for(const [url,base] of [['http://private.invalid/game/','/game/'],['https://private.invalid/other/','/game/'],['https://private.invalid/game/','https://elsewhere.invalid/'],['https://private.invalid/game/','//elsewhere/'],['https://private.invalid/game/','/game/../']])assert.equal(companionEndpoint(context(url,base)).privateServer,false);
});
