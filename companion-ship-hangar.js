import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {createHangarCache, createShipHangarView} from './ship-hangar/view.mjs';
import {projectShipHangarInput, shipHangarContentKey} from './ship-hangar-primary-feed.js';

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
    padding: '10px', display: 'none', flexWrap: 'wrap', gap: '8px', alignItems: 'center', zIndex: '12',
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
    cache = null, view = null, catalogue = null, definitions = null, controls = null,
    loadedKey = null, loadedProjection = null, initPromise = null, activeJob = Promise.resolve();
  let state = {state: 'idle', visible: false, uniqueShips: 0, ownerships: 0, displayed: 0};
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
  function init() {
    if (!initPromise) initPromise = (async () => {
      [catalogue, definitions] = await Promise.all([injectedCatalogue || json('assets/ship-hangar/catalogue.json'),
        injectedDefinitions || json('assets/ship-hangar-primary-definitions.json')]);
      if (disposed) return;
      cache = createHangarCache({...cacheOptions, THREE, resolveAsset: path => resolveAsset('assets/ship-hangar/' + path), fetch: fetcher});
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
      : 'Original Imperial architecture · APP exhibition layout/light inputs · native hull scale 1';
  }
  async function show(input) {
    if (disposed) throw Error('Ship Hangar destroyed');
    visible = true;panel.style.display = 'flex';doc.addEventListener('keydown', escape);
    if (privateMode) {publish({state: 'private'});return;}
    const token = ++generation;aborter?.abort();aborter = new AbortController();const signal = aborter.signal;
    const work = (async () => {
      await init();if (disposed || signal.aborted || token !== generation) return;
      view.root.visible = true;controls.enabled = true;resize();
      const projection = projectShipHangarInput(input, {catalogue, definitions});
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
    if (disposed) return;visible = false;generation++;aborter?.abort();panel.style.display = 'none';
    doc.removeEventListener('keydown', escape);if (controls) controls.enabled = false;
    if (state.state === 'loading') {view?.cancel();loadedKey = null;loadedProjection = null;}
    if (view) view.root.visible = false;publish({state: 'hidden'});
  }
  function escape(event) {if (visible && event.key === 'Escape') {event.preventDefault();onExit();}}
  const zoneChange = () => {if (visible && view) {view.setZone(zone.value);frame();}};
  const inspectShip = async () => {
    if (!visible || !view || !ship.value) return;
    const token = generation;inspect.disabled = true;loadedKey = null;
    try {await view.inspect(ship.value, {signal: aborter.signal});if (!visible || token !== generation) return;
      const place = view.layout.placements.find(p => p.definition === ship.value);zone.value = place.zone;frame({definition: ship.value});
    } catch (error) {if (visible && token === generation && error.name !== 'AbortError') status.textContent = error.message;}
    finally {if (visible) inspect.disabled = false;}
  };
  zone.addEventListener('change', zoneChange);inspect.addEventListener('click', inspectShip);fit.addEventListener('click', () => frame());exit.addEventListener('click', onExit);
  return {show, hide, update() {if (visible && !privateMode && !disposed) {resize();controls?.update();}},
    getScene: () => scene, getCamera: () => camera, getState: () => ({...state, cache: cache?.stats(), privacy: privateMode}),
    whenSettled: async () => {await Promise.allSettled([activeJob]);await view?.settled();},
    setPrivacy(value) {privateMode = !!value;generation++;aborter?.abort();view?.setPrivacy(privateMode);
      loadedKey = null;loadedProjection = null;if (controls) controls.enabled = visible && !privateMode;
      panel.style.display = visible ? 'flex' : 'none';if (privateMode) {ship.replaceChildren();summary.textContent = 'Fleet hidden';status.textContent = '';publish({state: 'private', layout: null, uniqueShips: 0, ownerships: 0, displayed: 0});}},
    getProjection: () => loadedProjection,
    async destroy() {if (disposed) return;hide();disposed = true;await Promise.allSettled([activeJob, initPromise]);
      view?.dispose();await view?.settled();controls?.dispose();await cache?.destroy();panel.remove();scene.clear();},
  };
}
