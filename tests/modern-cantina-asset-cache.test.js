import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {createServer} from 'node:http';
import {createModernCantinaAssetCache, planModernCantinaAssets, MODERN_SUPPORT_SHA256} from '../modern-cantina-asset-cache.js';

const root = fileURLToPath(new URL('../', import.meta.url)), prefix = '/starwars/', origin = 'http://fixture.invalid';
const SUPPORT = 'assets/cantina-modern-runtime/support.json', BASE = 'assets/cantina-modern/';
const read = name => fs.readFile(path.join(root, name)), digest = raw => createHash('sha256').update(raw instanceof ArrayBuffer ? new Uint8Array(raw) : raw).digest('hex');
const supportRaw = await read(SUPPORT), support = JSON.parse(supportRaw), spec = JSON.parse(await read(BASE + 'scene-spec.json'));
const plan = [{path: SUPPORT, sha256: MODERN_SUPPORT_SHA256}, {path: BASE + 'scene-spec.json', sha256: support.sceneSpecSha256}, {path: BASE + 'native-animation.json', sha256: support.animationSourceSha256}, ...planModernCantinaAssets(spec)];
const payloads = new Map(await Promise.all(plan.map(async row => [row.path, await read(row.path)])));
const resolveAsset = p => origin + prefix + p;
function transport({delay = 0, fail, mutate, onStart} = {}) {
  const paths = [];let active = 0, high = 0, ended = 0;
  return {paths, get active() {return active;}, get high() {return high;}, get ended() {return ended;}, async fetcher(url, options) {
    const u = new URL(url);assert.equal(u.origin, origin);assert.ok(u.pathname.startsWith(prefix + 'assets/'));assert.equal(options.credentials, 'same-origin');assert.equal(options.mode, 'same-origin');assert.equal(options.redirect, 'error');
    const p = decodeURIComponent(u.pathname.slice(prefix.length));paths.push(p);active++;high = Math.max(high, active);onStart?.(p, paths.length);
    try {
      await new Promise((resolve, reject) => {const aborted = () => {clearTimeout(timer);options.signal.removeEventListener('abort', aborted);reject(new DOMException('fixture abort', 'AbortError'));};const timer = setTimeout(() => {options.signal.removeEventListener('abort', aborted);resolve();}, delay);if (options.signal.aborted) aborted();else options.signal.addEventListener('abort', aborted, {once: true});});
      if (fail?.(p)) return new Response('', {status: 404});const bytes = payloads.get(p);assert.ok(bytes, 'Original plan only: ' + p);const body = Buffer.from(bytes);if (mutate?.(p)) body[0] ^= 1;
      return new Response(body, {headers: {'Content-Length': String(body.length)}});
    } finally {active--;ended++;}
  }};
}

test('full original281payload plan deduplicates exact references, includes all meshes/lightmaps and preserves source SHA', async () => {
  assert.equal(digest(supportRaw), MODERN_SUPPORT_SHA256);assert.equal(plan.length, 281);assert.equal(new Set(plan.map(p => p.path)).size, 281);assert.equal([...payloads.values()].reduce((n, b) => n + b.length, 0), 30818905);
  assert.equal(plan.filter(r => r.kind === 'textures').length, 175);assert.equal(plan.filter(r => r.kind === 'meshes').length, 103);
  const duplicate = structuredClone(spec);duplicate.renderers.push(duplicate.renderers[0]);duplicate.meshes.push(duplicate.meshes[0]);duplicate.textures.push(duplicate.textures[0]);assert.deepEqual(planModernCantinaAssets(duplicate), plan.slice(3));
  const conflict = structuredClone(spec);conflict.meshes.push({...conflict.meshes[0], sha256: '0'.repeat(64)});assert.throws(() => planModernCantinaAssets(conflict), /conflicting/);
  for (const bad of ['../x.bin', 'meshes/../x.bin', 'meshes/x.bin?token=x', 'meshes/x%2f.bin', 'https://other.invalid/x.bin']) {const unsafe = structuredClone(spec);unsafe.meshes[0].path = bad;assert.throws(() => planModernCantinaAssets(unsafe), /canonical/);}
});

test('full original payloads load four-way with byte-identical independent Responses and shorter delayed transport', async () => {
  const timings = [];
  for (const concurrency of [1, 4]) {
    const t = transport({delay: 6}), cache = createModernCantinaAssetCache({resolveAsset, fetcher: t.fetcher, concurrency});const start = performance.now(), ready = await cache.prime(), elapsedMs = performance.now() - start;
    assert.equal(ready.files, 281);assert.equal(ready.retainedBytes, 30818905);assert.equal(ready.requestCount, 281);assert.equal(t.paths.length, 281);assert.equal(new Set(t.paths).size, 281);assert.ok(ready.highWaterInFlight <= concurrency);assert.ok(t.high <= concurrency);assert.equal(ready.inFlight, 0);assert.equal(ready.readingBytes, 0);
    for (const row of plan) assert.equal(digest(await (await cache.fetch(resolveAsset(row.path))).arrayBuffer()), row.sha256);
    const url = resolveAsset(SUPPORT), a = await cache.fetch(url), b = await cache.fetch(url), bytes = new Uint8Array(await a.arrayBuffer());bytes[0] ^= 1;assert.equal(digest(await b.arrayBuffer()), MODERN_SUPPORT_SHA256);assert.equal(digest(await (await cache.fetch(url)).arrayBuffer()), MODERN_SUPPORT_SHA256);assert.equal(t.paths.length, 281);
    for (const url of ['http://other.invalid' + prefix + SUPPORT, origin + '/api/status', resolveAsset(SUPPORT) + '?x=1']) await assert.rejects(cache.fetch(url));await assert.rejects(cache.fetch(resolveAsset(SUPPORT), {method: 'POST'}));
    await cache.clear();assert.equal(cache.diagnostics().retainedBytes, 0);assert.equal(cache.diagnostics().files, 0);assert.equal(cache.diagnostics().inFlight, 0);await assert.rejects(cache.fetch(url), {name: 'AbortError'});timings.push({concurrency, elapsedMs, requests: t.paths.length, highWater: ready.highWaterInFlight});
  }
  assert.ok(timings[1].elapsedMs < timings[0].elapsedMs * .7, JSON.stringify(timings));await fs.mkdir(path.join(root, 'work/modern-static-load'), {recursive: true});await fs.writeFile(path.join(root, 'work/modern-static-load/transport-report.json'), JSON.stringify({passed: true, bytes: 30818905, files: 281, timings, qualification: 'Injected6msstatic latency only; private-host BasicAuth throughput requires separate served QA.'}, null, 2));
});

test('one404/hash failure aborts and drains partial parallel work without retry or retained bytes', async () => {
  for (const options of [{fail: p => p === plan[3].path}, {mutate: p => p === plan[3].path}, {mutate: p => p === SUPPORT}]) {
    const t = transport({delay: 3, ...options}), cache = createModernCantinaAssetCache({resolveAsset, fetcher: t.fetcher});await assert.rejects(cache.prime(), /HTTP 404|SHA-256 differs/);assert.equal(t.active, 0);assert.equal(t.paths.length, new Set(t.paths).size);assert.ok(t.paths.length < 281);assert.equal(cache.diagnostics().retainedBytes, 0);assert.equal(cache.diagnostics().readingBytes, 0);assert.equal(cache.diagnostics().files, 0);await cache.clear();
  }
});

test('caller cancel, explicit clear, byte/file budgets and canonical resolver failures remain bounded', async () => {
  const controller = new AbortController(), t = transport({delay: 4, onStart: (_, n) => {if (n === 8) controller.abort();}}), cache = createModernCantinaAssetCache({resolveAsset, fetcher: t.fetcher, signal: controller.signal});await assert.rejects(cache.prime(), {name: 'AbortError'});assert.equal(t.active, 0);assert.equal(cache.diagnostics().readingBytes, 0);await cache.clear();
  const slow = transport({delay: 25}), clearing = createModernCantinaAssetCache({resolveAsset, fetcher: slow.fetcher}), priming = clearing.prime();await clearing.clear();await assert.rejects(priming, {name: 'AbortError'});assert.equal(slow.active, 0);assert.equal(clearing.diagnostics().retainedBytes, 0);
  for (const budget of [{maxBytes: supportRaw.length - 1}, {maxFiles: 280}]) {const t = transport(), cache = createModernCantinaAssetCache({resolveAsset, fetcher: t.fetcher, ...budget});await assert.rejects(cache.prime(), /budget/);assert.ok(cache.diagnostics().highWaterBytes <= (budget.maxBytes || 96 * 1024 ** 2));assert.equal(cache.diagnostics().retainedBytes, 0);assert.equal(cache.diagnostics().inFlight, 0);await cache.clear();}
  const relativeTransport=transport(),relative=createModernCantinaAssetCache({resolveAsset:p=>prefix+p,origin,fetcher:relativeTransport.fetcher});await relative.prime();assert.equal(digest(await(await relative.fetch(prefix+SUPPORT)).arrayBuffer()),MODERN_SUPPORT_SHA256);await relative.clear();
  const escaped = createModernCantinaAssetCache({resolveAsset: p => p === SUPPORT ? resolveAsset(p) : 'http://other.invalid/' + p, fetcher: transport().fetcher});await assert.rejects(escaped.prime(), /resolver escaped/);await escaped.clear();
  for (const concurrency of [0, 7, 100]) assert.throws(() => createModernCantinaAssetCache({resolveAsset, concurrency}));
});

test('actual unchanged native factory renders identical room/pose/pixels through cached private-prefix transport and disposes', {timeout: 120000}, async () => {
  const {chromium} = await import('@playwright/test'), work = path.join(root, 'work/modern-static-load');await fs.mkdir(work, {recursive: true});const requests = [], errors = [], failures = [], blocked = [];
  const html = `<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#17151c}canvas{display:block}</style><script type="importmap">{"imports":{"three":"/starwars/vendor/three.module.js"}}</script><script type="module">
import * as THREE from 'three';import {createModernCantinaRoom as original} from '/starwars/assets/cantina-modern-runtime/room.mjs';import {createModernCantinaRoom as cached} from '/starwars/modern-cantina-cached-room.js';
const renderer=new THREE.WebGLRenderer({antialias:false,preserveDrawingBuffer:true});renderer.setPixelRatio(1);renderer.setSize(1280,720);renderer.outputColorSpace=THREE.SRGBColorSpace;renderer.setClearColor(0x17151c);document.body.append(renderer.domElement);let room,scene,camera,mode;const references=new Map();
const hash=async a=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',a))].map(n=>n.toString(16).padStart(2,'0')).join('');
window.modernCacheFixture={ready:true,async run(selectedMode){mode=selectedMode;let active=0,high=0,count=0;const fetcher=async(u,o)=>{active++;high=Math.max(high,active);count++;try{await new Promise(r=>setTimeout(r,6));return await fetch(u,o);}finally{active--;}};const start=performance.now();room=await(mode==='original'?original:cached)({THREE,resolveAsset:p=>new URL('/starwars/'+p,location.href),fetcher,colorPolicy:mode==='corrected'?'native-gamma-identity':'legacy-three-srgb'});const elapsedMs=performance.now()-start;scene=new THREE.Scene();scene.add(room.root);camera=room.getCameras().find(c=>c.id==='review-arc10').camera;camera.aspect=1280/720;camera.updateProjectionMatrix();const d=room.getDiagnostics();let nodes=0,meshes=0;room.root.traverse(n=>{if(n.userData.nativeNodeId)nodes++;if(n.isMesh)meshes++;});return{elapsedMs,count,high,nodes,meshes,diagnostics:d,markers:{centralBoardNodeId:room.getMarkers().centralBoardNodeId,doorNodeId:room.getMarkers().doorNodeId,bodyMeasurements:room.getMarkers().bodyMeasurements},cameras:room.getCameras().map(c=>({id:c.id,p:c.camera.position.toArray(),q:c.camera.quaternion.toArray()}))};},async render(t){room.update(t);renderer.render(scene,camera);const gl=renderer.getContext();gl.finish();const pixels=new Uint8Array(1280*720*4);gl.readPixels(0,0,1280,720,gl.RGBA,gl.UNSIGNED_BYTE,pixels);const state=[];room.root.traverse(n=>{if(n.userData.nativeNodeId||n.userData.nativeRendererId)state.push([n.userData.nativeNodeId??null,n.userData.nativeRendererId??null,n.matrixWorld.elements,n.skeleton?Array.from(n.skeleton.boneMatrices):null]);});let delta=null;if(mode==='original')references.set(t,pixels.slice());else{const before=references.get(t);let changedPixels=0,maxChannelDifference=0;for(let i=0;i<pixels.length;i+=4){let changed=false;for(let c=0;c<4;c++){const d=Math.abs(pixels[i+c]-before[i+c]);changed ||= d!==0;maxChannelDifference=Math.max(maxChannelDifference,d);}if(changed)changedPixels++;}delta={changedPixels,maxChannelDifference};}return{pixelSha256:await hash(pixels),poseSha256:await hash(new TextEncoder().encode(JSON.stringify(state))),calls:renderer.info.render.calls,triangles:renderer.info.render.triangles,delta};},dispose(){room.dispose();return room.getDiagnostics().resources;},destroy(){renderer.dispose();renderer.forceContextLoss();}};
</script>`;
  const server = createServer(async (req, res) => {
    try {const name = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname);if (req.method !== 'GET') return res.writeHead(405).end();if (name === '/starwars/fixture.html') return res.writeHead(200, {'Content-Type': 'text/html'}).end(html);
      let file;if (name.startsWith('/starwars/vendor/') && /^three\.(?:module|core)\.js$/.test(name.slice('/starwars/vendor/'.length))) file = path.join(root, 'node_modules/three/build', name.slice('/starwars/vendor/'.length));
      else if (name.startsWith('/starwars/')) {const p = name.slice('/starwars/'.length);if (!(p === 'modern-cantina-asset-cache.js' || p === 'modern-cantina-cached-room.js' || p === 'modern-native-color-pipeline.js' || p.startsWith('assets/cantina-modern/') || p.startsWith('assets/cantina-modern-runtime/')) || p.includes('..')) return res.writeHead(404).end();file = path.join(root, p);}
      else return res.writeHead(404).end();const raw = await fs.readFile(file);res.writeHead(200, {'Content-Type': /\.(?:mjs|js)$/.test(file) ? 'text/javascript' : file.endsWith('.json') ? 'application/json' : file.endsWith('.png') ? 'image/png' : 'application/octet-stream'}).end(raw);
    } catch {res.writeHead(404).end();}
  });await new Promise(r => server.listen(0, '127.0.0.1', r));const base = 'http://127.0.0.1:' + server.address().port;let browser;
  try {
    browser = await chromium.launch({channel: process.env.MODERN_CACHE_BROWSER || 'msedge', headless: true, args: ['--use-angle=d3d11', '--renderer-process-limit=1', '--num-raster-threads=1']});const page = await browser.newPage({viewport: {width: 1280, height: 720}});page.on('pageerror', e => errors.push(e.message));page.on('console', m => {if (m.type() === 'error') errors.push(m.text());});page.on('requestfailed', r => failures.push(r.failure()?.errorText));
    await page.route('**/*', r => {const q = r.request();if (q.url().endsWith('/favicon.ico')) return r.fulfill({status: 204});requests.push({method: q.method(), path: q.url().replace(base, '')});if (!q.url().startsWith(base + '/starwars/') || q.method() !== 'GET' || q.url().includes('/api/')) {blocked.push(q.url());return r.abort();}return r.continue();});
    await page.goto(base + '/starwars/fixture.html');await page.waitForFunction(() => window.modernCacheFixture?.ready);const results = {};
    for (const mode of ['original', 'cached', 'corrected']) {const construction = await page.evaluate(m => modernCacheFixture.run(m), mode), t0 = await page.evaluate(() => modernCacheFixture.render(0));await page.screenshot({path: path.join(work, mode + '-t0.png')});const t15 = await page.evaluate(() => modernCacheFixture.render(1.5));await page.screenshot({path: path.join(work, mode + '-t15.png')});const disposal = await page.evaluate(() => modernCacheFixture.dispose());assert.ok(Object.values(disposal.live).every(v => v === 0));results[mode] = {construction, t0, t15, disposal};}
    await fs.writeFile(path.join(work, 'browser-interim.json'), JSON.stringify(results,null,2));
    assert.equal(results.original.construction.count, 281);assert.equal(results.original.construction.high, 1);assert.equal(results.cached.construction.count, 281);assert.ok(results.cached.construction.high <= 4);assert.ok(results.cached.construction.high > 1);
    const {colorPresentation,...cachedNativeDiagnostics}=results.cached.construction.diagnostics;assert.equal(colorPresentation.mode,'legacy-three-srgb');assert.deepEqual(cachedNativeDiagnostics, results.original.construction.diagnostics);assert.deepEqual(results.cached.construction.markers, results.original.construction.markers);assert.deepEqual(results.cached.construction.cameras, results.original.construction.cameras);for(const time of ['t0','t15']){assert.equal(results.cached[time].calls,results.original[time].calls);assert.equal(results.cached[time].triangles,results.original[time].triangles);assert.equal(results.cached[time].poseSha256,results.original[time].poseSha256);}
    assert.equal(results.corrected.construction.diagnostics.colorPresentation.mode,'native-gamma-identity');assert.equal(results.corrected.t0.poseSha256,results.original.t0.poseSha256);assert.equal(results.corrected.t0.calls,results.original.t0.calls);assert.equal(results.corrected.t0.triangles,results.original.t0.triangles);assert.ok(results.corrected.t0.delta.changedPixels>100000);assert.equal(results.corrected.t15.poseSha256,results.original.t15.poseSha256);assert.equal(results.cached.t0.pixelSha256,results.original.t0.pixelSha256);assert.ok(results.cached.t15.delta.changedPixels<=32);assert.ok(results.cached.t15.delta.maxChannelDifference<=1);assert.notEqual(results.cached.t0.pixelSha256, results.cached.t15.pixelSha256);
    await page.evaluate(() => modernCacheFixture.destroy());assert.deepEqual(errors, []);assert.deepEqual(failures, []);assert.deepEqual(blocked, []);await fs.writeFile(path.join(work, 'browser-report.json'), JSON.stringify({passed: true, results, requests: requests.length, errors, failures, blocked, qualification: 'Original factory/private-prefix static fixture with injected6mslatency; actual protected-host latency is primary-owned QA.'}, null, 2));
    console.log('Original/cached native room: ' + results.original.construction.elapsedMs.toFixed(0) + '/' + results.cached.construction.elapsedMs.toFixed(0) + 'ms; identical world/skin poses; t0pixel exact; t1.5pixel delta'+JSON.stringify(results.cached.t15.delta)+';281requests each');
  } finally {await browser?.close();server.closeAllConnections();await new Promise(r => server.close(r));}
});
