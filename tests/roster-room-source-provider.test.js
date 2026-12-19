import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {ROSTER_STAGE_BASIS} from '../roster-room-source-provider.js';
import {createSourceNodeFixture, sourceCatalogue as sources} from './fixtures/roster-room/source-node-utils.js';
const root = fileURLToPath(new URL('../', import.meta.url));
const make = options => createSourceNodeFixture({...options, poseOverlay: false});

test('original exact source poses and weighted skin admit diverse real native bodies at native-unit scale', {timeout: 60000}, async () => {
  const {provider} = await make(), heights = {};
  for (const key of ['yodagrandmaster', 'bb8', 'han', 'vader', 'malak']) {
    const row = sources.models[key], lease = await provider.acquire({definition: row.definitions[0]});
    assert.equal(lease.pending, undefined, key + ': ' + lease.reason);assert.equal(lease.pose.binding, 'original-source-posed-restored-weighted-skin');assert.equal(lease.pose.time, 0);
    assert.ok(lease.object.children.every(node => node.isMesh && !node.isSkinnedMesh));assert.equal(lease.scaleContract.roomScale, 1);
    heights[key] = lease.scaleContract.toWorldLength(lease.anatomy.soleToHead);assert.ok(heights[key] > .3 && heights[key] < 4);
    const audit = provider.poseAudit().find(a => a.modelKey === key);assert.ok(audit.restoredVertices > 0);assert.ok(audit.maxRoundTripError < 1e-10);
    lease.release();
  }
  assert.ok(heights.yodagrandmaster < heights.han);assert.ok(heights.bb8 < heights.han);assert.ok(heights.han < heights.malak);assert.ok(heights.vader < heights.malak);
  assert.equal(provider.diagnostics().retainedBytes, 0);provider.destroy();
});

test('missing own origin/bindings/sample remain precise, hash-bound pending without fetching a proxy', async () => {
  const {provider, requested} = await make();
  for (const [key, reason] of [['luke_ep4', 'native-source-direct-bindings-unresolved'], ['calkestisscrapper', 'native-source-own-controller-idle-unavailable'], ['enfys', 'native-source-exact-pose-sample-unavailable']]) {
    const result = await provider.acquire({definition: sources.models[key].definitions[0]});assert.equal(result.pending, true);assert.equal(result.reason, reason);
  }
  assert.deepEqual(requested, []);provider.destroy();
});

test('pose receipt tampering and measured memory limit reject cleanly without legacy skin fallback', async () => {
  const bad = await make({tamperPose: true}), definition = sources.models.vader.definitions[0];
  assert.equal((await bad.provider.acquire({definition})).reason, 'native-source-receipt-fingerprint-mismatch');assert.equal(bad.provider.diagnostics().retainedBytes, 0);bad.provider.destroy();
  const small = await make({maxBytes: 1024});
  assert.equal((await small.provider.acquire({definition})).reason, 'native-static-view-memory-budget');assert.equal(small.provider.diagnostics().retainedBytes, 0);small.provider.destroy();
});

test('full catalogue native-source admission audits every original record and teardown stays bounded', {timeout: 180000}, async () => {
  const {provider} = await make(), ready = [], pending = [];
  for (const row of Object.values(sources.models)) {
    const definition = row.definitions[0], lease = await provider.acquire({definition});
    if (lease.pending) pending.push({definition, modelKey: row.modelKey, modelSha256: row.modelSha256, reason: lease.reason});
    else {ready.push({definition, modelKey: row.modelKey, height: lease.scaleContract.toWorldLength(lease.anatomy.soleToHead), estimatedBytes: lease.estimatedBytes});lease.release();}
  }
  await fs.mkdir(path.join(root, 'work/roster-room'), {recursive: true});
  await fs.writeFile(path.join(root, 'work/roster-room/source-admission-audit.json'), JSON.stringify({schema: 1, ready, pending, diagnostics: provider.diagnostics()}, null, 2));
  provider.destroy();assert.equal(provider.diagnostics().activeLeases, 0);assert.equal(provider.diagnostics().retainedBytes, 0);
  assert.equal(ready.length, 251, JSON.stringify(pending.filter(row => sources.models[row.modelKey].poseEvidence.completeDirectBindings).slice(0, 12)));
  assert.equal(pending.length, 100);assert.ok(Object.isFrozen(ROSTER_STAGE_BASIS));
});

test('source quaternion matrix, Euler-order and duplicate path gaps cannot be guessed into a natural pose', async () => {
  const {provider} = await make();
  for (const [key, reason] of [['ahsoka_adult', 'native-source-quaternion-matrix-proof-unavailable'], ['bailorgana', 'native-source-euler-order-proof-unavailable'], ['idenversio', 'native-source-pose-node-ambiguous']]) {
    const result = await provider.acquire({definition: sources.models[key].definitions[0]});assert.equal(result.reason, reason);assert.equal(result.pending, true);
  }
  provider.destroy();assert.equal(provider.diagnostics().retainedBytes, 0);
});
