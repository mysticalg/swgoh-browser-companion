import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs/promises';
import {chromium} from './browser-test-support.js';

test('local browser cache semantics: default revalidates mutable URLs; force-cache behavior is explicit', {timeout:30000}, async () => {
  let version = 'one';const calls = [];
  const wrapperSource=await fs.readFile('native-asset-fetch.js','utf8');
  const server = http.createServer((req,res) => {
    if (req.url === '/') {res.setHeader('Content-Type','text/html');res.end('<!doctype html><link rel="icon" href="data:,">');return;}
    if (req.url === '/native-asset-fetch.js') {res.setHeader('Content-Type','text/javascript');res.end(wrapperSource);return;}
    if (!req.url.startsWith('/starwars/assets/')) {res.statusCode=404;res.end();return;}
    calls.push({path:req.url,conditional:req.headers['if-none-match']||null});
    res.setHeader('Cache-Control','private, no-cache, max-age=0, must-revalidate');res.setHeader('Vary','Accept-Encoding');
    res.setHeader('ETag','W/"fixture-'+version+'"');
    if (req.headers['if-none-match']==='W/"fixture-'+version+'"') {res.statusCode=304;res.end();return;}
    res.setHeader('Content-Type','text/plain');res.end(version);
  });
  await new Promise(r=>server.listen(0,'127.0.0.1',r));const origin='http://127.0.0.1:'+server.address().port;
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try {
    const page=await browser.newPage();await page.goto(origin);await page.evaluate(async()=>{window.wrapped=(await import('/native-asset-fetch.js')).createRevalidatingNativeAssetFetch(fetch);});
    const get=(name,cache)=>page.evaluate(async({name,cache})=>(await (name==='wrapped'?window.wrapped:fetch)('/starwars/assets/'+name+'.txt',{cache})).text(),{name,cache});
    assert.equal(await get('default','default'),'one');assert.equal(await get('forced','force-cache'),'one');assert.equal(await get('wrapped','force-cache'),'one');version='two';
    const normal=await get('default','default'),forced=await get('forced','force-cache');assert.equal(normal,'two');
    const corrected=await get('forced','no-cache');assert.equal(corrected,'two');
    const wrapped=await get('wrapped','force-cache');assert.equal(wrapped,'two');
    const report={schema:1,localOnly:true,responseCacheControl:'private, no-cache, max-age=0, must-revalidate',
      defaultGetsNewBytes:normal==='two',forceCacheGetsNewBytes:forced==='two',explicitNoCacheGetsNewBytes:corrected==='two',injectedWrapperGetsNewBytes:wrapped==='two',calls};
    await fs.mkdir('work/native-asset-cache-policy',{recursive:true});await fs.writeFile('work/native-asset-cache-policy/browser-cache-semantics.json',JSON.stringify(report,null,2));
    console.log(JSON.stringify(report));
  } finally {await browser.close();server.closeAllConnections();await new Promise(r=>server.close(r));}
});
