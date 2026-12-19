// Read-only real cached scope validation; no account payloads written to disk.
import {chromium} from '@playwright/test';
import {createServer} from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
import {fileURLToPath} from 'node:url';
import {projectShipHangarInput} from '../ship-hangar-primary-feed.js';
import {createPrimaryHangarResources} from '../companion-ship-hangar.js';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'), work = path.join(root, 'work/ship-hangar-primary');
await fs.mkdir(work, {recursive: true});
const stored = JSON.parse(await fs.readFile(path.join(process.env.LOCALAPPDATA, 'SWGoHBrowserCompanion/private-hosting/handoff-final-idle-status.json')));
const definitions = JSON.parse(await fs.readFile(path.join(root, 'assets/ship-hangar-primary-definitions.json'))), baseCatalogue = JSON.parse(await fs.readFile(path.join(root, 'assets/ship-hangar/catalogue.json')));
const sourceResources = await createPrimaryHangarResources({catalogue: baseCatalogue, definitions, resolveAsset: p => p,
  fetcher: async p => new Response(await fs.readFile(path.join(root, p)))});
const {catalogue, capabilities} = sourceResources;
const frames = stored.accountBalances.accounts.map(p => ({source: 'confirmed-snapshot', confirmed: true, profile: {
  allyCode: p.allyCode, snapshotRevision: p.balanceRevision || p.snapshotRevision, syncedAt: p.balanceSyncedAt || p.syncedAt,
  rosterCount: p.rosterCount, roster: p.roster.map(u => Object.fromEntries(['definition', 'definitionId', 'stars', 'instanceId'].filter(k => u[k] !== undefined).map(k => [k, u[k]])))}}));
const input = {ready: true, frames, scope: {mode: 'union', accounts: frames.map(f => f.profile.allyCode)}};
const projected = projectShipHangarInput(input, {definitions, catalogue, capabilities});assert.equal(projected.ready, true);
await fs.writeFile(path.join(work, 'fixture.html'), `<!doctype html><html><head><meta charset="utf-8"><link rel="icon" href="data:,"><script type="importmap">{"imports":{"three":"/starwars/node_modules/three/build/three.module.js","three/addons/":"/starwars/node_modules/three/examples/jsm/"}}</script></head><body style="margin:0;overflow:hidden;background:#050810"><script type="module">
import * as T from 'three';import {createCompanionShipHangar} from '/starwars/companion-ship-hangar.js';
const renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});renderer.setSize(1280,720);renderer.setPixelRatio(1);renderer.outputColorSpace=T.LinearSRGBColorSpace;renderer.toneMapping=T.NoToneMapping;document.body.append(renderer.domElement);
let exits=0;const a=createCompanionShipHangar({renderer,host:document.body,resolveAsset:p=>'/starwars/'+p,onExit:()=>exits++});
window.fixture={a,renderer,get exits(){return exits;},render(){a.update(0);renderer.render(a.getScene(),a.getCamera());return {memory:{...renderer.info.memory},calls:renderer.info.render.calls};}};window.ready=true;
</script></body></html>`);
const server = createServer(async (req, res) => {
  try {const u = new URL(req.url, 'http://localhost');if (req.method !== 'GET' || !u.pathname.startsWith('/starwars/')) throw Error();
    const file = path.resolve(root, decodeURIComponent(u.pathname.slice('/starwars/'.length)));
    if (!file.startsWith(root + path.sep)) throw Error();
    const content = await fs.readFile(file);res.setHeader('Content-Type', ({'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.png':'image/png','.glb':'model/gltf-binary'})[path.extname(file)] || 'application/octet-stream');res.end(content);
  } catch {res.statusCode=404;res.end('Not found');}
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));const origin = 'http://127.0.0.1:' + server.address().port;
const browser = await chromium.launch({channel: 'chrome', headless: true, args: ['--use-angle=swiftshader', '--renderer-process-limit=1', '--num-raster-threads=1']});
try {
  const page = await browser.newPage({viewport: {width: 1280, height: 720}}), errors = [], requests = [];
  page.on('pageerror', e => {errors.push(e.message);console.error(e.message);});page.on('console', m => {if (m.type() === 'error') {errors.push(m.text());console.error(m.text());}});
  await page.route('**/*', route => {const r = route.request(), u = new URL(r.url());requests.push({path: u.pathname, method: r.method()});
    return u.origin === origin && u.pathname.startsWith('/starwars/') && !u.pathname.includes('/api/') ? route.continue() : route.abort();});
  await page.goto(origin + '/starwars/work/ship-hangar-primary/fixture.html');await page.waitForFunction(() => window.ready);
  console.log('Browser ready; loading confirmed owned fleet');
  const start = performance.now();await page.evaluate(async input => {await fixture.a.show(input);fixture.render();}, input);
  const coldMs = performance.now() - start, coldRequests = requests.length;
  const initial = await page.evaluate(() => ({...fixture.a.getState(), draw: fixture.render()}));
  assert.equal(initial.uniqueShips, projected.uniqueShips);assert.equal(initial.ownerships, projected.ownerships);
  assert.equal(initial.displayed, projected.ships.filter(s => s.available).length);
  const scales = await page.evaluate(() => fixture.a.getScene().getObjectByName('original-imperial-fleet-exhibition').children[0].children.map(o => o.scale.toArray()));
  assert.equal(scales.length, initial.displayed);assert.ok(scales.every(v => v.every(n => n === 1)));
  await page.screenshot({path: path.join(work, 'owned-hangar.png')});
  await page.selectOption('select[aria-label="Inspect an owned ship"]', 'TIEFIGHTERIMPERIAL');
  await page.getByRole('button', {name: 'Inspect', exact: true}).click();await page.evaluate(() => fixture.a.whenSettled());await page.evaluate(() => fixture.render());
  await page.screenshot({path: path.join(work, 'owned-tiefighter.png')});
  await page.selectOption('select[aria-label="Inspect an owned ship"]', 'TIESILENCER');
  await page.getByRole('button', {name: 'Inspect', exact: true}).click();await page.evaluate(() => fixture.a.whenSettled());await page.evaluate(() => fixture.render());
  const tieProof = await page.evaluate(() => {
    let body;fixture.a.getScene().traverse(o => {if (o.name === 'tie_silencer_mesh' && o.isMesh) body = o;});
    return {hash: fixture.a.getProjection().ships.find(s => s.definition === 'TIESILENCER').modelSha256,
      shader: body?.material.userData.nativeShader, shaderHash: body?.material.userData.shaderSha256,
      scale: body?.parent.scale.toArray(), vertices: body?.geometry.getAttribute('position').count};
  });
  assert.equal(tieProof.hash, 'ace49c8f3b6914c71f18d02c2a2f3fe137c420c75d7c9376b2d3ffd7aa9dbb61');assert.equal(tieProof.shader, 'Custom/MatCap/Master Lit Ship');
  assert.ok(tieProof.vertices > 0);await page.screenshot({path: path.join(work, 'owned-tie-silencer.png')});
  // Restore overview after inspection; full-size texture entry is deliberately
  // separate from overview cache, then ordinary view changes stay network-free.
  await page.evaluate(async input => {await fixture.a.show(input);fixture.render();}, input);
  await page.selectOption('select[aria-label="Hangar exhibition zone"]', 'fleet');await page.evaluate(() => fixture.render());
  await page.screenshot({path: path.join(work, 'owned-fleet.png')});
  const warmRequests = requests.length;
  const warmStart = performance.now();await page.evaluate(async input => {fixture.a.hide();await fixture.a.show(input);fixture.render();}, input);
  const warmMs = performance.now() - warmStart;assert.equal(requests.length, warmRequests);assert.equal(await page.evaluate(() => fixture.a.getState().reused), true);
  assert.equal(await page.evaluate(() => fixture.a.getScene().getObjectByName('original-imperial-fleet-exhibition').children[0].children.length), initial.displayed);
  await page.keyboard.press('Escape');assert.equal(await page.evaluate(() => fixture.exits), 1);
  await page.evaluate(() => fixture.a.hide());await page.keyboard.press('Escape');assert.equal(await page.evaluate(() => fixture.exits), 1);
  // Single/subset/full cycling reuses native static resources; no cached input written.
  for (const selected of [[frames[0]], frames.slice(0, 2), frames]) {
    const next = {ready: true, frames: selected, scope: {mode: selected.length === 1 ? 'single' : 'union', accounts: selected.map(f => f.profile.allyCode)}};
    const p = projectShipHangarInput(next, {definitions, catalogue, capabilities});
    await page.evaluate(async next => {await fixture.a.show(next);fixture.render();}, next);
    assert.equal(await page.evaluate(() => fixture.a.getState().uniqueShips), p.uniqueShips);
  }
  const afterScopes = requests.length;
  await page.evaluate(async input => {fixture.a.setPrivacy(true);await fixture.a.show(input);fixture.render();}, input);
  assert.equal(requests.length, afterScopes);assert.equal(await page.evaluate(() => fixture.a.getState().state), 'private');
  await page.evaluate(async input => {fixture.a.setPrivacy(false);await fixture.a.show(input);fixture.render();}, input);
  await page.setViewportSize({width: 390, height: 844});await page.evaluate(() => {fixture.renderer.setSize(390,844);fixture.render();});
  const mobileOverflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);assert.equal(mobileOverflow, false);
  assert.ok(await page.locator('[aria-label="Ship Hangar"]').evaluate(e => e.getBoundingClientRect().right <= innerWidth));
  await page.screenshot({path: path.join(work, 'owned-mobile.png')});
  // Abort in-flight admission and resume against the same bounded cache.
  await page.evaluate(async input => {const job=fixture.a.show(input);fixture.a.hide();await job;await fixture.a.show(input);fixture.render();}, input);
  await page.evaluate(async () => {await fixture.a.destroy();fixture.renderer.render(new (await import('three')).Scene(), fixture.a.getCamera());});
  const destroyed = await page.evaluate(() => ({memory: {...fixture.renderer.info.memory}, panels: document.querySelectorAll('[aria-label="Ship Hangar"]').length}));
  assert.deepEqual(destroyed.memory, {geometries: 0, textures: 0});assert.equal(destroyed.panels, 0);assert.deepEqual(errors, []);
  const report = {schema: 1, source: 'existing held confirmed complete idle snapshots; no account request',
    counts: {accounts: frames.length, ownerships: projected.ownerships, uniqueShips: projected.uniqueShips,
      availableModels: projected.ships.filter(s => s.available).length, unavailableModels: projected.ships.filter(s => !s.available).map(s => ({definition: s.definition, prefab: s.prefab, reason: s.reason}))},
    initial: {displayed: initial.displayed, zones: initial.zones, cache: initial.cache, draw: initial.draw},
    coldMs, warmMs, coldRequests, warmAdditionalRequests: 0, totalLocalGetRequests: requests.length,
    mobileOverflow, destroyed, errors, sourceScale: 1, scaleCheckedHulls: scales.length, tieProof, screenshots: ['owned-hangar.png','owned-tiefighter.png','owned-tie-silencer.png','owned-fleet.png','owned-mobile.png'],
    limitations: 'Static original reference poses. APP exhibition layout/light inputs/camera. Not native docking or exact Death Star Home.'};
  await fs.writeFile(path.join(work, 'browser-report.json'), JSON.stringify(report, null, 2));console.log(JSON.stringify(report));
} finally {await browser.close();await new Promise(resolve => server.close(resolve));await sourceResources.cache.destroy();}
