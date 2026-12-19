import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {build, preview} from 'vite';
import {chromium} from './browser-test-support.js';
import {createHash} from 'node:crypto';
import {projectConfirmedRosterScope} from '../roster-room/projection.js';

test('real native Roster Room: exact 3D home poses, full manifest coverage,230-union counts, privacy and clean reentry', {timeout: 90000}, async t => {
  const root = fileURLToPath(new URL('../', import.meta.url)), output = path.join(root, 'work/roster-room');
  try {await fs.access(path.join(root, 'dist/character-models/manifest.json'));} catch {t.skip('Local original native model package unavailable');return;}
  await fs.mkdir(output, {recursive: true});
  let actualInput = null;
  if (process.env.ROSTER_ROOM_CACHED_STATUS) {
    const file = path.resolve(process.env.ROSTER_ROOM_CACHED_STATUS);
    if (path.basename(file) !== 'handoff-final-idle-status.json') throw Error('Only the explicitly authorized public final-idle-status capture may be used');
    const bytes = await fs.readFile(file), snapshot = JSON.parse(bytes.toString('utf8').replace(/^\uFEFF/, '')), native = JSON.parse(await fs.readFile(path.join(root, 'assets/roster/catalogue.json'), 'utf8'));
    const rows = snapshot.accountBalances?.accounts;if (!Array.isArray(rows)) throw Error('Public cached account rosters absent');
    const fields = ['instanceId', 'definition', 'definitionId', 'type', 'loaned', 'borrowed', 'preview', 'temporary', 'npc', 'isNpc', 'owned', 'isOwned'];
    const frames = rows.map(row => ({source: 'confirmed-snapshot', confirmed: true, profile: {allyCode: row.allyCode, name: row.name, snapshotRevision: row.snapshotRevision, syncedAt: row.syncedAt, rosterCount: row.rosterCount,
      roster: row.roster.map(unit => Object.fromEntries(fields.filter(key => key in unit).map(key => [key, unit[key]])))}}));
    const accounts = rows.map(row => row.allyCode), expected = projectConfirmedRosterScope(frames, {mode: 'union', accounts}, native);
    assert.equal(expected.completeScope, true);actualInput = {frames, accounts, expected, sourceSha256: createHash('sha256').update(bytes).digest('hex')};
  }
  const errors = [], failed = [], blocked = [], requests = [];
  const outDir = 'work/roster-room/build';
  await build({configFile: false, root, base: '/', logLevel: 'error', build: {outDir, emptyOutDir: true, minify: false, rollupOptions: {input: path.join(root, 'tests/fixtures/roster-room/index.html')}}});
  const server = await preview({configFile: false, root, logLevel: 'error', build: {outDir}, preview: {host: '127.0.0.1', port: 0}, plugins: [{name: 'held-original-character-package', configurePreviewServer(vite) {
      vite.middlewares.use('/character-models', async (request, response, next) => {
        const file = new URL(request.url, 'http://127.0.0.1').pathname.slice(1);
        if (request.method !== 'GET' || !(file === 'manifest.json' || /^[a-z0-9_-]+-[a-f0-9]{16}\.(glb|json)$/.test(file))) return next();
        try {const bytes = await fs.readFile(path.join(root, 'dist/character-models', file));response.setHeader('Content-Type', file.endsWith('.json') ? 'application/json' : 'model/gltf-binary');response.end(bytes);} catch {response.statusCode = 404;response.end();}
      });
      vite.middlewares.use('/assets/cantina/owned-poses-v2', async (request, response, next) => {
        const file = new URL(request.url, 'http://127.0.0.1').pathname.slice(1);if (request.method !== 'GET' || !['han.glb', 'han-idle.json'].includes(file)) return next();
        try {const bytes = await fs.readFile(path.join(root, 'assets/cantina/owned-poses-v2', file));response.setHeader('Content-Type', file.endsWith('.json') ? 'application/json' : 'model/gltf-binary');response.end(bytes);} catch {response.statusCode = 404;response.end();}
      });
    }}]});
  const address = server.httpServer.address(), origin = `http://127.0.0.1:${address.port}`;let browser;
  try {
    browser = await chromium.launch({channel: process.env.ROSTER_ROOM_BROWSER || 'msedge', headless: true, args: ['--use-angle=d3d11', '--renderer-process-limit=1', '--num-raster-threads=1']});
    const page = await browser.newPage({viewport: {width: 1280, height: 720}, reducedMotion: 'reduce'});
    page.on('pageerror', error => {errors.push(error.message);process.stderr.write(`Roster fixture page error: ${error.message}\n`);});page.on('console', message => {if (message.type() === 'error' && !message.text().includes('favicon')) {errors.push(message.text());process.stderr.write(`Roster fixture browser error: ${message.text()}\n`);}});
    page.on('requestfailed', request => failed.push({url: request.url().split('?')[0], error: request.failure()?.errorText}));
    await page.route('**/*', route => {const request = route.request(), url = request.url();requests.push({method: request.method(), path: url.replace(origin, '')});
      if (url.endsWith('/favicon.ico')) return route.fulfill({status: 204});
      if (request.method() !== 'GET' || !url.startsWith(origin + '/') || url.includes('/api/')) {blocked.push({method: request.method(), url});return route.abort();}return route.continue();});
    await page.goto(origin + '/tests/fixtures/roster-room/', {waitUntil: 'domcontentloaded', timeout: 30000});
    try {await page.waitForFunction(() => window.rosterRoomFixture?.ready, null, {timeout: 30000});}
    catch (failure) {throw Error(JSON.stringify({failure: failure.message, errors, failed, fixture: await page.evaluate(() => window.rosterRoomFixture ? {state: rosterRoomFixture.state(), provider: rosterRoomFixture.providerState()} : 'module not initialized')}));}
    const first = await page.evaluate(() => rosterRoomFixture.state());
    assert.equal(first.counts.total, 4);assert.equal(first.counts.rendered, 2, JSON.stringify(first));assert.equal(first.counts.pending, 2);
    assert.equal(first.entries.find(row => row.definition === 'VADER').ownershipCount, 2);
    assert.ok(first.entries.find(row => row.definition === 'HANSOLO').placement.x < 0);assert.ok(first.entries.find(row => row.definition === 'VADER').placement.x > 0);
    assert.equal(await page.evaluate(() => rosterRoomFixture.coverage.filter(row => row.modelAvailable).length), 351);
    assert.equal(first.budgets.animatedActors, 0);assert.ok(first.renderer.triangles > 1000);assert.ok(first.renderer.calls < 100);
    assert.equal(await page.evaluate(() => [...document.querySelector('#room').shadowRoot.querySelectorAll('*')].some(node => (node.textContent + node.title).includes('111222333') || (node.textContent + node.title).includes('444555666'))), false);
    await page.getByRole('button', {name: 'Privacy on', exact: true}).click();assert.equal(await page.evaluate(() => rosterRoomFixture.state().privacy), false);
    await page.getByRole('button', {name: 'Privacy off', exact: true}).click();assert.equal(await page.evaluate(() => rosterRoomFixture.state().privacy), true);
    const sourceMetrics = await page.evaluate(() => {const result = [];rosterRoomFixture.room.scene.traverse(node => {if (node.userData.rosterRoomDefinition) {const meshes = [];node.traverse(child => {if (child.isMesh) meshes.push(child.name);});result.push({definition: node.userData.rosterRoomDefinition, scale: node.scale.toArray(), meshes, x: node.position.x, y: node.position.y});}});return result;});
    assert.equal(sourceMetrics.length, 2);assert.ok(sourceMetrics.every(row => row.scale[1] > 2));
    await page.screenshot({path: path.join(output, 'native-union-1280.png')});
    const repeatedGeneration = await page.evaluate(async () => {const f = rosterRoomFixture;const before = f.room.getState().generation;await f.room.update({frames: f.frames, scope: {mode: 'union', accounts: ['111222333', '444555666']}});return {before, after: f.room.getState().generation};});
    assert.equal(repeatedGeneration.before, repeatedGeneration.after);
    const single = await page.evaluate(() => rosterRoomFixture.single());assert.equal(single.counts.total, 2);assert.equal(single.counts.rendered, 1);assert.equal(single.counts.pending, 1);
    const again = await page.evaluate(() => rosterRoomFixture.hideShow());assert.equal(again.counts.rendered, 1);
    const beforeLarge = Date.now(), large = await page.evaluate(() => rosterRoomFixture.large()), largeMs = Date.now() - beforeLarge;
    assert.equal(large.counts.total, 230);assert.equal(large.counts.ownerships, 290);assert.equal(large.counts.rendered, 2);assert.equal(large.counts.pending, 228);
    assert.equal(large.entries.length, 230);assert.ok(large.entries.filter(row => row.status !== 'ready').every(row => row.reason === 'native-unit-basis-evidence-unavailable'));
    assert.ok(largeMs < 15000, `230-character projection/settling took ${largeMs}ms`);
    await page.setViewportSize({width: 980, height: 620});await page.screenshot({path: path.join(output, 'native-230-scope-980.png')});
    const geometry = await page.evaluate(() => {const root = document.querySelector('#room'), shadow = root.shadowRoot;return {documentOverflow: document.documentElement.scrollHeight > innerHeight || document.documentElement.scrollWidth > innerWidth,
      host: root.getBoundingClientRect().toJSON(), canvas: shadow.querySelector('canvas').getBoundingClientRect().toJSON(), counts: shadow.querySelector('.counts').textContent};});
    assert.equal(geometry.documentOverflow, false);assert.equal(geometry.canvas.width, 980);assert.equal(geometry.canvas.height, 620);
    await page.setViewportSize({width: 390, height: 740});await page.waitForTimeout(50);await page.screenshot({path: path.join(output, 'native-230-scope-mobile.png')});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth || document.documentElement.scrollHeight > innerHeight), false);
    let actualCached = null;
    if (actualInput) {
      await page.setViewportSize({width: 1280, height: 720});const started = Date.now();
      const result = await page.evaluate(({frames, accounts}) => rosterRoomFixture.actual(frames, accounts), {frames: actualInput.frames, accounts: actualInput.accounts});
      const admitted = actualInput.expected.entries.filter(row => ['VADER', 'HANSOLO'].includes(row.definition)).map(row => row.definition);
      assert.equal(result.counts.total, actualInput.expected.counts.total);assert.equal(result.counts.ownerships, actualInput.expected.counts.ownerships);assert.equal(result.counts.confirmedAccounts, actualInput.accounts.length);assert.equal(result.counts.rendered, admitted.length);assert.equal(result.counts.pending, result.counts.total - admitted.length);
      assert.equal(result.completeScope, true);assert.equal(result.diagnostics.length, 0);
      assert.equal(await page.evaluate(() => [...document.querySelector('#room').shadowRoot.querySelectorAll('*')].some(node => /\b\d{9}\b/.test(node.textContent + node.title))), false);
      await page.screenshot({path: path.join(output, 'actual-eight-account-union-1280.png')});
      actualCached = {source: 'explicitly authorized final-idle public capture', sourceSha256: actualInput.sourceSha256, counts: result.counts, completeScope: result.completeScope, admittedDefinitions: admitted, elapsedMs: Date.now() - started, privacy: true, noInstanceOrAccountIdentitiesExported: true};
    }
    const absent = await page.evaluate(() => rosterRoomFixture.zeroIdentity());assert.equal(absent.counts.total, 0);assert.equal(absent.counts.rendered, 0);assert.equal(absent.completeScope, false);assert.ok(absent.diagnostics.some(row => row.reason === 'invalid-or-ambiguous-owned-unit-identity'));
    const ended = await page.evaluate(() => rosterRoomFixture.destroy());assert.equal(ended.state.destroyed, true);assert.equal(ended.provider.activeLeases, 0);assert.equal(ended.provider.templates, 0);
    assert.equal(await page.evaluate(() => document.querySelector('#room').shadowRoot.childNodes.length), 0);
    // The mounted view delegates privacy to the global owner. A request alone
    // cannot expose account text while the owner still confirms Privacy on.
    await page.goto(origin + '/tests/fixtures/roster-room/?privacyOwner', {waitUntil: 'domcontentloaded'});
    await page.waitForFunction(() => window.rosterRoomFixture?.ready);
    await page.getByRole('button', {name: 'Privacy on', exact: true}).click();
    assert.deepEqual(await page.evaluate(() => rosterRoomFixture.privacyRequests), [false]);
    assert.equal(await page.evaluate(() => rosterRoomFixture.state().privacy), true);
    assert.equal(await page.evaluate(() => [...document.querySelector('#room').shadowRoot.querySelectorAll('*')].some(n => /111222333|444555666/.test(n.textContent + n.title))), false);
    await page.evaluate(() => rosterRoomFixture.privacy(false));
    await page.getByRole('button', {name: 'Privacy off', exact: true}).click();
    assert.deepEqual(await page.evaluate(() => rosterRoomFixture.privacyRequests), [false, true]);
    assert.equal(await page.evaluate(() => rosterRoomFixture.state().privacy), false);
    await page.evaluate(() => rosterRoomFixture.privacy(true));
    assert.equal(await page.evaluate(() => rosterRoomFixture.state().privacy), true);
    await page.evaluate(() => rosterRoomFixture.hideShow());
    await page.getByRole('button', {name: 'Privacy on', exact: true}).click();
    assert.deepEqual(await page.evaluate(() => rosterRoomFixture.privacyRequests), [false, true, false]);
    await page.evaluate(() => rosterRoomFixture.destroy());
    assert.equal(await page.evaluate(() => document.querySelector('#room').shadowRoot.childNodes.length), 0);

    assert.deepEqual(errors, []);assert.deepEqual(blocked, []);assert.deepEqual(failed, []);
    await fs.writeFile(path.join(output, 'browser-report.json'), JSON.stringify({passed: true, first, sourceMetrics, large, largeMs, geometry, actualCached, ended, errors, blocked, failed,
      modelCoverage: 351, renderedFixtureDefinitions: ['VADER', 'HANSOLO'], remainingBasisProof: 228, requestCount: requests.length,
      apiRequests: requests.filter(request => request.path.includes('/api/')), note: actualCached
        ? 'Synthetic stress fixtures plus the explicitly authorized cached public roster were checked. Only aggregate actual counts were exported. Original held GLBs/native home poses; no live account query or game request.'
        : 'All roster identities are synthetic fixture IDs; source GLBs/native home poses are original held asset bytes. No actual account job or snapshot was queried.'}, null, 2));
  } finally {await browser?.close();server.httpServer.closeAllConnections();await new Promise(resolve => server.httpServer.close(resolve));}
});
