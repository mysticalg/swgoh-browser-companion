import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {build,preview} from 'vite';
import {chromium} from './browser-test-support.js';

test('Transfer account list shows editable aliases, preserves drafts and hides email in privacy mode',{timeout:90000},async()=>{
 const root=fileURLToPath(new URL('../',import.meta.url)),work=path.join(root,'work/alias-checklist-test');await fs.mkdir(work,{recursive:true});
 await fs.writeFile(path.join(work,'index.html'),`<html><body><div class="accounts-dashboard-connection"></div><button id="accountlink">Link</button><script type="module">
 import {mountAccountChecklist} from '/account-checklist.js';import {setPrivacyMode} from '/privacy-mode.js';
 const rows=[{allyCode:'111222333',name:'First Player',alias:'first@example.test'},{allyCode:'444555666',name:'Second Player',alias:''}];
 mountAccountChecklist({showView(){}});window.poll=()=>window.dispatchEvent(new CustomEvent('swgoh:resource-status',{detail:{status:{nonce:'fixture',busy:true,savedAccounts:rows}}}));window.privacy=setPrivacyMode;poll();
 </script></body></html>`);
 await build({configFile:false,root,base:'/',logLevel:'error',build:{outDir:path.join(work,'build'),emptyOutDir:true,rollupOptions:{input:path.join(work,'index.html')}}});
 const server=await preview({configFile:false,root,logLevel:'error',build:{outDir:path.join(work,'build')},preview:{host:'127.0.0.1',port:0}}),origin='http://127.0.0.1:'+server.httpServer.address().port;
 const html=await fs.readFile(path.join(work,'build/work/alias-checklist-test/index.html'),'utf8');let browser;const writes=[],blocked=[],errors=[];
 try{
  browser=await chromium.launch({channel:'msedge',headless:true});const page=await browser.newPage({viewport:{width:1100,height:800}});
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/*',async route=>{
   const request=route.request(),url=new URL(request.url());
   if(url.origin!=='http://127.0.0.1:5185'){blocked.push(url.href);return route.abort();}
   if(url.pathname==='/api/account-checklist')return route.fulfill({json:{format:'swgoh-account-list-v1',accounts:[{allyCode:'111222333',name:'First Player'},{allyCode:'444555666',name:'Second Player'}]}});
   if(url.pathname==='/api/account-aliases'&&request.method()==='POST'){
    const payload=request.postDataJSON();writes.push(payload);return route.fulfill({json:payload});
   }
   if(request.method()!=='GET'||url.pathname.startsWith('/api/')){blocked.push(url.href);return route.abort();}
   if(url.pathname==='/')return route.fulfill({body:html,contentType:'text/html'});
   if(url.pathname==='/favicon.ico')return route.fulfill({status:204,body:''});
   return route.fulfill({response:await route.fetch({url:origin+url.pathname})});
  });
  await page.goto('http://127.0.0.1:5185/');const row=page.locator('li[data-ally-code="111222333"]');await row.waitFor();
  assert.equal(await row.locator('.pc-name').textContent(),'First Player');
  assert.equal(await row.locator('.pc-alias').textContent(),' · first@example.test');
  assert.equal(await row.locator('.pc-code').textContent(),'111-222-333');
  await row.getByRole('button',{name:'Edit account alias'}).click();const input=row.locator('.accountalias input');await input.fill('edited@example.test');
  await page.evaluate(()=>{for(let i=0;i<30;i++)poll();});assert.equal(await input.inputValue(),'edited@example.test');assert.equal(await input.evaluate(n=>n===document.activeElement),true);
  await row.getByRole('button',{name:'Save',exact:true}).click();await page.waitForFunction(()=>document.querySelector('.pc-alias').textContent===' · edited@example.test');
  assert.deepEqual(writes,[{allyCode:'111222333',alias:'edited@example.test'}]);
  assert.equal(await row.locator('.pc-name').textContent(),'First Player');
  await row.getByRole('button',{name:'Edit account alias'}).click();await page.evaluate(()=>privacy(true));
  assert.equal(await input.inputValue(),'');assert.equal(await row.locator('.accountalias').isVisible(),false);
  assert.ok(!(await page.locator('body').innerText()).includes('@example.test'));assert.ok(!(await page.locator('body').innerText()).includes('First Player'));
  await page.screenshot({path:path.join(work,'privacy.png')});
  assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
 }finally{await browser?.close();server.httpServer.closeAllConnections();await new Promise(resolve=>server.httpServer.close(resolve));}
});
