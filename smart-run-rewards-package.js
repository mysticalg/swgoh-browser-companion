import {compileSmartRunNativePresentation} from './smart-run-native-presentation.js';

const NAMESPACE = 'assets/smart-run-native-rewards/';
const JSON_LIMIT = 2 * 1024 * 1024, TOTAL_LIMIT = 6 * 1024 * 1024;
const FILES = {
  rewardsLayout: 'layout/rewards.json', victoryLayout: 'layout/victory.json',
  currencyLayout: 'layout/currencyCell.json', rewardsAnimation: 'animation/rewards.json',
  victoryAnimation: 'animation/victory.json', rewardsPrefab: 'prefabs/rewards.json',
  graph: 'audio/graph.json',
};
const finite = value => typeof value === 'number' && Number.isFinite(value);
const fields = (object, name) => (object?.fields || []).filter(f => f.name === name);
function numberField(object, name, fallback) {
  const rows = fields(object, name);
  if (!rows.length && fallback !== undefined) return fallback;
  if (rows.length !== 1 || rows[0].value === '' || !Number.isFinite(Number(rows[0].value))) {
    throw Error(`Unsupported native field ${object?.id}:${name}`);
  }
  return Number(rows[0].value);
}
function packageBase(value) {
  const anchor = globalThis.document?.baseURI || new URL('./', import.meta.url).href;
  const url = new URL(value ?? NAMESPACE, anchor);
  if (!['http:', 'https:', 'file:'].includes(url.protocol) || url.username || url.password
      || url.search || url.hash || !url.pathname.endsWith('/' + NAMESPACE)) {
    throw Error('Native rewards base must name the static asset namespace');
  }
  return url.href;
}
function assetURL(path, base) {
  // No URL interpretation before validating: reject encoded traversal, API paths,
  // queries, protocols and backslashes, even if URL normalization would hide them.
  if (typeof path !== 'string' || !/^[A-Za-z0-9_-]+(?:\/[A-Za-z0-9_.-]+)+$/.test(path)
      || path.split('/').some(p => p === '.' || p === '..')) throw Error('Unsafe native asset path');
  const url = new URL(path, base);
  if (!url.href.startsWith(base)) throw Error('Native asset escaped namespace');
  return url.href;
}
function seal(manifest, path) {
  const rows = manifest.outputs?.filter(o => o.path === path);
  if (rows?.length !== 1 || !Number.isSafeInteger(rows[0].bytes) || rows[0].bytes <= 0
      || !/^[a-f0-9]{64}$/.test(rows[0].sha256)) throw Error(`Missing native payload seal: ${path}`);
  return rows[0];
}
async function responseBytes(response, limit) {
  const length = response.headers?.get?.('content-length');
  if (length !== null && length !== undefined && (!/^\d+$/.test(length) || Number(length) > limit)) {
    throw Error('Native JSON byte limit exceeded');
  }
  if (!response.body?.getReader) {
    const bytes = new Uint8Array(await response.arrayBuffer());
    if (bytes.byteLength > limit) throw Error('Native JSON byte limit exceeded');
    return bytes;
  }
  const reader = response.body.getReader(), chunks = []; let size = 0;
  try {
    for (;;) {
      const {value, done} = await reader.read(); if (done) break;
      size += value.byteLength;
      if (size > limit) { await reader.cancel(); throw Error('Native JSON byte limit exceeded'); }
      chunks.push(value);
    }
  } finally { reader.releaseLock(); }
  const bytes = new Uint8Array(size); let at = 0;
  for (const chunk of chunks) { bytes.set(chunk, at); at += chunk.byteLength; }
  return bytes;
}

/** Eight bounded JSON GETs, at most three concurrent. No images, WAVs, game API,
 * polling, audio context, build output or persistent global cache is touched.
 * The seven manifest-listed inputs are checked by byte length AND SHA-256.
 */
export async function loadSmartRunRewardsPackage({baseURL, fetcher = globalThis.fetch} = {}) {
  const base = packageBase(baseURL);
  if (typeof fetcher !== 'function') throw Error('Native asset fetcher required');
  let consumed = 0;
  async function read(path, expected) {
    if (expected?.bytes > JSON_LIMIT) throw Error('Native JSON byte limit exceeded');
    const url = path === 'manifest.json' ? new URL(path, base).href : assetURL(path, base);
    const response = await fetcher(url, {method: 'GET', credentials: 'omit', redirect: 'error'});
    if (!response?.ok || response.redirected || response.url && response.url !== url) {
      throw Error(`Native asset request failed: ${path}`);
    }
    const bytes = await responseBytes(response, expected?.bytes ?? JSON_LIMIT);
    consumed += bytes.byteLength;
    if (consumed > TOTAL_LIMIT) throw Error('Native package byte limit exceeded');
    if (expected) {
      if (bytes.byteLength !== expected.bytes) throw Error(`Native byte mismatch: ${path}`);
      const digest = await globalThis.crypto.subtle.digest('SHA-256', bytes);
      const hex = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, '0')).join('');
      if (hex !== expected.sha256) throw Error(`Native digest mismatch: ${path}`);
    }
    return JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(bytes));
  }
  const manifest = await read('manifest.json');
  if (manifest.schema !== 'smart-run-native-rewards/1') throw Error('Unsupported native rewards package');
  const bindings = [
    ['rewards', 'layout', FILES.rewardsLayout], ['victory', 'layout', FILES.victoryLayout],
    ['currencyCell', 'layout', FILES.currencyLayout], ['rewards', 'animation', FILES.rewardsAnimation],
    ['victory', 'animation', FILES.victoryAnimation], ['rewards', 'prefab', FILES.rewardsPrefab],
  ];
  if (bindings.some(([screen, key, path]) => manifest.screens?.[screen]?.[key] !== path)
      || manifest.audio?.graph !== FILES.graph) throw Error('Unsupported native package file bindings');
  for (const sprite of manifest.sprites || []) {
    if (!sprite.path?.startsWith('sprites/')) throw Error('Unsafe native sprite path');
    assetURL(sprite.path, base);
  }
  // The only intentional sibling references are the two original shared fonts.
  for (const font of manifest.fonts || []) {
    if (!['../quest-toast-native/fonts/TradeGothicLTCom-BdCn20.ttf',
      '../quest-toast-native/fonts/FuturaCom-Bold.ttf'].includes(font.path)) throw Error('Unsafe native font path');
  }
  const entries = Object.entries(FILES), inputs = {manifest};
  const expected = entries.map(([, path]) => seal(manifest, path));
  if (expected.reduce((sum, item) => sum + item.bytes, consumed) > TOTAL_LIMIT) throw Error('Native package byte limit exceeded');
  let next = 0, failed = false;
  // Drain the bounded pool before rejecting; a failure never launches later work.
  const results = await Promise.allSettled(Array.from({length: 3}, async () => {
    while (!failed && next < entries.length) {
      const index = next++, [key, path] = entries[index];
      try { inputs[key] = await read(path, expected[index]); }
      catch (error) { failed = true; throw error; }
    }
  }));
  const failure = results.find(r => r.status === 'rejected'); if (failure) throw failure.reason;
  const presentation = compileSmartRunNativePresentation(inputs);
  return {presentation, baseURL: base,
    ...compileSmartRunRewardsSourceAudio({manifest, graph: inputs.graph, presentation, baseURL: base})};
}

// WWiser flattens base, ranged and state property blocks into one object.
// Only the FIRST cProps block is the unconditional authoring default.
function baseProperties(object) {
  const blocks = fields(object, 'cProps');
  if (!blocks.length) throw Error(`Native property block unavailable: ${object.id}`);
  const count = Number(blocks[0].value), end = Number(blocks[1]?.offset ?? Infinity);
  const props = (object.properties || []).filter(p => p.propertyOffset > Number(blocks[0].offset) && p.propertyOffset < end);
  if (!Number.isSafeInteger(count) || count !== props.length || props.some(p => !finite(p.value))) {
    throw Error(`Unsupported native property block: ${object.id}`);
  }
  return props;
}
const property = (properties, name) => properties.find(p => p.name === name)?.value ?? 0;
function points(fieldsList) {
  const result = [];
  for (let i = 0; i < fieldsList.length; i++) if (fieldsList[i].name === 'From') {
    const [time, value, interp] = fieldsList.slice(i, i + 3);
    if (value?.name !== 'To' || interp?.name !== 'Interp') throw Error('Unsupported native point layout');
    const row = {time: Number(time.value), value: Number(value.value), sourceInterp: Number(interp.value),
      sourceInterpName: interp.valuefmt?.match(/\[([^\]]+)\]/)?.[1]};
    if (![row.time, row.value, row.sourceInterp].every(Number.isFinite)
        || result.length && row.time <= result.at(-1).time) throw Error('Unsupported native points');
    result.push(row);
  }
  return result;
}
function defaultRTPC(object, graph) {
  const count = numberField(object, 'uNumCurves', 0);
  if (!count) return {gainDb: 0, curves: []};
  if (count !== 1 || numberField(object, 'ParamID') !== 5 || numberField(object, 'eScaling') !== 2) {
    throw Error(`Unsupported native RTPC: ${object.id}`);
  }
  const id = numberField(object, 'RTPCID'), definition = graph.rtpcDefaults?.[id];
  const value = Number(definition?.fValue?.value);
  if (!finite(value) || Number(definition.eBindToBuiltInParam?.value) !== 0) throw Error('Native RTPC default unavailable');
  const curve = points(object.fields), exact = curve.find(p => p.time === value);
  let gainDb = exact?.value;
  if (gainDb === undefined) {
    const right = curve.findIndex(p => p.time > value);
    if (right <= 0) throw Error('Unproven native RTPC default interpolation');
    const a = curve[right - 1], b = curve[right];
    if (a.sourceInterp === 4) gainDb = a.value + (b.value - a.value) * (value - a.time) / (b.time - a.time);
    else if (a.sourceInterp === 9) gainDb = a.value;
    else throw Error('Unproven native RTPC default interpolation');
  }
  return {gainDb, curves: [{id, defaultValue: value, gainDb, points: curve}]};
}

/** Pure compiler for the sealed graph. Programs contain audible Play actions
 * only; states/stops/FX are retained as facts, never flattened into extra sounds.
 * successMusic is an EXPLICIT parent-selected FINAL_VICTORY default segment,
 * independent of the empty victory display event and the unknown random branch.
 */
export function compileSmartRunRewardsSourceAudio({manifest, graph, presentation, baseURL}) {
  const base = packageBase(baseURL);
  if (graph?.schema !== 'smart-run-native-rewards-audio/1' || !Array.isArray(graph.objects)
      || !Array.isArray(graph.events) || !Array.isArray(graph.decodedMedia)) throw Error('Unsupported native audio graph');
  const index = new Map(graph.objects.map(o => [o.id, o]));
  if (index.size !== graph.objects.length) throw Error('Ambiguous native audio object IDs');
  if (new Set(graph.events.map(e => e.id)).size !== graph.events.length
      || graph.events.some(e => !Number.isSafeInteger(e.id) || e.id <= 0)) throw Error('Ambiguous native event IDs');
  const mediaIndex = new Map(graph.decodedMedia.map(m => [m.id, m]));
  if (mediaIndex.size !== graph.decodedMedia.length) throw Error('Ambiguous native media IDs');
  const limitations = [...(graph.limits || []),
    'Bounded source-derived default playback; no Wwise mixer/FX/HDR/limiter/state/voice arbitration or active-bank bit parity.',
    'Bus RTPCs use original unbound authoring defaults, independently of parent Music/Effects/master controls.'];
  function node(id) { const object = index.get(id); if (!object) throw Error(`Missing native object: ${id}`); return object; }
  function ancestry(id, bus = false) {
    const list = [], seen = new Set();
    while (id) {
      if (seen.has(id) || list.length >= 32) throw Error('Cyclic or excessive native audio routing');
      seen.add(id); const object = node(id);
      if (bus && object.type !== 'CAkBus') throw Error('Unsupported native bus route');
      list.push(object); id = numberField(object, bus ? 'OverrideBusId' : 'DirectParentID', 0);
    }
    return list;
  }
  function routing(id) {
    const objects = ancestry(id), busID = objects.map(o => numberField(o, 'OverrideBusId', 0)).find(Boolean);
    if (!busID) throw Error('Native output bus unavailable');
    const buses = ancestry(busID, true), records = [];
    let db = 0, pitch = 0;
    for (const object of [...objects, ...buses]) {
      const properties = baseProperties(object), rtpc = defaultRTPC(object, graph);
      if (fields(object, 'cProps')[1]?.value !== '0' && fields(object, 'cProps')[1]) {
        throw Error(`Native randomized properties unsupported: ${object.id}`);
      }
      db += property(properties, 'Volume') + property(properties, 'BusVolume') + property(properties, 'MakeUpGain') + rtpc.gainDb;
      pitch += property(properties, 'Pitch');
      records.push({id: object.id, type: object.type, sha256: object.nativePayloadSha256,
        parentId: numberField(object, 'DirectParentID', 0), busId: numberField(object, 'OverrideBusId', 0),
        baseProperties: properties, statePropertiesApplied: false, rtpcDefaults: rtpc.curves,
        effectIds: fields(object, 'fxID').map(f => Number(f.value)),
        stateGroupCount: numberField(object, 'ulNumStateGroups', 0),
        hdr: numberField(object, 'bIsHdrBus', 0) === 1,
        maxInstances: numberField(object, 'u16MaxNumInstance', 0)});
    }
    const gain = 10 ** (db / 20), rate = 2 ** (pitch / 1200);
    if (!finite(gain) || gain > 16 || !finite(rate) || rate <= 0 || rate > 4) throw Error('Unsupported native gain/pitch range');
    return {gain, rate, source: {gainDb: db, pitchCents: pitch, outputBusId: busID, routing: records}};
  }
  function media(id) {
    const row = mediaIndex.get(id);
    if (!row || graph.missingMedia?.includes(id)) {
      const error = Error(`Missing decoded native media: ${id}`); error.missingMedia = [id]; throw error;
    }
    if (row.wav !== `audio/${id}.wav` || !finite(row.duration) || row.duration <= 0 || row.duration > 60) {
      throw Error('Unsupported native media descriptor');
    }
    if (seal(manifest, row.wav).sha256 !== row.wavSha256) throw Error('Native media seal disagreement');
    return {...row, url: assetURL(row.wav, base)};
  }
  function sound(action) {
    const object = node(action.target);
    if (object.type !== 'CAkSound') throw Error(`Unsupported native sound type: ${object.type}`);
    const properties = baseProperties(object);
    if (['LPF', 'HPF', 'Loop'].some(p => property(properties, p) !== 0)) throw Error('Unsupported native filtering/loop');
    if ((action.properties || []).some(p => p.name !== 'DelayTime' || !finite(p.value))) throw Error('Unsupported native Play action properties');
    const start = property(action.properties || [], 'DelayTime') / 1000;
    if (start < 0 || start > 60) throw Error('Unsupported native Play delay');
    const id = numberField(object, 'sourceID'), decoded = media(id), route = routing(object.id);
    return {url: decoded.url, bus: 'effects', start, gain: route.gain, rate: route.rate,
      offset: 0, duration: decoded.duration, source: {...route.source, actionId: action.id,
        objectId: object.id, mediaId: id, wavSha256: decoded.wavSha256}};
  }
  const programs = new Map();
  for (const event of graph.events) {
    let program;
    try {
      if (!Array.isArray(event.actions)) throw Error('Native event actions unavailable');
      if (!['empty-native-event', 'native-graph-resolved'].includes(event.status)
          || (event.status === 'empty-native-event') !== (event.actions.length === 0)) {
        throw Error('Native event definition unavailable or inconsistent');
      }
      if (event.actions.some(a => !['CAkActionPlay', 'CAkActionSetState'].includes(a.type))) {
        throw Error('Native event needs runtime state/stop/transition context');
      }
      const tracks = event.actions.filter(a => a.type === 'CAkActionPlay').map(sound);
      program = {tracks, status: event.actions.length ? 'source-derived-default-playback' : 'empty-native-event'};
    } catch (error) { program = {tracks: [], status: error.missingMedia ? 'missing-media' : 'unsupported-native-context',
      reason: error.message, missingMedia: error.missingMedia || []}; }
    programs.set(event.id, {...program, sourceEventId: event.id, sourceEventName: event.name,
      actions: event.actions?.map(a => ({id: a.id, type: a.type, target: a.target, properties: a.properties})), limitations});
  }
  const continueKey = presentation?.buttonState?._audioEventKey;
  const continueEventId = graph.events.find(e => e.name === continueKey)?.id;
  if (continueKey !== 'PLAY_UI_BATTLEVICTORY_CONTINUECLICKED' || continueEventId !== manifest.audio?.continueDefaultEvent) {
    throw Error('Exact native Continue override unavailable');
  }
  let successMusic, successMusicDiagnostic;
  try {
    const branch = graph.music?.finalVictoryState;
    if (!branch) throw Error('Native FINAL_VICTORY default unavailable');
    const segment = node(branch.defaultSegment), track = node(branch.track);
    if (segment.type !== 'CAkMusicSegment' || track.type !== 'CAkMusicTrack'
        || numberField(track, 'DirectParentID') !== segment.id
        || !fields(segment, 'ulChildID').some(f => Number(f.value) === track.id)
        || numberField(track, 'numPlaylistItem') !== 1 || numberField(track, 'numSubTrack') !== 1
        || numberField(track, 'numSources') !== 1 || numberField(track, 'eTrackType') !== 0
        || fields(track, 'sourceID').some(f => Number(f.value) !== branch.media)
        || numberField(track, 'eventID') !== 0) throw Error('Unsupported native FINAL_VICTORY track');
    const start = numberField(track, 'fPlayAt') / 1000, offset = numberField(track, 'fBeginTrimOffset') / 1000,
      endTrim = numberField(track, 'fEndTrimOffset') / 1000, duration = numberField(track, 'fSrcDuration') / 1000;
    // This bounded adapter implements the proven whole-source clip, not an
    // invented entry-cue seek or a generalized Wwise music scheduling engine.
    if (start !== 0 || offset !== 0 || endTrim !== 0 || !finite(duration) || duration <= 0 || duration > 60
        || Math.abs(numberField(segment, 'fDuration') / 1000 - duration) > 1e-5) throw Error('Unsupported native music trim');
    const decoded = media(branch.media), route = routing(track.id);
    if (Math.abs(decoded.duration - duration) > 1e-5 || route.rate !== 1) throw Error('Native music duration/rate disagreement');
    const autoCount = numberField(track, 'numClipAutomationItem'), auto = [];
    if (autoCount !== 1 || numberField(track, 'uClipIndex') !== 0 || numberField(track, 'eAutoType') !== 4) {
      throw Error('Unsupported native music automation');
    }
    const begin = track.fields.findIndex(f => f.name === 'uClipIndex'), end = track.fields.findIndex((f, i) => i > begin && f.name === 'bIsOverrideParentFX');
    if (end < 0) throw Error('Native automation boundary unavailable');
    const automationPoints = points(track.fields.slice(begin, end));
    if (automationPoints.length !== numberField(track, 'uNumPoints') || !automationPoints.length
        || automationPoints.some(p => p.time < 0 || p.time > duration + 1e-5 || p.value < 0 || p.value > 1
          || ![7, 9].includes(p.sourceInterp))) throw Error('Unsupported native fade points');
    auto.push({type: 'gain', sourceType: 'FadeOut', timeBasis: 'source-seconds', points: automationPoints});
    successMusic = {status: 'source-derived-default-playback',
      selection: 'explicit-parent-smart-success-final-victory-default', sourceEventId: null,
      stateGroupId: branch.group, stateValueId: branch.value, segmentId: segment.id, trackId: track.id,
      tracks: [{url: decoded.url, bus: 'music', start, gain: route.gain, rate: 1, offset, duration, automation: auto,
        source: {...route.source, mediaId: branch.media, wavSha256: decoded.wavSha256,
          clipPlayAtMs: start * 1000, beginTrimMs: offset * 1000, endTrimMs: endTrim * 1000,
          segmentDurationMs: numberField(segment, 'fDuration'),
          markerFields: segment.fields.filter(f => ['id', 'fPosition', 'pMarkerName'].includes(f.name))}}],
      limitations: [...limitations, graph.music.branchQualification, graph.music.nativeRandomState]};
  } catch (error) { successMusicDiagnostic = {status: error.missingMedia ? 'missing-media' : 'unsupported-native-context',
    reason: error.message, missingMedia: error.missingMedia || []}; }
  return {programs, continueEventId, successMusic, successMusicDiagnostic, audioLimitations: limitations};
}
