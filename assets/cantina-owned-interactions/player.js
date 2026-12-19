// No renderer, mixer, timer, network or account access. Caller owns admission,
// placement, reservations, motion priority and the restored original skin.
export const CATALOGUE_SHA256 = '167dd8155c1c1f8371264cd21d607b9fce0dbe7f0d3a62a4c2fbb8f8d48cbc0b';
const decode = bytes => JSON.parse(new TextDecoder().decode(bytes));
const bytesOf = bytes => bytes instanceof ArrayBuffer ? new Uint8Array(bytes) : new Uint8Array(bytes.buffer, bytes.byteOffset, bytes.byteLength);
export async function sha256(bytes) {
  return [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytesOf(bytes)))].map(v => v.toString(16).padStart(2, '0')).join('');
}
const assert = (condition, message) => { if (!condition) throw Error(message); };
const deepFreeze = value => { if (value && typeof value === 'object') { Object.values(value).forEach(deepFreeze); Object.freeze(value); } return value; };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const identityFields = ['definition', 'modelKey', 'modelSha256', 'avatarTreeSha256', 'sourceBundleSha256', 'sourceSkinReceiptSha256'];
export async function createInteractionLibrary({catalogueBytes, expectedCatalogueSha256 = CATALOGUE_SHA256}) {
  assert(await sha256(catalogueBytes) === expectedCatalogueSha256, 'Interaction catalogue identity drift');
  const catalogue = deepFreeze(decode(catalogueBytes));
  assert(catalogue.schema === 'cantina-owned-interactions/v1', 'Unsupported interaction schema');
  const targets = new Map(); let disposed = false;
  return {
    catalogue,
    async addTarget(modelKey, receiptBytes, clipBytesById) {
      assert(!disposed, 'Library disposed');
      const record = catalogue.records[modelKey];
      assert(record?.enabled, 'Unverified target/variant');
      assert(await sha256(receiptBytes) === record.sha256, 'Target receipt drift');
      const receipt = deepFreeze(decode(receiptBytes));
      for (const k of identityFields) assert(receipt[k] === record[k], 'Target identity mismatch: ' + k);
      const clips = new Map();
      for (const [id, row] of Object.entries(receipt.clips)) {
        const bytes = clipBytesById[id];
        assert(bytes && await sha256(bytes) === row.sha256, 'Native frame identity drift: ' + id);
        const view = bytesOf(bytes), values = new Float32Array(view.slice().buffer);
        assert(values.length === row.frameCount * row.matrixCount * 16, 'Native matrix buffer length');
        assert(values.every(Number.isFinite), 'Nonfinite native matrix');
        assert(row.times.length === row.frameCount && row.times[0] === 0 && row.times.at(-1) === row.duration, 'Source timing drift');
        clips.set(id, {row, values});
      }
      assert(!disposed, 'Library disposed during loading');
      targets.set(modelKey, {receipt, clips});
      return receipt;
    },
    target(modelKey) {
      assert(!disposed && targets.has(modelKey), 'Verified target not loaded');
      const target = targets.get(modelKey);
      return {receipt: target.receipt, clips: new Map([...target.clips].map(([id, c]) => [id, {row: c.row}])), frame: (id, time) => { assert(!disposed, 'Library disposed'); return sample(target, id, time); }};
    },
    async verifyModelBytes(modelKey, bytes) { assert(!disposed && targets.has(modelKey), 'Verified target not loaded'); assert(await sha256(bytes) === targets.get(modelKey).receipt.modelSha256, 'Exact source GLB required; no model substitution'); return true; },
    async verifySkinReceiptBytes(modelKey, bytes) { assert(!disposed && targets.has(modelKey), 'Verified target not loaded'); assert(await sha256(bytes) === targets.get(modelKey).receipt.sourceSkinReceiptSha256, 'Original weighted skin receipt drift'); return true; },
    dispose() { disposed = true; targets.clear(); },
  };
}

function sample(target, id, time) {
  const clip = target.clips.get(String(id)); assert(clip, 'Clip not verified for target');
  assert(Number.isFinite(time) && time >= 0 && time <= clip.row.duration, 'Source sample outside verified cycle');
  const {row, values} = clip; let low = 0, high = row.times.length;
  while (low + 1 < high) { const mid = (low + high) >> 1; if (row.times[mid] <= time) low = mid; else high = mid; }
  const width = row.matrixCount * 16;
  return {clipPathId: String(id), clipTreeSha256: row.clipTreeSha256, sourceTime: row.times[low], index: low,
    matrixSpace: target.receipt.matrixSpace, transformPathIds: target.receipt.hierarchy.map(r => r.transformPathId),
    localMatrices: values.slice(low * width, (low + 1) * width)};
}

export function createStandingPairPlayer(library, {eligible, reserve}) {
  assert(typeof eligible === 'function' && typeof reserve === 'function', 'Caller admission and full-footprint reservation required');
  const owner = Symbol('owned-original-standing-pair');
  let active = null, disposed = false;
  function end(reason = 'end') {
    const prior = active; active = null; if (!prior) return false;
    prior.signal?.removeEventListener('abort', prior.onAbort);
    const errors = [];
    for (const lease of prior.leases.reverse()) {
      try { lease.restore(reason); } catch (e) { errors.push(e); }
      try { lease.release(); } catch (e) { errors.push(e); }
    }
    try { prior.reservation.release(); } catch (e) { errors.push(e); }
    if (errors.length) throw new AggregateError(errors, 'Interaction cleanup failed');
    return true;
  }
  const valid = state => state.reservation.valid() && state.actors.every((a, i) => eligible(a) === true && state.leases[i].valid());
  function apply(state) {
    // This is an APP phase policy, not an original shared social FSM. Native
    // role idles + complete variant01 gesture + role idles; no invented blend.
    const t = state.time, phase = t < 1 ? 'idle' : t < 1 + state.duration ? 'gesture' : 'idle';
    const local = phase === 'gesture' ? t - 1 : t < 1 ? t : t - 1 - state.duration;
    state.targets.forEach((target, i) => {
      const id = phase === 'gesture' && !state.reducedMotion ? state.clipIds[i] : state.idleIds[i];
      const sourceTime = state.reducedMotion ? 0 : Math.min(local, target.clips.get(String(id)).row.duration);
      state.leases[i].apply(target.frame(id, sourceTime), {phase, owner, sourceOnly: true});
    });
    state.phase = phase;
  }
  return {
    begin(actors, {signal, reducedMotion = false, outerScales = [1, 1]} = {}) {
      assert(!disposed, 'Player disposed'); end('reentry');
      assert(actors?.length === 2 && actors[0] !== actors[1] && actors[0].id !== actors[1].id, 'Two distinct actors required');
      assert(!signal?.aborted, 'Interaction already aborted');
      const targets = actors.map(a => library.target(a.modelKey));
      assert(same(targets.map(t => t.receipt.role).sort(), ['left', 'right']), 'Opposite verified roles required');
      actors.forEach((a, i) => {
        for (const k of identityFields) assert(a[k] === targets[i].receipt[k], 'Actor source/rig/skin identity mismatch: ' + k);
        assert(a.originalSkinVerified === true && eligible(a) === true, 'Caller confirmed-owned/skin/motion eligibility required');
        assert(Number.isFinite(outerScales[i]) && outerScales[i] > 0, 'Uniform positive outer scale required');
      });
      const clipIds = targets.map(t => t.receipt.role === 'left' ? 914 : 918), idleIds = targets.map(t => t.receipt.role === 'left' ? 912 : 913);
      const duration = targets[0].clips.get(String(clipIds[0])).row.duration;
      assert(targets.every((t, i) => t.clips.get(String(clipIds[i])).row.duration === duration), 'Verified role phase duration mismatch');
      const footprints = targets.map((target, i) => {
        const rows = [clipIds[i], idleIds[i]].map(id => target.clips.get(String(id)).row);
        const bounds = {min: [0, 1, 2].map(k => Math.min(...rows.map(r => r.bounds.min[k])) * outerScales[i]), max: [0, 1, 2].map(k => Math.max(...rows.map(r => r.bounds.max[k])) * outerScales[i])};
        return {actorId: actors[i].id, modelSha256: target.receipt.modelSha256, clipSha256s: rows.map(r => r.sha256), outerScale: outerScales[i], bounds, space: 'Actor-native RH axes; caller transforms full AABB into reserved room spots including all held objects. No physical contact claim.'};
      });
      const reservation = reserve(footprints);
      if (!(reservation && reservation.fullFootprintReserved === true && typeof reservation.valid === 'function' && typeof reservation.release === 'function')) {
        reservation?.release?.(); throw Error('Full swept body/weapon reservation rejected');
      }
      const state = {actors, targets, clipIds, idleIds, duration, reservation, leases: [], time: 0, phase: 'idle', paused: false, reducedMotion, signal};
      active = state;
      try {
        assert(reservation.valid(), 'Reservation unavailable');
        for (let i = 0; i < actors.length; i++) {
          const lease = actors[i].adapter.acquire({owner, identity: targets[i].receipt, restoreRequired: true});
          assert(lease && ['apply', 'restore', 'release', 'valid'].every(k => typeof lease[k] === 'function'), 'Exclusive original-rig pose lease required');
          state.leases.push(lease);
        }
        state.onAbort = () => end('abort'); signal?.addEventListener('abort', state.onAbort, {once: true});
        assert(valid(state), 'Actor mode/lease changed during begin'); apply(state);
      } catch (e) { end('begin-failed'); throw e; }
      return footprints;
    },
    update(dt) {
      assert(Number.isFinite(dt) && dt >= 0, 'Finite nonnegative external timestep required');
      const state = active; if (!state) return false;
      try {
        if (!valid(state)) { end('eligibility-or-walk-conflict'); return false; }
        if (state.paused) return true;
        state.time = Math.min(state.time + dt, state.duration + 2);
        apply(state);
        if (state.time >= state.duration + 2) { end('complete'); return false; }
        return true;
      } catch (e) { end('update-failed'); throw e; }
    },
    pause() { if (active) active.paused = true; },
    resume() { if (active) active.paused = false; },
    end, cancel: end,
    get state() { return active ? {time: active.time, phase: active.phase, paused: active.paused} : null; },
    dispose() { try { end('dispose'); } finally { disposed = true; } },
  };
}
