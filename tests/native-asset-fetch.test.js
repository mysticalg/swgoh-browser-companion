import test from 'node:test';
import assert from 'node:assert/strict';
import {createRevalidatingNativeAssetFetch} from '../native-asset-fetch.js';

test('only explicit force-cache changes; original init, signal, headers and credentials remain intact', async () => {
  const signal = new AbortController().signal, headers = {'X-Fixture': 'one'}, init = Object.freeze({cache:'force-cache',signal,headers,credentials:'omit',method:'GET',redirect:'error'});
  let received;const result = new Response('same response'), wrapped = createRevalidatingNativeAssetFetch((input, options) => {received={input,options};return result;});
  assert.equal(await wrapped('/app/assets/file.glb',init),result);assert.equal(init.cache,'force-cache');assert.equal(received.options.cache,'default');
  assert.equal(received.options.signal,signal);assert.equal(received.options.headers,headers);assert.equal(received.options.credentials,'omit');assert.equal(received.options.redirect,'error');
});
test('other cache modes and absent init are passed through without a second request or mutation', () => {
  const calls=[], wrapped=createRevalidatingNativeAssetFetch((input,init)=>calls.push({input,init}));
  wrapped('/asset');for(const cache of ['default','no-cache','reload','no-store','only-if-cached']){const init={cache};wrapped('/asset',init);assert.equal(calls.at(-1).init,init);}
  assert.equal(calls.length,6);assert.equal(calls[0].init,undefined);
});
test('Request cache is overridden without replacing the request or its other fields; explicit init wins', () => {
  const request=new Request('https://static.invalid/asset',{cache:'force-cache',credentials:'omit'}),calls=[];
  const wrapped=createRevalidatingNativeAssetFetch((input,init)=>calls.push({input,init}));wrapped(request);
  assert.equal(calls[0].input,request);assert.equal(calls[0].init.cache,'default');assert.equal(request.cache,'force-cache');
  const init={cache:'reload'};wrapped(request,init);assert.equal(calls[1].init,init);
});
test('transport failure propagates once with no retry or new account/state behavior', async () => {
  let count=0;const failure=Error('fixture failure'),wrapped=createRevalidatingNativeAssetFetch(async()=>{count++;throw failure;});
  await assert.rejects(wrapped('/asset',{cache:'force-cache'}),e=>e===failure);assert.equal(count,1);assert.throws(()=>createRevalidatingNativeAssetFetch(null));
});
