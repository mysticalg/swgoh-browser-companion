import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {build, preview} from 'vite';
import {chromium} from './browser-test-support.js';
import {projectConfirmedRosterScope} from '../roster-room/projection.js';

test('actual eight-account collection renders all admissible original source poses with native species scale and bounded resources', {timeout: 240000}, async t => {
  if (!process.env.ROSTER_ROOM_CACHED_STATUS) {t.skip('Requires explicitly authorized final-idle public roster capture');return;}
  const file = path.resolve(process.env.ROSTER_ROOM_CACHED_STATUS);assert.equal(path.basename(file), 'handoff-final-idle-status.json');
  const root = fileURLToPath(new URL('../', import.meta.url)), out = path.join(root, 'work/roster-room/full-source');
  await fs.mkdir(out, {recursive: true});
  const bytes = await fs.readFile(file), saved = JSON.parse(bytes.toString('utf8').replace(/^\uFEFF/, ''));
  const fields = ['instanceId', 'definition', 'definitionId', 'type', 'loaned', 'borrowed', 'preview', 'temporary', 'npc', 'isNpc', 'owned', 'isOwned'];
  const frames = saved.accountBalances.accounts.map(p => ({source: 'confirmed-snapshot', confirmed: true, profile: {allyCode: p.allyCode,
    snapshotRevision: p.snapshotRevision, syncedAt: p.syncedAt, rosterCount: p.rosterCount, roster: p.roster.map(r => Object.fromEntries(fields.filter(k => k in r).map(k => [k, r[k]])))}}));
  const accounts = frames.map(f => f.profile.allyCode), catalogue = JSON.parse(await fs.readFile(path.join(root, 'assets/roster/catalogue.json'), 'utf8'));
  const expected = projectConfirmedRosterScope(frames, {mode: 'union', accounts}, catalogue);
  assert.equal(expected.completeScope, true);assert.equal(expected.counts.total, 214);assert.equal(expected.counts.ownerships, 770);
  const failures = [], generationAborts = [], errors = [], requests = [], blocked = [];let generationCancellation = false;const outDir = 'work/roster-room/full-source/build';
  await build({configFile: false, root, base: '/', logLevel: 'error', build: {outDir, emptyOutDir: true, minify: false, rollupOptions: {input: path.join(root, 'tests/fixtures/roster-room/source.html')}}});
  const server = await preview({configFile: false, root, logLevel: 'error', build: {outDir}, preview: {host: '127.0.0.1', port: 0},
    plugins: [{name: 'original-roster-static-assets', configurePreviewServer(vite) {
      for (const [prefix, directory, allow] of [['/character-models', 'dist/character-models', name => name === 'manifest.json' || /^[a-z0-9_-]+-[a-f0-9]{16}\.(glb|json)$/.test(name)],
        ['/assets/roster-room-source-evidence', 'assets/roster-room-source-evidence', name => name === 'catalogue.json' || /^poses\/[a-z0-9_-]+\.json$/.test(name)],
        ['/assets/roster-room-pose-gaps', 'assets/roster-room-pose-gaps', name => name === 'catalogue.json' || name === 'source/primary-input-scope.json' || /^poses\/[a-z0-9_-]+\.json$/.test(name)],
        ['/assets/roster-room-pose-remaining15', 'assets/roster-room-pose-remaining15', name => ['catalogue.json', 'source/primary-input-scope.json', 'source/native-math.json'].includes(name) || /^poses\/[a-z0-9_-]+\.json$/.test(name)]]) {
        vite.middlewares.use(prefix, async (request, response, next) => {
          const name = new URL(request.url, 'http://127.0.0.1').pathname.slice(1);
          if (request.method !== 'GET' || !allow(name)) return next();
          try {const bytes = await fs.readFile(path.join(root, directory, name));response.setHeader('Content-Type', name.endsWith('.json') ? 'application/json' : 'model/gltf-binary');response.end(bytes);}
          catch {response.statusCode = 404;response.end();}
        });
      }
    }}]});
  const origin = 'http://127.0.0.1:' + server.httpServer.address().port;let browser;
  try {
    browser = await chromium.launch({channel: process.env.ROSTER_ROOM_BROWSER || 'msedge', headless: true,
      args: ['--use-angle=d3d11', '--renderer-process-limit=1', '--num-raster-threads=1']});
    const page = await browser.newPage({viewport: {width: 1920, height: 1080}, reducedMotion: 'reduce'});page.setDefaultTimeout(10000);
    page.on('pageerror', error => errors.push(error.message));page.on('console', m => {if (['error', 'warning'].includes(m.type())) errors.push(m.text());});
    page.on('requestfailed', request => {const row = {url: request.url().replace(origin, '').split('?')[0], error: request.failure()?.errorText};
      if (generationCancellation && row.error === 'net::ERR_ABORTED' && /^\/(?:character-models\/[a-z0-9_-]+-[a-f0-9]{16}\.(?:glb|json)|assets\/roster-room-(?:source-evidence|pose-gaps|pose-remaining15)\/poses\/[a-z0-9_-]+\.json)$/.test(row.url)) generationAborts.push(row);else failures.push(row);});
    await page.route('**/*', route => {const r = route.request();requests.push({method: r.method(), path: r.url().replace(origin, '')});if (r.url().endsWith('/favicon.ico')) return route.fulfill({status: 204});
      if (r.method() !== 'GET' || !r.url().startsWith(origin + '/') || r.url().includes('/api/')) {blocked.push(r.url());return route.abort();}return route.continue();});
    await page.goto(origin + '/tests/fixtures/roster-room/source.html', {waitUntil: 'domcontentloaded'});await page.waitForFunction(() => window.sourceRosterFixture?.ready, null, {timeout: 30000});
    const start = Date.now(), full = await page.evaluate(({frames, accounts}) => sourceRosterFixture.apply(frames, {mode: 'union', accounts}), {frames, accounts});
    const elapsedMs = Date.now() - start, audit = await page.evaluate(() => sourceRosterFixture.audit()), budget = await page.evaluate(() => sourceRosterFixture.budget());
    assert.equal(full.counts.total, 214);assert.equal(full.counts.ownerships, 770);assert.equal(full.counts.confirmedAccounts, 8);assert.equal(full.completeScope, true);
    assert.equal(full.counts.rendered, 214, JSON.stringify(full.counts));assert.equal(full.counts.pending, 0);
    const rex = full.entries.find(e => e.definition === 'CAPTAINREX');assert.match(rex.renderingNote, /reference pose/);
    assert.equal(full.entries.filter(e => e.renderingNote).length, 1);
    assert.ok(full.framing.columns < 16);assert.ok(full.framing.medianBodyPixels > 0);
    assert.ok(full.counts.rendered > 96);assert.equal(full.counts.loading, 0);assert.ok(budget.loadHighWater <= 2);assert.ok(budget.retainedBytes < 512 * 1024 * 1024);
    const allowed = new Set(['native-source-direct-bindings-unresolved', 'native-source-own-controller-idle-unavailable', 'native-source-exact-pose-sample-unavailable',
      'native-source-quaternion-matrix-proof-unavailable', 'native-source-euler-order-proof-unavailable', 'native-source-pose-node-ambiguous']);
    const remaining = full.entries.filter(e => e.status !== 'ready');assert.ok(remaining.every(e => allowed.has(e.reason)), JSON.stringify(remaining.filter(e => !allowed.has(e.reason))));
    const placed = full.entries.filter(e => e.placement);
    for (const a of placed) for (const b of placed) if (a.side === b.side && a.placement.row < b.placement.row) assert.ok(a.placement.height <= b.placement.height + 1e-10);
    const vader = placed.find(e => e.definition === 'VADER'), yoda = placed.find(e => e.definition === 'GRANDMASTERYODA'), r2 = placed.find(e => e.definition === 'R2D2_LEGENDARY');
    assert.ok(vader && yoda && yoda.placement.height < vader.placement.height * .75);
    assert.ok(r2 && r2.placement.height < vader.placement.height * .75);
    assert.equal(audit.filter(a => a.maxSourceBoundsError !== undefined).length, 58);
    assert.ok(audit.filter(a => a.maxSourceBoundsError !== undefined).every(a => a.maxSourceBoundsError < .00002));
    assert.ok(audit.filter(a => placed.some(p => p.definition === a.definition)).every(a => a.maxRoundTripError < 1e-10));
    assert.equal(await page.evaluate(() => [...document.querySelector('#room').shadowRoot.querySelectorAll('*')].some(n => /\b\d{9}\b/.test(n.textContent + n.title))), false);
    await page.screenshot({path: path.join(out, 'actual-collection-1920.png')});
    await page.setViewportSize({width: 1280, height: 720});await page.waitForTimeout(50);await page.screenshot({path: path.join(out, 'actual-collection-1280.png')});
    await page.evaluate(() => sourceRosterFixture.focus('GRANDMASTERYODA'));await page.screenshot({path: path.join(out, 'native-yoda-focus.png')});
    const smallest = [...frames].sort((a, b) => a.profile.rosterCount - b.profile.rosterCount)[0].profile.allyCode;
    const singleExpected = projectConfirmedRosterScope(frames, {mode: 'single', accounts: [smallest]}, catalogue);
    const single = await page.evaluate(account => sourceRosterFixture.scope({mode: 'single', accounts: [account]}), smallest);
    assert.equal(single.counts.total, singleExpected.counts.total);assert.equal(single.counts.confirmedAccounts, 1);assert.ok(single.entries.every(e => singleExpected.entries.some(x => x.definition === e.definition)));
    const subsetAccounts = [accounts[0], accounts[accounts.length - 1]], subsetExpected = projectConfirmedRosterScope(frames, {mode: 'union', accounts: subsetAccounts}, catalogue);
    const subset = await page.evaluate(accounts => sourceRosterFixture.scope({mode: 'union', accounts}), subsetAccounts);
    assert.equal(subset.counts.total, subsetExpected.counts.total);assert.equal(subset.counts.ownerships, subsetExpected.counts.ownerships);
    const again = await page.evaluate(() => sourceRosterFixture.hideShow());assert.equal(again.counts.total, subset.counts.total);assert.equal(again.counts.rendered, subset.counts.rendered);
    await page.setViewportSize({width: 980, height: 620});await page.waitForTimeout(50);assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth || document.documentElement.scrollHeight > innerHeight), false);
    await page.screenshot({path: path.join(out, 'actual-subset-980.png')});
    await page.setViewportSize({width: 390, height: 740});await page.waitForTimeout(50);assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth || document.documentElement.scrollHeight > innerHeight), false);
    await page.screenshot({path: path.join(out, 'actual-subset-mobile.png')});
    assert.deepEqual(failures, []);generationCancellation = true;
    const superseded = await page.evaluate(async ({accounts, smallest}) => {sourceRosterFixture.room.hide();await sourceRosterFixture.room.show({scope: {mode: 'union', accounts}});await sourceRosterFixture.room.update({scope: {mode: 'single', accounts: [smallest]}});await sourceRosterFixture.room.whenSettled();return sourceRosterFixture.state();}, {accounts, smallest});
    assert.equal(superseded.counts.total, singleExpected.counts.total);assert.equal(superseded.counts.rendered, singleExpected.counts.total);assert.equal(superseded.counts.pending, 0);
    assert.ok(superseded.entries.every(e => singleExpected.entries.some(x => x.definition === e.definition)));
    assert.ok((await page.evaluate(() => sourceRosterFixture.budget())).loadHighWater <= 2);
    await page.waitForTimeout(50);generationCancellation = false;assert.ok(generationAborts.length <= 6);
    const ended = await page.evaluate(() => sourceRosterFixture.destroy());assert.equal(ended.budget.retainedBytes, 0);assert.equal(ended.budget.activeLeases, 0);assert.equal(ended.budget.templates, 0);
    assert.deepEqual(errors, []);assert.deepEqual(failures, []);assert.deepEqual(blocked, []);
    const reasonCounts = {};for (const row of remaining) reasonCounts[row.reason] = (reasonCounts[row.reason] || 0) + 1;
    await fs.writeFile(path.join(out, 'browser-report.json'), JSON.stringify({passed: true, sourceCaptureSha256: createHash('sha256').update(bytes).digest('hex'),
      full, elapsedMs, budget, audit, reasonCounts, singleCounts: single.counts, subsetCounts: subset.counts, supersededCounts: superseded.counts, ended, errors, failures, generationAborts, blocked, requestCount: requests.length,
      apiRequests: requests.filter(r => r.path.includes('/api/')), note: 'Only confirmed aggregate scope/definition evidence exported; no account names/codes/instance IDs; original source static GETs only.'}, null, 2));
    console.log('Actual native collection: ' + full.counts.rendered + '/214 rendered; ' + full.counts.pending + ' concrete source gaps; ' + budget.retainedBytes + ' estimated retained bytes; ' + elapsedMs + 'ms');
  } finally {await browser?.close();server.httpServer.closeAllConnections();await new Promise(resolve => server.httpServer.close(resolve));}
});
