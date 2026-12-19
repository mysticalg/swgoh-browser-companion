import test from 'node:test';
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {chromium} from './browser-test-support.js';

test('native body, headings, controls, output and SVG use actual loaded game fonts without changing compact metrics', {timeout: 60000}, async () => {
  const fixture = `<!doctype html><html><head><meta charset="utf-8">
    <style>body{font-family:Arial,Helvetica,sans-serif;font-size:16px}#operationdock{font:12px/1.45 Consolas,monospace}#operationdock button{font:inherit}@media(max-width:600px){#operationdock{font-size:10px}}</style>
    <link rel="stylesheet" href="/quest-toast.css"><link rel="stylesheet" href="/native-ui-fonts.css">
    </head><body><span id="bodytext">Wonky Greaseburger · 22,200,000</span><h2 id="heading">Accounts</h2>
    <button id="control">Smart Complete</button><input id="input" value="Player"><select id="select"><option>All accounts</option></select><textarea id="textarea">Current task</textarea>
    <div id="operationdock"><span id="log">Confirmed reward ×5 · Quest-first completion</span><button id="logcontrol">Inspect</button></div>
    <svg width="200" height="30"><text id="chart" x="0" y="20" font-family="Arial">Credits gained 1,000</text></svg>
    <div id="cantinaquesttoasts"><div class="questtoast"><span class="questtoasttitle" id="nativetoast">Quest Completed</span></div></div><div id="shadowhost"></div></body></html>`;
  const assets = new Map([
    ['/native-ui-fonts.css', ['../native-ui-fonts.css', 'text/css']],
    ['/quest-toast.css', ['../quest-toast.css', 'text/css']],
    ...['TradeGothicLTCom-BdCn20.ttf', 'FuturaCom-Bold.ttf'].map(name => [`/assets/quest-toast-native/fonts/${name}`, [`../assets/quest-toast-native/fonts/${name}`, 'font/ttf']]),
  ]);
  const files = new Map(await Promise.all([...assets].map(async ([path, [file, type]]) => [path, {bytes: await readFile(new URL(file, import.meta.url)), type}])));
  const errors = [], unexpected = [];
  const server = createServer((request, response) => {
    const path = new URL(request.url, 'http://127.0.0.1').pathname;
    if (request.method === 'GET' && path === '/') {response.writeHead(200, {'content-type': 'text/html'});response.end(fixture);return;}
    if (request.method === 'GET' && path === '/favicon.ico') {response.writeHead(204);response.end();return;}
    const file = request.method === 'GET' && files.get(path);
    if (!file) {unexpected.push(`${request.method} ${path}`);response.writeHead(404);response.end();return;}
    response.writeHead(200, {'content-type': file.type});response.end(file.bytes);
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = `http://127.0.0.1:${server.address().port}`;
  let browser;
  try {
    browser = await chromium.launch({channel: process.env.NATIVE_UI_FONT_BROWSER || 'msedge', headless: true, args: ['--renderer-process-limit=1']});
    const page = await browser.newPage({viewport: {width: 980, height: 620}});
    page.on('pageerror', error => errors.push(String(error)));
    await page.route('**/*', route => {
      const request = route.request();
      if (request.method() !== 'GET' || !request.url().startsWith(origin + '/') || request.url().includes('/api/')) {unexpected.push(request.url());return route.abort();}
      return route.continue();
    });
    await page.goto(origin);
    const actual = await page.evaluate(async () => {
      await Promise.all(['SWGoHNativeUI', 'SWGoHNativeHeading', 'SWGoHToastTrade'].map(name => document.fonts.load(`700 16px "${name}"`)));
      await document.fonts.ready;
      const shadow = document.querySelector('#shadowhost').attachShadow({mode: 'open'});
      shadow.innerHTML = `<style>:host{font-family:var(--game-ui-font);font-synthesis:none}button{font:inherit}h2{font-family:var(--game-ui-heading-font)}</style><button>Use ability</button><h2>Battle</h2>`;
      const style = node => {const s = getComputedStyle(node);return {family: s.fontFamily, size: s.fontSize, lineHeight: s.lineHeight, synthesis: s.fontSynthesis};};
      const canvas = document.createElement('canvas'), context = canvas.getContext('2d');
      context.font = `16px ${getComputedStyle(document.body).fontFamily}`;
      return {faces: [...document.fonts].map(f => ({family: f.family, status: f.status, weight: f.weight, display: f.display})),
        nodes: Object.fromEntries(['bodytext', 'heading', 'control', 'input', 'select', 'textarea', 'operationdock', 'log', 'logcontrol', 'chart', 'nativetoast'].map(id => [id, style(document.getElementById(id))])),
        shadow: [style(shadow.querySelector('button')), style(shadow.querySelector('h2'))], canvasFont: context.font,
        nativeReady: document.fonts.check('700 16px SWGoHNativeUI') && document.fonts.check('700 16px SWGoHNativeHeading')};
    });
    assert.equal(actual.nativeReady, true);
    for (const family of ['SWGoHNativeUI', 'SWGoHNativeHeading']) {
      assert.deepEqual(actual.faces.filter(face => face.family === family), [{family, status: 'loaded', weight: '700', display: 'block'}]);
    }
    for (const id of ['bodytext', 'control', 'input', 'select', 'textarea', 'operationdock', 'log', 'logcontrol', 'chart']) assert.match(actual.nodes[id].family, /^SWGoHNativeUI,/);
    assert.match(actual.nodes.heading.family, /^SWGoHNativeHeading,/);
    assert.match(actual.nodes.nativetoast.family, /^SWGoHToastTrade,/);
    assert.deepEqual({size: actual.nodes.operationdock.size, lineHeight: actual.nodes.operationdock.lineHeight}, {size: '12px', lineHeight: '17.4px'});
    assert.equal(actual.nodes.operationdock.synthesis, 'none');
    assert.match(actual.shadow[0].family, /^SWGoHNativeUI,/);
    assert.match(actual.shadow[1].family, /^SWGoHNativeHeading,/);
    assert.match(actual.canvasFont, /SWGoHNativeUI/);

    // CDP reports the real web-font bytes used to render glyphs, rather than
    // merely accepting a computed family name that could silently fall back.
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('DOM.enable');await cdp.send('CSS.enable');
    const {root} = await cdp.send('DOM.getDocument');
    for (const [id, nativeName] of [['bodytext', 'TradeGothicLTCom-BdCn20'], ['log', 'TradeGothicLTCom-BdCn20'], ['control', 'TradeGothicLTCom-BdCn20'], ['chart', 'TradeGothicLTCom-BdCn20'], ['heading', 'FuturaCom-Bold'], ['nativetoast', 'TradeGothicLTCom-BdCn20']]) {
      const {nodeId} = await cdp.send('DOM.querySelector', {nodeId: root.nodeId, selector: `#${id}`});
      const {fonts} = await cdp.send('CSS.getPlatformFontsForNode', {nodeId});
      assert.ok(fonts.some(font => font.isCustomFont && font.postScriptName === nativeName && font.glyphCount > 0), `${id}: ${JSON.stringify(fonts)}`);
      assert.ok(fonts.every(font => font.isCustomFont), `No system fallback for representative ASCII/numeric UI: ${id}`);
    }
    await page.setViewportSize({width: 390, height: 740});
    assert.deepEqual(await page.locator('#operationdock').evaluate(node => {const s = getComputedStyle(node);return [s.fontSize, s.lineHeight, s.fontFamily];}), ['10px', '14.5px', 'SWGoHNativeUI, sans-serif']);
    assert.deepEqual(errors, []);assert.deepEqual(unexpected, []);
  } finally {
    await browser?.close();server.closeAllConnections();await new Promise(resolve => server.close(resolve));
  }
});
