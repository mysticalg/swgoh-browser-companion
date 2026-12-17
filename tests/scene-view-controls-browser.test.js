import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {chromium} from './browser-test-support.js';

test('compact native-font scene controls: keyboard, actual pending/rollback, late readiness, mobile and cleanup', {timeout: 60000}, async () => {
  const root = fileURLToPath(new URL('../', import.meta.url)), screenshots = path.join(os.tmpdir(), 'swgoh-scene-view-controls-qa');
  await fs.mkdir(screenshots, {recursive: true});
  const files = new Map([['/scene-view-controls.js', 'scene-view-controls.js'], ['/scene-view-controls.css', 'scene-view-controls.css'], ['/native-ui-fonts.css', 'native-ui-fonts.css'],
    ['/assets/quest-toast-native/fonts/TradeGothicLTCom-BdCn20.ttf', 'assets/quest-toast-native/fonts/TradeGothicLTCom-BdCn20.ttf']]);
  const html = '<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><title>Scene control fixture</title><link rel="stylesheet" href="/native-ui-fonts.css"><link rel="stylesheet" href="/scene-view-controls.css"><style>html,body{margin:0;min-height:100%;background:#18212a;color:#eef6ff}#left{position:absolute;left:12px;top:12px;width:min(232px,calc(100vw - 24px))}#actual{position:absolute;left:270px;top:18px;font-size:14px}@media(max-width:600px){#actual{left:12px;top:155px}}</style></head><body><aside id="left"></aside><p id="actual">Actual renderer: Cantina / Classic</p><script type="module">import{createSceneViewControls}from"/scene-view-controls.js";const map=new Map([["swgoh-cantina-variant-v1","classic"]]);let gate=null;const calls=[],saves=[];window.fixture={calls,saves};const ui=createSceneViewControls({host:document.querySelector("#left"),storage:{getItem:k=>map.get(k)??null,setItem:(k,v)=>map.set(k,v)},capabilities:{views:{"roster-room":"loading"},variants:{modern:"loading"}},savePreference:async x=>{saves.push(x);return true},activate:async target=>{calls.push({view:target.view,variant:target.variant,generation:target.generation});if(gate){const held=gate;gate=null;await held.promise}if(target.signal.aborted)throw Error("cancelled");if(fixture.fail){fixture.fail=false;throw Error("private detail not shown")}document.querySelector("#actual").textContent="Actual renderer: "+target.view+" / "+target.variant;return{view:target.view,variant:target.variant}}});Object.assign(fixture,{ui,ready:()=>ui.setCapabilities({views:{"roster-room":"ready"},variants:{modern:"ready"}}),defer(){let resolve;const promise=new Promise(r=>resolve=r);gate={promise};fixture.release=resolve},state:()=>ui.getState()});await document.fonts.load("700 14px SWGoHNativeUI");await ui.whenSettled();fixture.loaded=true;</script></body></html>';
  const requests = [], errors = [];
  const server = http.createServer(async (request, response) => {
    const url = new URL(request.url, 'http://127.0.0.1');
    if (request.method !== 'GET') {response.writeHead(405).end();return;}
    if (url.pathname === '/') {response.setHeader('Content-Type', 'text/html');response.end(html);return;}
    if (url.pathname === '/favicon.ico') {response.writeHead(204).end();return;}
    const file = files.get(url.pathname);
    if (!file) {response.writeHead(404).end();return;}
    response.setHeader('Content-Type', file.endsWith('.css') ? 'text/css' : file.endsWith('.js') ? 'text/javascript' : 'font/ttf');
    try {response.end(await fs.readFile(path.join(root, file)));} catch {response.writeHead(404).end();}
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = 'http://127.0.0.1:' + server.address().port;let browser;
  try {
    browser = await chromium.launch({channel: process.env.SCENE_CONTROLS_BROWSER || 'msedge', headless: true});
    const page = await browser.newPage({viewport: {width: 980, height: 620}});
    page.setDefaultTimeout(5000);
    page.on('pageerror', error => errors.push(error.message));page.on('console', item => {if (['error', 'warning'].includes(item.type())) errors.push(item.text());});
    await page.route('**/*', route => {const request = route.request();requests.push({method: request.method(), url: request.url()});if (request.method() !== 'GET' || !request.url().startsWith(origin + '/') || request.url().includes('/api/')) return route.abort();return route.continue();});
    await page.goto(origin);await page.waitForFunction(() => fixture.loaded);
    assert.equal(await page.title(), 'Scene control fixture');assert.equal(page.url(), origin + '/');assert.equal(await page.locator('.swgoh-scene-controls select').count(), 2);assert.equal(await page.locator('vite-error-overlay').count(), 0);
    assert.equal(await page.getByLabel('Scene', {exact: true}).inputValue(), 'cantina');assert.equal(await page.getByLabel('Room', {exact: true}).inputValue(), 'classic');
    assert.equal(await page.getByLabel('Scene', {exact: true}).locator('option[value="roster-room"]').isDisabled(), true);
    await page.evaluate(() => fixture.ready());await page.evaluate(() => fixture.ui.whenSettled());assert.equal((await page.evaluate(() => fixture.state())).variant, 'classic');
    const select = page.getByLabel('Scene', {exact: true});
    await select.focus();await page.keyboard.press('Home');await page.keyboard.press('ArrowDown');await page.keyboard.press('Enter');
    await page.waitForFunction(() => fixture.state().view === 'roster-room');await page.keyboard.press('Escape');assert.equal(await page.getByLabel('Room', {exact: true}).isDisabled(), true);assert.match(await page.locator('#actual').innerText(), /roster-room/);
    await select.selectOption('cantina');await page.waitForFunction(() => fixture.state().view === 'cantina');
    await page.evaluate(() => fixture.defer());await select.selectOption('roster-room');
    assert.equal(await select.inputValue(), 'cantina');assert.equal(await page.locator('.swgoh-scene-controls').getAttribute('aria-busy'), 'true');assert.match(await page.getByRole('status').innerText(), /Switching to Roster Room/);assert.match(await page.locator('#actual').innerText(), /cantina/);
    await page.keyboard.press('Escape');await page.screenshot({path: path.join(screenshots, 'desktop-pending.png')});
    await page.evaluate(() => {fixture.fail=true;fixture.release();});await page.waitForFunction(() => !fixture.state().pending);
    assert.equal(await select.inputValue(), 'cantina');assert.match(await page.getByRole('status').innerText(), /Scene change failed/);
    await page.getByLabel('Room', {exact: true}).selectOption('modern');await page.waitForFunction(() => fixture.state().variant === 'modern');await page.evaluate(() => fixture.ui.whenSettled());
    assert.match(await page.locator('#actual').innerText(), /cantina \/ modern/);assert.ok((await page.evaluate(() => fixture.saves)).every(row => Object.keys(row).sort().join() === 'key,value'));
    const geometry = await page.evaluate(() => {const root=document.querySelector('.swgoh-scene-controls'), select=root.querySelector('select'), box=root.getBoundingClientRect();return {width:box.width,height:box.height,font:getComputedStyle(select).fontFamily,fontLoaded:document.fonts.check('700 14px SWGoHNativeUI'),overflow:document.documentElement.scrollWidth>innerWidth||document.documentElement.scrollHeight>innerHeight};});
    assert.ok(geometry.width <= 232);assert.ok(geometry.height < 130);assert.match(geometry.font, /SWGoHNativeUI/);assert.equal(geometry.fontLoaded, true);assert.equal(geometry.overflow, false);
    await page.keyboard.press('Escape');await page.locator('#actual').click();await page.screenshot({path: path.join(screenshots, 'desktop-ready.png')});
    await page.setViewportSize({width: 390, height: 740});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth>innerWidth||document.documentElement.scrollHeight>innerHeight), false);
    await page.screenshot({path: path.join(screenshots, 'mobile-ready.png')});
    const cleanup = await page.evaluate(async () => {const old=fixture.ui.element.querySelector('select'), before=fixture.calls.length;fixture.ui.destroy();old.value='roster-room';old.dispatchEvent(new Event('change'));await Promise.resolve();return {before,after:fixture.calls.length,children:document.querySelector('#left').childNodes.length,state:fixture.state()};});
    assert.equal(cleanup.before, cleanup.after);assert.equal(cleanup.children, 0);assert.equal(cleanup.state.destroyed, true);assert.deepEqual(errors, []);
    assert.ok(requests.every(row => row.method === 'GET' && row.url.startsWith(origin + '/') && !row.url.includes('/api/')));
    console.log('Scene controls screenshots: ' + screenshots);
  } finally {await browser?.close();server.closeAllConnections();await new Promise(resolve => server.close(resolve));}
});
