import test from 'node:test';import assert from 'node:assert/strict';import fs from 'node:fs/promises';import path from 'node:path';import {build,preview} from 'vite';import {chromium} from './browser-test-support.js';

test('visible Return action and Escape call the real owner transition, serialize exits and survive rejection/reentry', {timeout:60000}, async()=>{
  const html=`<!doctype html><title>Roster Room exit fixture</title><style>html,body,#room{width:100%;height:100%;margin:0;overflow:hidden}</style><main id="room"></main><script type="module">
  import {createRosterRoom} from '/roster-room/view.js';
  const calls=[];let mode='hide',resolve;
  const room=createRosterRoom({host:document.querySelector('#room'),catalogue:{units:{}},modelProvider:{acquire:async()=>{throw Error('No model load expected in exit-only fixture');}},onExit:async detail=>{calls.push(detail.source);if(mode==='reject')throw Error('fixture transition failure');if(mode==='decline')return false;if(mode==='pending')await new Promise(r=>resolve=r);room.hide();return true;}});
  await room.show();window.exitFixture={room,calls,setMode(value){mode=value;},release(){resolve();},ready:true};
  </script>`;
  const work='work/roster-room/display-lighting/exit',outDir=work+'/build';await fs.mkdir(work,{recursive:true});await fs.writeFile(work+'/index.html',html);
  await build({configFile:false,root:process.cwd(),base:'/',logLevel:'error',build:{outDir,emptyOutDir:true,rollupOptions:{input:path.resolve(work+'/index.html')}}});
  const server=await preview({configFile:false,root:process.cwd(),logLevel:'error',build:{outDir},preview:{host:'127.0.0.1',port:0}});
  const origin='http://127.0.0.1:'+server.httpServer.address().port,errors=[],blocked=[];let browser;
  try{
    browser=await chromium.launch({channel:'msedge',headless:true,args:['--use-angle=d3d11','--renderer-process-limit=1']});const page=await browser.newPage({viewport:{width:980,height:620},reducedMotion:'reduce'});page.setDefaultTimeout(5000);
    page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
    await page.route('**/*',r=>{const q=r.request();if(q.url().endsWith('/favicon.ico'))return r.fulfill({status:204});if(q.method()!=='GET'||!q.url().startsWith(origin+'/')||q.url().includes('/api/')){blocked.push(q.url());return r.abort();}return r.continue();});
    await page.goto(origin+'/'+work+'/index.html');await page.waitForFunction(()=>window.exitFixture?.ready,null,{timeout:10000});
    const button=page.getByRole('button',{name:'Return to Cantina',exact:true});assert(await button.isVisible());await button.click();await page.waitForFunction(()=>!exitFixture.room.getState().shown);
    await page.evaluate(()=>exitFixture.room.show());await page.keyboard.press('Escape');await page.waitForFunction(()=>!exitFixture.room.getState().shown);
    assert.deepEqual(await page.evaluate(()=>exitFixture.calls),['button','escape']);
    await page.evaluate(async()=>{exitFixture.setMode('pending');await exitFixture.room.show();});await button.click();await page.keyboard.press('Escape');await page.keyboard.press('Escape');assert.equal(await page.evaluate(()=>exitFixture.calls.length),3);assert(await button.isDisabled());await page.evaluate(()=>exitFixture.release());await page.waitForFunction(()=>!exitFixture.room.getState().shown);
    await page.evaluate(async()=>{exitFixture.setMode('reject');await exitFixture.room.show();});await button.click();await page.waitForFunction(()=>!document.querySelector('#room').shadowRoot.querySelector('.error').hidden);assert.equal(await page.evaluate(()=>exitFixture.room.getState().shown),true);assert.equal(await button.isDisabled(),false);
    await page.evaluate(()=>exitFixture.setMode('decline'));await button.click();assert.equal(await page.evaluate(()=>exitFixture.room.getState().shown),true);
    await page.setViewportSize({width:390,height:740});await page.evaluate(()=>exitFixture.room.show());assert(await button.isVisible());const box=await button.boundingBox();assert(box.x>=0&&box.y>=0&&box.x+box.width<=390&&box.y+box.height<=740);
    await page.evaluate(()=>exitFixture.setMode('hide'));await button.click();await page.waitForFunction(()=>!exitFixture.room.getState().shown);const before=await page.evaluate(()=>exitFixture.calls.length);await page.keyboard.press('Escape');assert.equal(await page.evaluate(()=>exitFixture.calls.length),before);
    await page.evaluate(()=>exitFixture.room.destroy());await page.keyboard.press('Escape');assert.equal(await page.evaluate(()=>exitFixture.calls.length),before);assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
  }finally{await browser?.close();server.httpServer.closeAllConnections();await new Promise(resolve=>server.httpServer.close(resolve));}
});
