import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {build,preview} from 'vite';
import {chromium} from './browser-test-support.js';

test('native presentation uses exact crop/font assets, confirmed feed, bounded slots and safe lifecycle', {timeout:120000},async()=>{
 const root=fileURLToPath(new URL('../',import.meta.url)),work=new URL('../work/quest-toast-presentation/',import.meta.url);await fs.mkdir(work,{recursive:true});
 await build({configFile:false,root,base:'/',logLevel:'error',build:{outDir:'work/quest-toast-presentation-build',emptyOutDir:true,rollupOptions:{input:fileURLToPath(new URL('./fixtures/quest-toast-presentation/index.html',import.meta.url))}}});
 const server=await preview({configFile:false,root,build:{outDir:'work/quest-toast-presentation-build'},preview:{host:'127.0.0.1',port:0},logLevel:'error'}),origin=server.resolvedUrls.local[0].replace(/\/$/,'');
 let browser;const errors=[],blocked=[],requests=[],reports=[];
 try{
  browser=await chromium.launch({channel:process.env.QUEST_TOAST_PRESENTATION_BROWSER||'msedge',headless:true,args:['--renderer-process-limit=1']});
  const page=await browser.newPage({viewport:{width:1280,height:900},reducedMotion:'no-preference'});
  page.on('pageerror',e=>errors.push(String(e)));page.on('console',e=>{if(e.type()==='error')errors.push(e.text());});
  await page.route('**/*',route=>{const r=route.request();requests.push(r.url());if(r.method()!=='GET'||!r.url().startsWith(origin+'/')||r.url().includes('/api/')){blocked.push(r.url());return route.abort();}return route.continue();});
  await page.goto(origin+'/tests/fixtures/quest-toast-presentation/');await page.waitForFunction(()=>window.toastFixture?.ready);
  await page.evaluate(async()=>{await document.fonts.load('700 24px SWGoHToastTrade');await document.fonts.load('700 24px SWGoHToastFutura');await document.fonts.ready;});
  // The actual cached producer payload is a quiet baseline, never new loot/quest activity.
  let cachedBaseline=false;
  try{const cached=JSON.parse(await fs.readFile(new URL('../work/post-load-cached-status.json',import.meta.url),'utf8'));const p=cached.profile;await page.evaluate(status=>toastFixture.send(status),{profile:{allyCode:p.allyCode,name:p.name,questToasts:p.questToasts}});cachedBaseline=true;}catch(e){if(e.code!=='ENOENT')throw e;}
  assert.equal(await page.locator('.questtoast').count(),0);
  await page.evaluate(()=>{toastFixture.mount();toastFixture.burst();toastFixture.at(1300);});
  await page.waitForTimeout(30);
  let state=await page.evaluate(()=>toastFixture.inspect());assert.equal(state.active.length,3);assert.equal(state.queued,'2');assert.deepEqual(state.active.map(x=>x.state),['progress','complete','claim-unmet']);
  const styles=await page.evaluate(()=>[...document.querySelectorAll('.questtoast')].map(n=>({state:n.dataset.state,account:n.dataset.account,borderTop:getComputedStyle(n.querySelector('.questtoaststandard')).borderTopWidth,borderLeft:getComputedStyle(n.querySelector('.questtoaststandard')).borderLeftWidth,standard:n.querySelector('.questtoaststandard').hidden,gold:n.querySelector('.questtoastcompleted').hidden,check:n.querySelector('.questtoastcheck').dataset.sprite,font:getComputedStyle(n.querySelector('strong')).fontFamily,titleSize:getComputedStyle(n.querySelector('strong')).fontSize,descriptionSize:getComputedStyle(n.querySelector('p')).fontSize,countSize:getComputedStyle(n.querySelector('.questtoastcount')).fontSize,frame:getComputedStyle(n.querySelector('.questtoaststandard')).borderImageSource,procedural:getComputedStyle(n).backgroundImage,clip:getComputedStyle(n).clipPath})));
  assert.ok(styles.every(s=>s.borderTop==='64px'&&s.borderLeft==='78px'&&s.font.includes('SWGoHToastTrade')&&s.descriptionSize==='18px'&&s.countSize==='20px'&&s.procedural==='none'&&s.clip==='none'));
  assert.equal(styles[1].gold,false);assert.equal(styles[2].gold,true);assert.equal(styles[2].check,'checkmark_complete_blue');
  assert.equal(await page.locator('.questtoast[data-state=complete] .questtoastfillclip').isVisible(),false);
  const fonts=await page.evaluate(()=>({trade:document.fonts.check('700 24px SWGoHToastTrade'),futura:document.fonts.check('700 24px SWGoHToastFutura')}));assert.deepEqual(fonts,{trade:true,futura:true});
  const screen=(await page.screenshot()).toString('base64');
  const corner=await page.evaluate(async screen=>{
   const frame=document.querySelector('.questtoaststandard'),r=frame.getBoundingClientRect(),src=getComputedStyle(frame).borderImageSource.slice(5,-2),image=new Image();image.src=src;await image.decode();
   const source=document.createElement('canvas');source.width=image.width;source.height=image.height;const ctx=source.getContext('2d');ctx.drawImage(image,0,0);const pixels=ctx.getImageData(0,0,30,30).data;let sample={score:0};
   for(let y=0;y<30;y++)for(let x=0;x<30;x++){const i=(y*30+x)*4,score=pixels[i]+pixels[i+1]+pixels[i+2];if(pixels[i+3]>240&&score>sample.score)sample={x,y,score,rgba:[...pixels.slice(i,i+4)]};}
   const shot=new Image();shot.src='data:image/png;base64,'+screen;await shot.decode();const canvas=document.createElement('canvas');canvas.width=shot.width;canvas.height=shot.height;const out=canvas.getContext('2d');out.drawImage(shot,0,0);
   const actual=[...out.getImageData(Math.round(r.x+sample.x),Math.round(r.y+sample.y),1,1).data],expected=sample.rgba.slice(0,3).map((v,i)=>Math.round(v*sample.rgba[3]/255+[11,21,32][i]*(1-sample.rgba[3]/255)));
   return {sample,actual,expected,unchanged:expected.every((v,i)=>Math.abs(actual[i]-v)<=4)};
  },screen);assert.equal(corner.unchanged,true,JSON.stringify(corner));
  for(const viewport of [{width:1280,height:900},{width:980,height:620},{width:390,height:844}]){
   await page.setViewportSize(viewport);await page.evaluate(()=>toastFixture.at(1300));
   const geometry=await page.evaluate(()=>({width:innerWidth,height:innerHeight,scrollWidth:document.documentElement.scrollWidth,rects:[...document.querySelectorAll('.questtoast')].map(n=>{const r=n.getBoundingClientRect();return {x:r.x,y:r.y,right:r.right,bottom:r.bottom};})}));
   assert.equal(geometry.scrollWidth,geometry.width);assert.ok(geometry.rects.every(r=>r.x>=0&&r.right<=geometry.width&&r.y>=0&&r.bottom<=geometry.height));reports.push(geometry);
   await page.screenshot({path:fileURLToPath(new URL(`native-${viewport.width}x${viewport.height}.png`,work))});
  }
  await page.setViewportSize({width:1280,height:900});
  await page.evaluate(()=>toastFixture.at(750));assert.ok(Number(await page.locator('.questtoast[data-state=complete] .questtoastburst').evaluate(n=>n.style.opacity))>0);
  await page.screenshot({path:fileURLToPath(new URL('native-completion-burst.png',work))});await page.evaluate(()=>toastFixture.at(1300));
  const cues=await page.evaluate(()=>toastFixture.cues);assert.ok(cues.some(c=>c.id===3075011753&&c.phase==='action'));assert.ok(cues.every(c=>c.source==='native-serialized-timeline'&&c.mediaAvailable===false));
  await page.evaluate(()=>{toastFixture.modal(true);toastFixture.tick(1500);});assert.equal((await page.evaluate(()=>toastFixture.inspect())).hidden,true);
  const cueCount=await page.evaluate(()=>toastFixture.cues.length);
  await page.evaluate(()=>toastFixture.modal(false));assert.equal((await page.evaluate(()=>toastFixture.inspect())).active.length,3);assert.equal(await page.evaluate(()=>toastFixture.cues.length),cueCount);
  // The first slots expire, then queued events from both account identities fill them.
  await page.evaluate(()=>toastFixture.tick(4000));state=await page.evaluate(()=>toastFixture.inspect());assert.deepEqual(state.active.map(x=>x.account),['111222333','444555666']);
  await page.evaluate(()=>{toastFixture.modal(true);toastFixture.tick(120001);toastFixture.modal(false);});assert.equal(await page.locator('.questtoast').count(),0);
  await page.evaluate(()=>{toastFixture.send(toastFixture.status(2));toastFixture.at(0);});assert.equal(await page.locator('.questtoast').count(),0);
  await page.evaluate(()=>{toastFixture.mount();const q={...toastFixture.quests()[0],current:10,ready:true};toastFixture.send(toastFixture.status(1,[q]));toastFixture.send(toastFixture.status(2,[{...q,claimed:true}]));toastFixture.at(700);});
  assert.equal(await page.locator('.questtoast[data-state=claimed]').count(),1);assert.ok((await page.locator('.questtoastcorner').textContent()).includes('Reward claimed'));assert.equal(await page.evaluate(()=>toastFixture.cues.some(c=>c.id===3075011753)),false);
  await page.emulateMedia({reducedMotion:'reduce'});await page.evaluate(()=>{toastFixture.mount();toastFixture.burst();toastFixture.at(1300);});
  const reduced=await page.locator('.questtoast').evaluateAll(nodes=>nodes.every(n=>n.style.getPropertyValue('--quest-toast-x')==='0px'&&n.querySelector('.questtoastvisual').style.opacity==='1'&&n.querySelector('.questtoastburst').hidden));assert.equal(reduced,true);
  await page.screenshot({path:fileURLToPath(new URL('reduced-motion.png',work))});
  await page.evaluate(()=>{window.__game={mode:'battle'};window.dispatchEvent(new Event('swgoh:cantina-mode'));});assert.equal((await page.evaluate(()=>toastFixture.inspect())).hidden,true);
  await page.evaluate(()=>{window.__game.mode='menu';window.dispatchEvent(new Event('swgoh:cantina-mode'));toastFixture.destroy();toastFixture.send(toastFixture.status(3,toastFixture.quests(8)));});assert.equal(await page.locator('#cantinaquesttoasts').count(),0);
  assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
  await fs.writeFile(new URL('browser-report.json',work),JSON.stringify({passed:true,cachedBaseline,styles,fonts,corner,reports,cues,errors,blocked,requests},null,2));
 }finally{await browser?.close();server.httpServer.closeAllConnections();await new Promise(resolve=>server.httpServer.close(resolve));}
});
