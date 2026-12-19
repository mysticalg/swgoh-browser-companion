// Full built HTTPS/subpath smoke using cached data only. No real network/action.
import fs from 'node:fs/promises';import path from 'node:path';import assert from 'node:assert/strict';import {fileURLToPath} from 'node:url';import {chromium} from '@playwright/test';
const base=fileURLToPath(new URL('../work/private-app-build/',import.meta.url)),fallback=fileURLToPath(new URL('../dist/',import.meta.url)),out=new URL('../work/private-deployment/browser/',import.meta.url);await fs.mkdir(out,{recursive:true});
const cachedPath=process.env.SWGOH_CACHED_STATUS||new URL('../work/post-load-cached-status.json',import.meta.url);const data=JSON.parse(await fs.readFile(cachedPath,'utf8'));data.nonce='fixture-only';data.busy=false;if(data.multiRun)data.multiRun.running=false;
const origin='https://private.invalid',prefix='/starwars/',requests=[],errors=[],mutations=[];
const mime={'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json','.webp':'image/webp','.png':'image/png','.glb':'model/gltf-binary','.ttf':'font/ttf','.wav':'audio/wav','.ogg':'audio/ogg'};
const browser=await chromium.launch({headless:true,args:['--renderer-process-limit=1','--num-raster-threads=1']});
try{
 const page=await browser.newPage({viewport:{width:1280,height:720},reducedMotion:'reduce'});page.setDefaultTimeout(60000);page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',async route=>{
  const request=route.request(),url=new URL(request.url());
  if(request.method()!=='GET'){mutations.push(url.pathname);return route.abort();}
  if(url.origin!==origin||!url.pathname.startsWith(prefix)){errors.push('Request escaped private prefix: '+url.pathname);return route.abort();}
  const relative=url.pathname.slice(prefix.length);requests.push(relative);
  if(relative==='api/browser-settings')return route.fulfill({json:{schema:1,values:{'swgoh-privacy-mode':'true','swgoh-sound-enabled':'false'}}});
  if(relative==='api/status')return route.fulfill({json:data});
  if(relative==='api/actions')return route.fulfill({json:{actions:[]}});
  if(relative==='api/telemetry-history')return route.fulfill({json:{version:1,events:[],cursor:0,hasMore:false}});
  if(relative.startsWith('api/'))return route.fulfill({json:{}});
  try{
   let file=path.resolve(base,relative||'index.html');if(!file.startsWith(base))throw Error('Path escaped');
   let bytes;try{bytes=await fs.readFile(file);}catch{file=path.resolve(fallback,relative);if(!file.startsWith(fallback))throw Error('Path escaped');bytes=await fs.readFile(file);}
   return route.fulfill({body:bytes,contentType:mime[path.extname(file)]||'application/octet-stream'});
  }catch{errors.push('Missing private asset: '+relative);return route.fulfill({status:404,body:''});}
 });
 await page.goto(origin+prefix,{waitUntil:'domcontentloaded'});await page.waitForFunction(()=>window.__game&&document.querySelector('#loading').hidden);await page.evaluate(()=>document.fonts.ready);
 assert.ok(requests.includes('api/browser-settings'));assert.ok(requests.includes('api/status'));assert.ok(requests.includes('local-native-audio/manifest.json'));
 await page.locator('#account').click();await page.waitForSelector('#accountdialog[open]');
 const fonts=await page.locator('#accountstatus').evaluate(n=>getComputedStyle(n).fontFamily);assert.ok(fonts.includes('SWGoHNativeUI'));
 assert.equal(await page.locator('#accountlink').isVisible(),false);assert.equal(await page.locator('#opencompanion').isVisible(),false);
 await page.locator('#viewallaccounts').click();await page.locator('.altbalancecard').first().waitFor();
 const cards=await page.locator('.altbalancecard').count();assert.equal(cards,data.accountBalances.accounts.length);
 const resetTexts=await page.locator('.altdailyreset').allTextContents();assert.equal(resetTexts.length,cards);assert.ok(resetTexts.every(text=>!text.includes('unavailable')));
 await page.locator('#accountclose').click();await page.waitForFunction(()=>!window.__game.cantinaBuildState.building);
 assert.equal(await page.evaluate(()=>window.__game.cantinaBuildState.accounts),data.accountBalances.accounts.length);
 assert.deepEqual(mutations,[]);assert.deepEqual(errors,[]);
 await page.screenshot({path:fileURLToPath(new URL('private-subpath.png',out))});
 await fs.writeFile(new URL('report.json',out),JSON.stringify({passed:true,privatePrefix:true,preferenceBootstrap:true,nativeAudioPrivateManifest:true,nativeFonts:true,accountCards:cards,nativeResetLabels:resetTexts.length,requests:requests.length,mutations,errors},null,2));
 console.log(JSON.stringify({passed:true,requests:requests.length,mutations:0,errors:0}));
}finally{await browser.close();}
