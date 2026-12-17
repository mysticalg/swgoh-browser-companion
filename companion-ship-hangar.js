import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {createHangarCache, createShipHangarView} from './ship-hangar/view.mjs';
import {projectShipHangarInput, shipHangarContentKey} from './ship-hangar-primary-feed.js';
import {APP_DISPLAY_LIGHTING} from './ship-hangar/materials.mjs';
import {createHmpShaderSupport, sha256} from './assets/ship-hangar-hmp-shader/adapter.mjs';
import {loadTieSilencerCapability, addTieSilencerToCatalogue, createTieSilencerResolver, acquireTieSilencer}
  from './assets/ship-hangar-tie-silencer/adapter.mjs';

const shipHangarSpaceFiles = import.meta.glob('./assets/ship-hangar-space/**/*', {eager: true, query: '?url', import: 'default'});

const TIE_CAPABILITY_SHA = '7f821225f798eb37a6cf96f7699d6083d82024f121faedce458ab0f985fc09af';
const HMP_SOURCE_SHA = '05dba0e2fc02b325a524249b0e78cf25fe21d09f8acabd4a5c5e740065c39ce1';
const HMP_EQUIVALENCE_SHA = 'd8c8d7794968c86b11bffa9466f6ca57c7490b4735717598e9528f5a596c9c78';
const HMP_CONTEXT = {coordinates: 'c3b8-source-Fz/raw-Unity-UV0', profile: 'original-HMP-authored-off', output: 'raw-Gamma-no-extra-encoding'};
const abortError = () => new DOMException('Hangar source admission cancelled', 'AbortError');
export const SHIP_HANGAR_PRIMARY_PACKAGES = Object.freeze(['assets/ship-hangar',
  'assets/ship-hangar-hmp-shader', 'assets/ship-hangar-tie-silencer', 'assets/ship-hangar-primary-definitions.json',
  'assets/ship-hangar-space']);

/** Additive dispatch around the immutable cache. Original 83 records/factories
 * are untouched. HMP owns only its two exact program profiles; TIE uses the
 * original cache with its hash-guarded new record and exact asset route. */
export async function createPrimaryHangarResources({catalogue, definitions, resolveAsset, fetcher = globalThis.fetch, cacheOptions = {}}) {
  async function pinnedBytes(file, expected) {
    const response = await fetcher(resolveAsset(file), {method: 'GET', credentials: 'omit', cache: 'force-cache'});
    if (!response.ok) throw Error('Original ship add-on unavailable');const bytes = await response.arrayBuffer();
    if (expected && await sha256(bytes) !== expected) throw Error('Original ship add-on content drift');return bytes;
  }
  const tie = await loadTieSilencerCapability({resolveAsset, expectedSha256: TIE_CAPABILITY_SHA, fetcher});
  const joined = addTieSilencerToCatalogue({catalogue, capability: tie, definitions});
  const route = createTieSilencerResolver({capability: tie,
    baseResolver: path => resolveAsset('assets/ship-hangar/' + path), addonResolver: resolveAsset});
  const textures = new Map(), entries = new Map();let hmp = null, destroyed = false, pending = 0;
  const [sourceBytes, equivalenceBytes] = await Promise.all([
    pinnedBytes('assets/ship-hangar-hmp-shader/source.json', HMP_SOURCE_SHA),
    pinnedBytes('assets/ship-hangar-hmp-shader/equivalence.json', HMP_EQUIVALENCE_SHA)]);
  async function acquireTexture(meta) {
    if (destroyed) throw Error('Hangar resources destroyed');
    let entry = textures.get(meta.pngSha256);
    if (!entry) {
      entry = {refs: 0, promise: null};textures.set(meta.pngSha256, entry);
      entry.promise = (async () => {
        const bytes = await pinnedBytes('assets/ship-hangar/' + meta.file, meta.pngSha256);
        const image = cacheOptions.decodeImage ? await cacheOptions.decodeImage(bytes, 0) : await createImageBitmap(new Blob([bytes]),
          {imageOrientation: 'flipY', premultiplyAlpha: 'none', colorSpaceConversion: 'none'});
        const texture = new THREE.Texture(image);texture.colorSpace = THREE.NoColorSpace;texture.flipY = false;
        texture.magFilter = meta.settings.m_FilterMode === 0 ? THREE.NearestFilter : THREE.LinearFilter;
        texture.minFilter = texture.magFilter;texture.generateMipmaps = false;
        const wrap = n => ({0: THREE.RepeatWrapping, 1: THREE.ClampToEdgeWrapping, 2: THREE.MirroredRepeatWrapping})[n] ?? THREE.ClampToEdgeWrapping;
        texture.wrapS = wrap(meta.settings.m_WrapU);texture.wrapT = wrap(meta.settings.m_WrapV);texture.needsUpdate = true;return texture;
      })();entry.promise.catch(() => textures.delete(meta.pngSha256));
    }
    entry.refs++;try {const texture = await entry.promise;let released = false;
      return {texture, pngSha256: meta.pngSha256, coordinateContract: 'Unity-UV/image-flipped-once', release() {if (!released) {released = true;entry.refs--;}}};
    } catch (error) {entry.refs--;throw error;}
  }
  try {
    hmp = await createHmpShaderSupport({THREE, sourceBytes, equivalenceBytes,
      expectedSourceSha256: HMP_SOURCE_SHA, expectedEquivalenceSha256: HMP_EQUIVALENCE_SHA,
      acquireTexture, displayLighting: cacheOptions.lighting || APP_DISPLAY_LIGHTING});
    const record = joined.models['unit.ship_hmp_droid_gunship_pre'];
    const token = await hmp.verifyModelBytes(await pinnedBytes('assets/ship-hangar/' + record.file, record.sha256));
    const capability = hmp.capability(token);
    const base = createHangarCache({...cacheOptions, THREE, resolveAsset: route, fetch: fetcher});
    const cache = {
      async acquire(next, options = {}) {
        if (destroyed) throw Error('Hangar resources destroyed');
        if (options.detail !== undefined && !['overview', 'original'].includes(options.detail)) throw Error('Unknown bounded ship detail policy');
        if (next.prefab === tie.model.prefab) return acquireTieSilencer({capability: tie, definitions, cache: base, signal: options.signal, detail: options.detail || 'overview'});
        if (next.prefab !== record.prefab) return base.acquire(next, options);
        if (['sha256', 'prefab', 'file', 'bundleSha256'].some(k => next[k] !== record[k])) throw Error('HMP original record substitution');
        if (options.signal?.aborted) throw abortError();
        const key = options.detail || 'overview';let entry = entries.get(key);
        if (!entry) {entry = {refs: 0, promise: null};entries.set(key, entry);pending++;
          entry.promise = hmp.createModel({token, sourceContext: HMP_CONTEXT}).finally(() => pending--);
          entry.promise.catch(() => entries.delete(key));}
        entry.refs++;try {const resource = await entry.promise;if (options.signal?.aborted) throw abortError();let released = false;
          return {object: resource.object.clone(true), omitted: [], release() {if (!released) {released = true;entry.refs--;}}};
        } catch (error) {entry.refs--;throw error;}
      },
      stats() {const s = base.stats();return {...s, entries: s.entries + entries.size, textures: s.textures + textures.size,
        leases: s.leases + [...entries.values()].reduce((n, e) => n + e.refs, 0), loads: s.loads + pending};},
      async destroy() {
        if (destroyed) return;
        if (pending || [...entries.values()].some(e => e.refs)) throw Error('Release HMP views and settle loads before destroying resources');
        await base.destroy();destroyed = true;
        for (const entry of entries.values()) (await entry.promise).dispose();await hmp.settled();hmp.dispose();
        for (const entry of textures.values()) {if (entry.refs) throw Error('HMP texture lease retained');const texture = await entry.promise;texture.dispose();texture.image?.close?.();}
        entries.clear();textures.clear();
      },
    };
    return {catalogue: joined, cache, capabilities: {hmp: capability}};
  } catch (error) {hmp?.dispose();await hmp?.settled();for (const entry of textures.values()) {(await entry.promise).dispose();}throw error;}
}

/** Primary-owned bridge around immutable original hull/room modules. Uses the
 * existing renderer/loop. Exhibition, camera and lighting are APP-authored. */
export function createCompanionShipHangar({renderer, canvas = renderer?.domElement,
  host = canvas?.parentElement, resolveAsset, fetch: fetcher = globalThis.fetch,
  onExit = () => {}, onState = () => {}, catalogue: injectedCatalogue,
  definitions: injectedDefinitions, createControls = (camera, element) => new OrbitControls(camera, element),
  cacheOptions = {}, layoutOptions = {}, document: doc = host?.ownerDocument} = {}) {
  if (!renderer || !canvas || !host || !doc || typeof resolveAsset !== 'function')
    throw TypeError('Existing renderer, canvas/host, document and private asset resolver required');
  const scene = new THREE.Scene();scene.background = new THREE.Color(0x070a10);
  const camera = new THREE.PerspectiveCamera(45, 1, .01, 5000);
  const panel = doc.createElement('section');panel.setAttribute('aria-label', 'Ship Hangar');
  Object.assign(panel.style, {position: 'absolute', left: '12px', bottom: '12px', maxWidth: 'min(720px,calc(100% - 24px))',
    padding: '10px', boxSizing: 'border-box', display: 'none', flexWrap: 'wrap', gap: '8px', alignItems: 'center', zIndex: '12',
    background: 'rgba(4,16,28,.92)', color: '#e9f9ff', border: '1px solid #518aa7', borderRadius: '5px', font: 'inherit'});
  const el = (tag, text) => {const n = doc.createElement(tag);if (text) n.textContent = text;panel.append(n);return n;};
  const title = el('strong', 'Ship Hangar'), summary = el('span', 'Preparing original ship exhibition…');
  const zone = el('select');zone.setAttribute('aria-label', 'Hangar exhibition zone');
  for (const [value, text] of [['hangar', 'Hangar bay'], ['outer-preview', 'Capital / overflow berths'], ['fleet', 'Entire fleet']]) {
    const option = doc.createElement('option');option.value = value;option.textContent = text;zone.append(option);
  }
  const ship = el('select');ship.setAttribute('aria-label', 'Inspect an owned ship');
  for (const select of [zone, ship]) Object.assign(select.style, {maxWidth: '100%', minWidth: '0'});
  const inspect = el('button', 'Inspect'), fit = el('button', 'Frame view'), exit = el('button', 'Back to Cantina');
  for (const button of [inspect, fit, exit]) button.type = 'button';
  const status = el('span');status.setAttribute('role', 'status');status.style.flexBasis = '100%';status.style.overflowWrap = 'anywhere';
  host.append(panel);
  let visible = false, disposed = false, privateMode = false, generation = 0, aborter = null,
    cache = null, spaceCache = null, view = null, catalogue = null, definitions = null, controls = null,
    spaceMeta = null, spaceLease = null, spacePromise = null, loadedKey = null, loadedProjection = null,
    initPromise = null, activeJob = Promise.resolve(), capabilities = {};
  let state = {state: 'idle', visible: false, uniqueShips: 0, ownerships: 0, displayed: 0};
  const auxiliaryJobs = new Set();
  const publish = patch => {state = {...state, ...patch, visible};onState({...state});};
  const setTarget = result => {if (result && controls) controls.target.fromArray(result.target);controls?.update();};
  function resize() {
    const rect = canvas.getBoundingClientRect(), width = rect.width || canvas.width, height = rect.height || canvas.height;
    if (width > 0 && height > 0 && camera.aspect !== width / height) {camera.aspect = width / height;camera.updateProjectionMatrix();}
  }
  function frame(options) {
    resize();const result = view?.frame(camera, options);
    if (result) {
      // APP exhibition overview stays above the floor inside the native bay,
      // rather than framing from behind its foreground gantry/architecture.
      if (!options?.definition && zone.value === 'hangar') {
        const box = new THREE.Box3(new THREE.Vector3().fromArray(result.min), new THREE.Vector3().fromArray(result.max));
        const size = box.getSize(new THREE.Vector3()), center = box.getCenter(new THREE.Vector3());
        const distance = Math.max(size.x / camera.aspect, size.z) * .5 / Math.tan(camera.fov * Math.PI / 360) * 1.15;
        camera.position.copy(center).add(new THREE.Vector3(0, Math.max(distance, size.y * 2 + 2), Math.max(size.z * .13, 1)));
        camera.lookAt(center);camera.updateProjectionMatrix();
      }
      setTarget(result);
    }
    else if (view) {
      const box = new THREE.Box3().setFromObject(view.root), sphere = box.getBoundingSphere(new THREE.Sphere());
      if (!box.isEmpty()) {camera.position.copy(sphere.center).add(new THREE.Vector3(1,.65,1).normalize().multiplyScalar(sphere.radius * 2.7));
        camera.far = sphere.radius * 15;camera.lookAt(sphere.center);camera.updateProjectionMatrix();setTarget({target: sphere.center.toArray()});}
    }
  }
  async function json(path) {
    const response = await fetcher(resolveAsset(path), {method: 'GET', credentials: 'omit', cache: 'force-cache'});
    if (!response.ok) throw Error('Hangar static metadata unavailable');return response.json();
  }
  async function ensureSpace(signal) {
    if (spaceLease) return;
    if (!spacePromise) spacePromise = (async () => {
      const sourceUrl = shipHangarSpaceFiles['./assets/ship-hangar-space/source.json'];
      if (!sourceUrl) throw Error('Native space environment package unavailable');
      if (!spaceMeta) {const response = await fetcher(sourceUrl, {method: 'GET', credentials: 'omit', cache: 'force-cache'});
        if (!response.ok) throw Error('Native space environment metadata unavailable');spaceMeta = await response.json();}
      const lease = await spaceCache.acquire(spaceMeta, {signal, detail: 'original'});
      if (disposed || signal?.aborted) {lease.release();throw abortError();}
      spaceLease = lease;scene.add(lease.object);updateSpaceVisibility();
    })().finally(() => {spacePromise = null;});
    await spacePromise;
  }
  function updateSpaceVisibility() {if (spaceLease) spaceLease.object.visible = visible && !privateMode && zone.value !== 'hangar';}
  function init() {
    if (!initPromise) initPromise = (async () => {
      [catalogue, definitions] = await Promise.all([injectedCatalogue || json('assets/ship-hangar/catalogue.json'),
        injectedDefinitions || json('assets/ship-hangar-primary-definitions.json')]);
      if (disposed) return;
      const resources = await createPrimaryHangarResources({catalogue, definitions, resolveAsset, fetcher, cacheOptions});
      catalogue = resources.catalogue;cache = resources.cache;
      const spaceResolver = path => shipHangarSpaceFiles['./assets/' + path] || resolveAsset(path);
      spaceCache = createHangarCache({THREE, resolveAsset: spaceResolver, fetch: fetcher, decodeImage: cacheOptions.decodeImage,
        overviewTextureSize: cacheOptions.overviewTextureSize, lighting: cacheOptions.lighting});
      capabilities = resources.capabilities;
      if (disposed) {await cache.destroy();return;}
      view = createShipHangarView({THREE, catalogue, cache, parent: scene, layoutOptions,
        onStatus: value => {if (!disposed) publish(value);}});
      view.root.visible = visible && !privateMode;
      controls = createControls(camera, canvas);controls.enableDamping = false;controls.enabled = visible && !privateMode;
      controls.minDistance = .1;controls.maxDistance = 10000;
    })().catch(error => {initPromise = null;throw error;});
    return initPromise;
  }
  function populate(projection) {
    ship.replaceChildren();
    for (const row of projection.ships) {const option = doc.createElement('option');option.value = row.definition;
      option.textContent = `${row.name}${row.owners.length > 1 ? ' · ' + row.owners.length + ' owners' : ''}${row.available ? '' : ' · unavailable'}`;
      option.disabled = !row.available;ship.append(option);}
    const available = projection.ships.filter(row => row.available).length;
    summary.textContent = `${projection.uniqueShips} unique ships · ${projection.ownerships} ownerships · ${available} models`;
    inspect.disabled = !available;
    const unavailable = projection.ships.filter(row => !row.available);
    status.textContent = unavailable.length ? `${unavailable.length} owned models unavailable: ${unavailable.map(s => s.name + ' (' + s.reason + ')').join('; ')}`
      : 'Original Imperial architecture · Fleet view uses the native space-combat environment · native hull scale 1';
  }
  function activate() {
    if (disposed) throw Error('Ship Hangar destroyed');
    visible = true;panel.style.display = 'flex';doc.addEventListener('keydown', escape);
    if (view) view.root.visible = !privateMode;if (controls) controls.enabled = !privateMode;updateSpaceVisibility();publish({});
  }
  async function show(input, {active: makeActive = true} = {}) {
    if (disposed) throw Error('Ship Hangar destroyed');
    if (makeActive) activate();
    if (privateMode) {publish({state: 'private'});return;}
    // A ready native TIE lease remains tied to its load signal. Abort pending
    // work only; a warm hide/re-show retains that lease until view.release().
    const token = ++generation;if (state.state === 'loading') aborter?.abort();aborter = new AbortController();const signal = aborter.signal;
    const work = (async () => {
      await init();if (disposed || signal.aborted || token !== generation) return;
      if (zone.value !== 'hangar') await ensureSpace(signal);
      view.root.visible = visible;controls.enabled = visible;resize();
      const projection = projectShipHangarInput(input, {catalogue, definitions, capabilities});
      if (!projection.ready) {
        view.cancel();loadedKey = null;loadedProjection = null;ship.replaceChildren();summary.textContent = 'Confirmed fleet unavailable';
        status.textContent = projection.reason;publish({state: 'unavailable', reason: projection.reason, uniqueShips: 0, ownerships: 0, displayed: 0});return;
      }
      const key = shipHangarContentKey(projection);populate(projection);
      if (key === loadedKey) {loadedProjection = projection;view.setZone(zone.value);publish({state: 'ready', reused: true});return;}
      publish({state: 'loading', reason: null, uniqueShips: projection.uniqueShips, ownerships: projection.ownerships, reused: false});
      await view.setProjection(projection, {signal});
      if (disposed || signal.aborted || token !== generation) return;
      loadedKey = key;loadedProjection = projection;view.setZone(zone.value);frame();
      const placements = view.layout?.placements || [];
      publish({state: 'ready', displayed: placements.length, zones: {hangar: placements.filter(p => p.zone === 'hangar').length,
        outerPreview: placements.filter(p => p.zone === 'outer-preview').length}});
    })().catch(error => {
      if (!disposed && token === generation && error.name !== 'AbortError') {
        loadedKey = null;status.textContent = error.message;publish({state: 'error', reason: error.message});throw error;
      }
    });activeJob = work;return work;
  }
  function hide() {
    if (disposed) return;visible = false;generation++;if (state.state === 'loading') aborter?.abort();panel.style.display = 'none';
    doc.removeEventListener('keydown', escape);if (controls) controls.enabled = false;
    if (state.state === 'loading') {view?.cancel();loadedKey = null;loadedProjection = null;}
    if (view) view.root.visible = false;updateSpaceVisibility();publish({state: 'hidden'});
  }
  function escape(event) {if (visible && event.key === 'Escape') {event.preventDefault();onExit();}}
  const zoneChange = () => {if (!visible || !view) return;const token = generation;
    const job = (async () => {if (zone.value !== 'hangar') await ensureSpace(aborter?.signal);if (token !== generation || disposed) return;
      view.setZone(zone.value);updateSpaceVisibility();frame();})();activeJob = job;return job;};
  const inspectShip = async () => {
    if (!visible || !view || !ship.value) return;
    const token = generation;inspect.disabled = true;loadedKey = null;
    try {await view.inspect(ship.value, {signal: aborter.signal});if (!visible || token !== generation) return;
      const place = view.layout.placements.find(p => p.definition === ship.value);zone.value = place.zone;frame({definition: ship.value});
    } catch (error) {if (visible && token === generation && error.name !== 'AbortError') status.textContent = error.message;}
    finally {if (visible) inspect.disabled = false;}
  };
  const inspectClick = () => {const job = inspectShip();auxiliaryJobs.add(job);job.finally(() => auxiliaryJobs.delete(job));};
  zone.addEventListener('change', zoneChange);inspect.addEventListener('click', inspectClick);fit.addEventListener('click', () => frame());exit.addEventListener('click', onExit);
  return {show, activate, hide, update() {if (visible && !privateMode && !disposed) {resize();controls?.update();}},
    resetCamera() {if (view) {view.setZone(zone.value);frame();}},
    getScene: () => scene, getCamera: () => camera, getState: () => ({...state, cache: cache?.stats(), privacy: privateMode}),
    whenSettled: async () => {await Promise.allSettled([activeJob, ...auxiliaryJobs]);await view?.settled();},
    setPrivacy(value) {privateMode = !!value;generation++;aborter?.abort();view?.setPrivacy(privateMode);
      loadedKey = null;loadedProjection = null;updateSpaceVisibility();if (controls) controls.enabled = visible && !privateMode;
      panel.style.display = visible ? 'flex' : 'none';if (privateMode) {ship.replaceChildren();summary.textContent = 'Fleet hidden';status.textContent = '';publish({state: 'private', layout: null, uniqueShips: 0, ownerships: 0, displayed: 0});}},
    getProjection: () => loadedProjection,
    async destroy() {if (disposed) return;hide();disposed = true;await Promise.allSettled([activeJob, initPromise, ...auxiliaryJobs]);
      view?.dispose();await view?.settled();controls?.dispose();spaceLease?.release();spaceLease = null;
      await Promise.allSettled([spaceCache?.destroy(), cache?.destroy()]);panel.remove();scene.clear();},
  };
}
