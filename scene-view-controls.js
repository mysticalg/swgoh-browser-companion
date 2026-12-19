export const SCENE_VIEW_KEY = 'swgoh-scene-view-v1';
export const CANTINA_VARIANT_KEY = 'swgoh-cantina-variant-v1';
export const SCENE_VIEWS = Object.freeze(['cantina', 'roster-room', 'ship-hangar']);
const views = SCENE_VIEWS, variants = ['modern', 'classic'];
const names = {'cantina': 'Cantina', 'roster-room': 'Roster Room', 'ship-hangar': 'Ship Hangar', modern: 'Modern', classic: 'Classic'};
const copy = value => JSON.parse(JSON.stringify(value));
const valid = (value, choices) => typeof value === 'string' && choices.includes(value);
const message = value => typeof value === 'string' && value.length <= 180 && !/[\x00-\x1f\x7f]/.test(value) ? value : '';
function browserStorage() {try {return globalThis.localStorage ?? null;} catch {return null;}}
function capability(value) {
  const state = typeof value === 'string' ? value : value?.state;
  if (!['ready', 'loading', 'unavailable'].includes(state)) throw TypeError('Explicit scene capability required');
  return {state, reason: typeof value === 'object' ? message(value.reason) : ''};
}

/** Pure state/persistence adapter. activate must actually switch the owner's
 * renderer, honor signal/generation, and acknowledge the exact visible target.
 * This module never constructs a scene, polls status, or requests an account.
 */
export function createSceneViewController({activate, storage = browserStorage(), savePreference,
  initial = {view: 'cantina', variant: 'classic'}, capabilities = {}, onChange = () => {}} = {}) {
  if (typeof activate !== 'function' || !valid(initial.view, views) || !valid(initial.variant, variants)
      || savePreference !== undefined && typeof savePreference !== 'function') throw TypeError('Actual scene activation callback and confirmed initial selection required');
  const caps = {views: {'cantina': capability('ready'), 'roster-room': capability('unavailable'), 'ship-hangar': capability('unavailable')},
    variants: {modern: capability('unavailable'), classic: capability('ready')}};
  function mergeCaps(update) {
    if (!update || typeof update !== 'object' || Array.isArray(update) || Object.keys(update).some(key => !['views', 'variants'].includes(key))) throw TypeError('Scene/room capability map required');
    const changes = [];
    for (const [kind, choices] of [['views', views], ['variants', variants]]) {
      if (!(kind in update)) continue;
      const values = update[kind];
      if (!values || typeof values !== 'object' || Array.isArray(values) || Object.keys(values).some(key => !choices.includes(key))) throw TypeError('Unknown scene/room capability');
      for (const [key, value] of Object.entries(values)) changes.push([kind, key, capability(value)]);
    }
    for (const [kind, key, value] of changes) caps[kind][key] = value;
  }
  mergeCaps(capabilities);
  let localAvailable = Boolean(storage && typeof storage.getItem === 'function' && typeof storage.setItem === 'function');
  function read(key, choices) {
    try {const value = storage?.getItem(key);return valid(value, choices) ? value : null;}
    catch {localAvailable = false;return null;}
  }
  let preferredView = read(SCENE_VIEW_KEY, views), preferredVariant = read(CANTINA_VARIANT_KEY, variants);
  let explicitVariant = preferredVariant !== null, dead = false, generation = 0, pending = null;
  let current = {view: initial.view, variant: initial.variant}, error = null, persistenceError = null, remoteState = 'idle';
  let operation = Promise.resolve(), saving = Promise.resolve(), attemptedAutomatic = null;
  const listeners = new Set();
  function statusMessage() {
    if (pending) return 'Switching to ' + names[pending.view] + (pending.view === 'cantina' ? ' · ' + names[pending.variant] : '') + '…';
    if (error) return error;
    if (persistenceError) return persistenceError;
    if (preferredView && preferredView !== current.view && caps.views[preferredView].state !== 'ready') return names[preferredView] + ' ' + caps.views[preferredView].state + '; ' + names[current.view] + ' remains active.';
    const wanted = preferredVariant || (!explicitVariant ? 'modern' : null);
    if (current.view === 'cantina' && wanted && wanted !== current.variant && caps.variants[wanted].state !== 'ready') return names[wanted] + ' room ' + caps.variants[wanted].state + '; ' + names[current.variant] + ' remains active.';
    return current.view === 'cantina' ? names[current.variant] + ' Cantina active.' : names[current.view] + ' active.';
  }
  function getState() {
    return {view: current.view, variant: current.variant, pending: pending ? {view: pending.view, variant: pending.variant, generation: pending.generation, reason: pending.reason} : null,
      capabilities: copy(caps), preferredView, preferredVariant, explicitVariant, destroyed: dead, message: statusMessage(),
      persistence: {local: localAvailable ? 'available' : 'unavailable', remote: remoteState, error: persistenceError}};
  }
  function emit() {if (dead) return;const state = getState();onChange(state);for (const listener of listeners) listener(state);}
  function persist(key, value) {
    try {if (storage) storage.setItem(key, value);else localAvailable = false;} catch {localAvailable = false;}
    if (typeof savePreference !== 'function') {if (!localAvailable) persistenceError = 'Scene changed; browser preference storage is unavailable.';return;}
    remoteState = 'saving';
    saving = saving.catch(() => {}).then(async () => {
      if (dead) return;
      try {
        const result = await savePreference({key, value});
        if (result === false) throw Error('Preference rejected');
        if (!dead) {remoteState = 'saved';persistenceError = null;emit();}
      } catch {
        if (!dead) {remoteState = 'failed';persistenceError = 'Scene changed; private preference saving failed.';emit();}
      }
    });
  }
  function readiness(target) {
    if (caps.views[target.view].state !== 'ready') return names[target.view] + ' is ' + caps.views[target.view].state + '.';
    if (target.view === 'cantina' && caps.variants[target.variant].state !== 'ready') return names[target.variant] + ' room is ' + caps.variants[target.variant].state + '.';
    return null;
  }
  function desiredVariant() {
    if (preferredVariant && caps.variants[preferredVariant].state === 'ready') return preferredVariant;
    return !explicitVariant && caps.variants.modern.state === 'ready' ? 'modern' : current.variant;
  }
  function request(target, {userInitiated = true, reason = 'selection'} = {}) {
    if (dead) return Promise.resolve({ok: false, reason: 'destroyed'});
    if (!target || typeof target !== 'object' || Array.isArray(target) || Object.keys(target).some(key => !['view', 'variant'].includes(key))
        || target.view !== undefined && !valid(target.view, views) || target.variant !== undefined && !valid(target.variant, variants)) throw TypeError('Exact scene/room selection required');
    if (typeof userInitiated !== 'boolean' || typeof reason !== 'string' || !reason || message(reason) !== reason) throw TypeError('Bounded scene activation reason required');
    const next = {view: target.view ?? current.view, variant: target.variant ?? (target.view === 'cantina' ? desiredVariant() : current.variant)};
    if (target.variant !== undefined && next.view !== 'cantina' && (target.view === undefined || target.variant !== current.variant)) return Promise.resolve({ok: false, reason: 'Room selection applies to Cantina only'});
    const unavailable = readiness(next);
    if (unavailable) {error = unavailable;emit();return Promise.resolve({ok: false, reason: unavailable});}
    if (userInitiated && target.variant !== undefined) explicitVariant = true;
    pending?.controller.abort();pending = null;generation++;error = null;persistenceError = null;
    const mine = generation, previous = {...current}, same = next.view === current.view && next.variant === current.variant;
    function accepted() {
      current = next;
      if (userInitiated && target.view !== undefined || !preferredView) {preferredView = next.view;persist(SCENE_VIEW_KEY, next.view);}
      if (next.view === 'cantina' && (target.variant !== undefined || next.variant !== previous.variant)) {preferredVariant = next.variant;persist(CANTINA_VARIANT_KEY, next.variant);}
      emit();return {ok: true, ...current};
    }
    if (same) {operation = Promise.resolve(accepted());return operation;}
    const controller = new AbortController();pending = {...next, generation: mine, controller, reason};emit();
    operation = Promise.resolve().then(() => {
      if (dead || controller.signal.aborted || generation !== mine) return null;
      return activate({...next, previous, generation: mine, reason, signal: controller.signal});
    }).then(receipt => {
      if (dead || controller.signal.aborted || generation !== mine) return {ok: false, reason: 'superseded'};
      if (!receipt || receipt.view !== next.view || receipt.variant !== next.variant) throw Error('Actual scene acknowledgement required');
      if (readiness(next)) throw Error('Capability changed during activation');
      pending = null;return accepted();
    }).catch(() => {
      if (dead || controller.signal.aborted || generation !== mine) return {ok: false, reason: 'superseded'};
      pending = null;error = 'Scene change failed; ' + names[current.view] + ' remains active.';emit();return {ok: false, reason: 'activation-failed'};
    });
    return operation;
  }
  function reconcile() {
    if (dead || pending) return;
    const view = preferredView && caps.views[preferredView].state === 'ready' ? preferredView : current.view;
    const target = {view, variant: view === 'cantina' ? desiredVariant() : current.variant};
    if (readiness(target) || target.view === current.view && target.variant === current.variant) {emit();return;}
    const key = JSON.stringify([target, caps.views[target.view].state, caps.variants[target.variant].state]);
    if (key === attemptedAutomatic) {emit();return;}
    attemptedAutomatic = key;request(target, {userInitiated: false, reason: preferredView || preferredVariant ? 'restore-preference' : 'modern-default'});
  }
  function setCapabilities(update) {
    if (dead) return;mergeCaps(update);error = null;
    if (pending && readiness(pending)) {pending.controller.abort();pending = null;generation++;operation = Promise.resolve({ok: false, reason: 'capability-unavailable'});}
    emit();reconcile();
  }
  async function whenSettled() {let observed;do {observed = operation;await observed;} while (!dead && observed !== operation);await saving;return getState();}
  function subscribe(listener) {if (typeof listener !== 'function') throw TypeError('State listener required');if (dead) return () => {};listeners.add(listener);listener(getState());return () => listeners.delete(listener);}
  function destroy() {if (dead) return;pending?.controller.abort();pending = null;generation++;dead = true;listeners.clear();}
  queueMicrotask(reconcile);
  return Object.freeze({getState, request, selectView: view => request({view}), selectVariant: variant => request({variant}), setCapabilities, subscribe, whenSettled, destroy});
}

let nextControlId = 0;
/** Mount into the owner's existing left-side controls. Import the sibling CSS
 * once in the owner; no global renderer, DOM lookup or stylesheet injection. */
export function createSceneViewControls({host, ...options} = {}) {
  if (!host?.ownerDocument) throw TypeError('Existing scene-control host required');
  const document = host.ownerDocument, id = 'swgoh-scene-controls-' + (++nextControlId), root = document.createElement('section');
  root.className = 'swgoh-scene-controls';root.setAttribute('aria-label', 'Scene and room');
  const selects = {};
  for (const [kind, label, choices] of [['view', 'Scene', views], ['variant', 'Room', variants]]) {
    const row = document.createElement('label'), caption = document.createElement('span'), select = document.createElement('select');
    row.className = 'swgoh-scene-controls__row';caption.textContent = label;caption.id = id + '-' + kind + '-label';select.id = id + '-' + kind;row.htmlFor = select.id;select.setAttribute('aria-labelledby', caption.id);
    for (const value of choices) {const option = document.createElement('option');option.value = value;option.textContent = names[value];select.append(option);}
    row.append(caption, select);root.append(row);selects[kind] = select;
  }
  const status = document.createElement('p');status.className = 'swgoh-scene-controls__status';status.id = id + '-status';status.setAttribute('role', 'status');status.setAttribute('aria-live', 'polite');status.setAttribute('aria-atomic', 'true');root.append(status);
  for (const select of Object.values(selects)) select.setAttribute('aria-describedby', status.id);
  const controller = createSceneViewController(options);
  const unsubscribe = controller.subscribe(state => {
    root.setAttribute('aria-busy', String(Boolean(state.pending)));
    for (const [kind, capabilityKind] of [['view', 'views'], ['variant', 'variants']]) {
      const select = selects[kind];select.value = state[kind];
      for (const option of select.options) {const cap = state.capabilities[capabilityKind][option.value];option.disabled = cap.state !== 'ready';option.textContent = names[option.value] + (cap.state === 'ready' ? '' : ' · ' + cap.state);option.title = cap.reason;}
      select.disabled = kind === 'variant' && state.view !== 'cantina';select.title = select.disabled ? 'Room selection applies to Cantina' : '';
    }
    status.textContent = state.message;status.dataset.state = state.pending ? 'pending' : state.persistence.error || /failed|unavailable/.test(state.message) ? 'attention' : 'ready';
  });
  const viewChange = () => controller.selectView(selects.view.value), variantChange = () => controller.selectVariant(selects.variant.value);
  selects.view.addEventListener('change', viewChange);selects.variant.addEventListener('change', variantChange);host.append(root);
  let dead = false;
  return Object.freeze({...controller, element: root, destroy() {if (dead) return;dead = true;unsubscribe();selects.view.removeEventListener('change', viewChange);selects.variant.removeEventListener('change', variantChange);controller.destroy();root.remove();}});
}
