import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {loadSmartRunRewardsPackage, compileSmartRunRewardsSourceAudio} from '../smart-run-rewards-package.js';

const root = new URL('../assets/smart-run-native-rewards/', import.meta.url);
const names = ['manifest.json', 'layout/rewards.json', 'layout/victory.json', 'layout/currencyCell.json',
  'animation/rewards.json', 'animation/victory.json', 'prefabs/rewards.json', 'audio/graph.json'];
const bytes = new Map(await Promise.all(names.map(async name => [name, await readFile(new URL(name, root))])));
const manifest = JSON.parse(bytes.get('manifest.json')), graph = JSON.parse(bytes.get('audio/graph.json'));
const baseURL = 'https://fixture.invalid/starwars/assets/smart-run-native-rewards/';
const presentation = {buttonState: {_audioEventKey: 'PLAY_UI_BATTLEVICTORY_CONTINUECLICKED'}};
const compile = (overrides = {}) => compileSmartRunRewardsSourceAudio({manifest, graph, presentation, baseURL, ...overrides});
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-10, `${a} != ${b}`);
function fixture({edit, response} = {}) {
  const calls = []; let active = 0, maximum = 0, readBytes = 0;
  return {calls, get maximum() { return maximum; }, get readBytes() { return readBytes; },
    async fetcher(url, options) {
      assert.ok(url.startsWith(baseURL)); const path = url.slice(baseURL.length);
      assert.ok(bytes.has(path), `Only the eight static JSON inputs may be read: ${path}`);
      assert.deepEqual(options, {method: 'GET', credentials: 'omit', redirect: 'error'});
      calls.push(path); active++; maximum = Math.max(maximum, active);
      await new Promise(resolve => setTimeout(resolve, path === 'manifest.json' ? 0 : 2));
      active--; const data = edit?.(path, bytes.get(path)) ?? bytes.get(path);
      readBytes += data.byteLength;
      return response?.(path, data) ?? new Response(data, {headers: {'content-length': String(data.byteLength)}});
    }};
}

test('loads exactly eight sealed JSON files with three-way bounded static reads and native presentation', async () => {
  const f = fixture(), result = await loadSmartRunRewardsPackage({baseURL, fetcher: f.fetcher});
  assert.equal(result.baseURL, baseURL); assert.equal(result.programs instanceof Map, true);
  assert.deepEqual([...f.calls].sort(), [...names].sort()); assert.equal(f.calls[0], 'manifest.json');
  assert.equal(f.maximum, 3); assert.equal(f.readBytes, [...bytes.values()].reduce((sum, b) => sum + b.byteLength, 0));
  assert.equal(result.presentation.victoryDuration, 3);
  assert.deepEqual(result.presentation.roles.window.authoredRectTopLeft, [227.5, 30, 825, 660]);
  assert.equal(result.presentation.victoryEvents.length, 1);
  assert.equal(result.presentation.victoryEvents[0].eventId, 3083728376);
  assert.equal(result.continueEventId, 674417274);
});

test('bytes used for compilation match every selected sealed native digest', () => {
  for (const path of names.slice(1)) {
    const row = manifest.outputs.find(o => o.path === path), data = bytes.get(path);
    assert.equal(data.byteLength, row.bytes);
    assert.equal(createHash('sha256').update(data).digest('hex'), row.sha256);
  }
});

test('default document base preserves the hosted subpath without requesting root or API assets', async () => {
  const descriptor = Object.getOwnPropertyDescriptor(globalThis, 'document');
  Object.defineProperty(globalThis, 'document', {configurable: true, value: {baseURI: 'https://fixture.invalid/starwars/'}});
  try {
    const f = fixture(), result = await loadSmartRunRewardsPackage({fetcher: f.fetcher});
    assert.equal(result.baseURL, baseURL); assert.equal(f.calls.length, 8);
  } finally {
    if (descriptor) Object.defineProperty(globalThis, 'document', descriptor);
    else delete globalThis.document;
  }
});

test('empty native victory event stays empty; FINAL_VICTORY music is an explicit separate parent input', () => {
  const result = compile(), display = result.programs.get(3083728376);
  assert.equal(display.status, 'empty-native-event'); assert.deepEqual(display.tracks, []);
  assert.equal(result.successMusic.sourceEventId, null);
  assert.equal(result.successMusic.selection, 'explicit-parent-smart-success-final-victory-default');
  assert.equal(result.programs.has(3022734157), false);
  assert.equal(result.programs.get(1515293301).status, 'unsupported-native-context');
  assert.equal(result.programs.get(2549599628).status, 'unsupported-native-context');
});

test('reward start preserves exact media, parent/UI/master gains and original cents', () => {
  const program = compile().programs.get(569427102), track = program.tracks[0];
  assert.equal(program.status, 'source-derived-default-playback'); assert.equal(program.tracks.length, 1);
  assert.equal(track.url, baseURL + 'audio/6782557.wav'); assert.equal(track.bus, 'effects');
  near(track.gain, 10 ** (-26 / 20)); near(track.rate, 2 ** (200 / 1200));
  assert.equal(track.source.gainDb, -26); assert.equal(track.source.pitchCents, 200);
  assert.deepEqual(track.source.routing.map(o => o.id), [418854242, 867747913, 1551306167, 2420281969, 2956659805, 2520043608, 3803692087]);
  assert.equal(track.source.routing.find(o => o.id === 2956659805).hdr, true);
  assert.deepEqual(track.source.routing.at(-1).effectIds, [142186443]);
  assert.equal(track.source.routing[0].maxInstances, 1);
  assert.equal(program.actions[1].type, 'CAkActionSetState');
});

test('exact Continue now resolves its recovered media with no generic confirm replacement', () => {
  const result = compile(), track = result.programs.get(result.continueEventId).tracks[0];
  assert.equal(track.url, baseURL + 'audio/551239909.wav'); assert.equal(track.source.objectId, 783886930);
  near(track.gain, 10 ** (-28 / 20)); assert.equal(track.rate, 1);
});

test('missing Continue is explicit even if an unrelated generic confirm exists', () => {
  const copy = structuredClone(graph); copy.decodedMedia = copy.decodedMedia.filter(m => m.id !== 551239909);
  copy.events.push({...structuredClone(graph.events.find(e => e.id === 569427102)), id: 3022734157, name: 'Play_UI_confirm'});
  const result = compile({graph: copy}), missing = result.programs.get(674417274);
  assert.equal(result.continueEventId, 674417274); assert.equal(missing.status, 'missing-media');
  assert.deepEqual(missing.tracks, []); assert.deepEqual(missing.missingMedia, [551239909]);
  assert.equal(result.programs.get(3022734157).tracks.length, 1);
});

test('FINAL_VICTORY uses the exact available 10.678s track and nearest native bus with parent gain', () => {
  const result = compile(); assert.equal(result.successMusicDiagnostic, undefined);
  const music = result.successMusic, track = music.tracks[0];
  assert.equal(music.segmentId, 524119831); assert.equal(music.trackId, 591149222);
  assert.equal(music.stateGroupId, 1238077023); assert.equal(music.stateValueId, 2854779314);
  assert.equal(track.url, baseURL + 'audio/992408796.wav'); assert.equal(track.bus, 'music');
  assert.equal(track.start, 0); assert.equal(track.offset, 0); assert.equal(track.rate, 1);
  near(track.duration, 10.678049886621315); near(track.gain, 10 ** (-15 / 20));
  assert.equal(track.source.gainDb, -15); assert.equal(track.source.outputBusId, 2940432316);
  assert.deepEqual(track.source.routing.map(o => o.id), [591149222, 524119831, 46621213, 187389368, 2940432316, 1145142795, 545402352, 3803692087]);
  assert.equal(track.source.routing.some(o => o.id === 2082426231), false);
  assert.deepEqual(track.source.routing.find(o => o.id === 1145142795).rtpcDefaults.map(r => [r.defaultValue, r.gainDb]), [[1, 0]]);
  assert.ok(music.limitations.some(s => s.includes('StepRandom')));
  assert.ok(music.limitations.some(s => s.includes('bit parity')));
});

test('native music FadeOut retains source seconds and outgoing SineRecip labels without linear substitution', () => {
  const automation = compile().successMusic.tracks[0].automation;
  assert.equal(automation.length, 1); assert.equal(automation[0].type, 'gain');
  assert.equal(automation[0].sourceType, 'FadeOut'); assert.equal(automation[0].timeBasis, 'source-seconds');
  assert.deepEqual(automation[0].points, [
    {time: 0, value: 1, sourceInterp: 9, sourceInterpName: 'Constant'},
    {time: 10.033312797546387, value: 1, sourceInterp: 7, sourceInterpName: 'SineRecip'},
    {time: 10.67805004119873, value: 0, sourceInterp: 9, sourceInterpName: 'Constant'},
  ]);
});

test('all usable audio paths refer to sealed original WAV bytes, never synthesized/renormalized audio', async () => {
  const result = compile(), tracks = [...result.programs.values(), result.successMusic].filter(Boolean).flatMap(p => p.tracks);
  assert.ok(tracks.length >= 3);
  for (const track of tracks) {
    const path = track.url.slice(baseURL.length), data = await readFile(new URL(path, root));
    const row = manifest.outputs.find(o => o.path === path);
    assert.equal(data.byteLength, row.bytes);
    assert.equal(createHash('sha256').update(data).digest('hex'), row.sha256);
    assert.equal(track.source.wavSha256, row.sha256);
  }
});

test('randomized sound properties, filters and cyclic routes do not become guessed source programs', () => {
  assert.equal(compile().programs.get(2585413620).status, 'unsupported-native-context');
  for (const change of [
    copy => { copy.objects.find(o => o.id === 418854242).fields.filter(f => f.name === 'cProps')[1].value = '1'; },
    copy => { copy.objects.find(o => o.id === 867747913).fields.find(f => f.name === 'DirectParentID').value = '418854242'; },
  ]) {
    const copy = structuredClone(graph); change(copy);
    const result = compile({graph: copy}).programs.get(569427102);
    assert.equal(result.status, 'unsupported-native-context'); assert.deepEqual(result.tracks, []);
  }
});

test('unavailable success music stays explicit without picking any StepRandom victory sample', () => {
  const copy = structuredClone(graph); copy.decodedMedia = copy.decodedMedia.filter(m => m.id !== 992408796);
  const result = compile({graph: copy}); assert.equal(result.successMusic, undefined);
  assert.equal(result.successMusicDiagnostic.status, 'missing-media');
  assert.deepEqual(result.successMusicDiagnostic.missingMedia, [992408796]);
  assert.deepEqual(result.programs.get(3083728376).tracks, []);
});

test('unproven nonzero music trims and unknown automation are rejected rather than ignored', () => {
  for (const [name, value] of [['fBeginTrimOffset', '100'], ['eAutoType', '9'], ['eTrackType', '1']]) {
    const copy = structuredClone(graph); copy.objects.find(o => o.id === 591149222).fields.find(f => f.name === name).value = value;
    const result = compile({graph: copy}); assert.equal(result.successMusic, undefined);
    assert.equal(result.successMusicDiagnostic.status, 'unsupported-native-context');
  }
});

test('invalid asset bases never reach the injected fetcher', async () => {
  for (const base of ['https://fixture.invalid/api/status', 'https://fixture.invalid/assets/other/',
    baseURL + '?token=x', baseURL + '#x', baseURL.replace('fixture.invalid', 'user:secret@fixture.invalid'), 'data:application/json,{}']) {
    let calls = 0;
    await assert.rejects(loadSmartRunRewardsPackage({baseURL: base, fetcher: () => { calls++; }}), /static asset namespace/);
    assert.equal(calls, 0);
  }
});

test('manifest path escapes and unsupported bindings stop after its one static read', async () => {
  for (const change of [
    m => { m.audio.graph = '../../api/status'; }, m => { m.sprites[0].path = 'sprites/%2e%2e/api.png'; },
    m => { m.fonts[0].path = '../api/status'; }, m => { m.screens.rewards.layout = 'https://other.invalid/data'; },
  ]) {
    const f = fixture({edit(path, data) { if (path !== 'manifest.json') return data; const copy = structuredClone(manifest); change(copy); return Buffer.from(JSON.stringify(copy)); }});
    await assert.rejects(loadSmartRunRewardsPackage({baseURL, fetcher: f.fetcher}), /Unsafe|bindings/);
    assert.deepEqual(f.calls, ['manifest.json']);
  }
});

test('truncation, changed bytes and excessive declared lengths fail closed with a drained bounded pool', async () => {
  for (const edit of [
    data => data.subarray(0, data.byteLength - 1),
    data => { const copy = Buffer.from(data); copy[10] ^= 1; return copy; },
  ]) {
    const f = fixture({edit: (path, data) => path === 'layout/rewards.json' ? edit(data) : data});
    await assert.rejects(loadSmartRunRewardsPackage({baseURL, fetcher: f.fetcher}), /byte mismatch|digest mismatch/);
    assert.ok(f.maximum <= 3); assert.ok(f.calls.length <= 8);
    assert.equal(new Set(f.calls).size, f.calls.length);
    const count = f.calls.length; await new Promise(resolve => setTimeout(resolve, 5));
    assert.equal(f.calls.length, count);
  }
  const f = fixture({response: (path, data) => new Response(data, {headers: {'content-length': String(3 * 1024 * 1024)}})});
  await assert.rejects(loadSmartRunRewardsPackage({baseURL, fetcher: f.fetcher}), /byte limit/);
  assert.deepEqual(f.calls, ['manifest.json']);
});

test('undeclared oversize streams are canceled at the byte boundary without another request', async () => {
  let canceled = false;
  const f = fixture({response: () => new Response(new ReadableStream({
    start(controller) { controller.enqueue(new Uint8Array(2 * 1024 * 1024 + 1)); },
    cancel() { canceled = true; },
  }))});
  await assert.rejects(loadSmartRunRewardsPackage({baseURL, fetcher: f.fetcher}), /byte limit/);
  assert.equal(canceled, true); assert.deepEqual(f.calls, ['manifest.json']);
});

test('an unavailable event definition is never mislabeled as an original empty event', () => {
  const copy = structuredClone(graph), event = copy.events.find(e => e.id === 3083728376);
  event.status = 'not-found';
  const result = compile({graph: copy}).programs.get(3083728376);
  assert.equal(result.status, 'unsupported-native-context'); assert.deepEqual(result.tracks, []);
});

test('redirected or failed responses do not trigger alternate or generic fallback requests', async () => {
  for (const response of [() => ({ok: true, redirected: true}), () => ({ok: true, url: 'https://other.invalid/api/status'}),
    () => ({ok: false, status: 404})]) {
    const f = fixture({response});
    await assert.rejects(loadSmartRunRewardsPackage({baseURL, fetcher: f.fetcher}), /request failed/);
    assert.deepEqual(f.calls, ['manifest.json']);
  }
});
