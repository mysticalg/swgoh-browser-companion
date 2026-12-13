import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {createSourceNodeFixture, sourceCatalogue} from './fixtures/roster-room/source-node-utils.js';
const root = fileURLToPath(new URL('../', import.meta.url)), read = name => fs.readFile(path.join(root, name));
const overlay = JSON.parse(await read('assets/roster-room-pose-gaps/catalogue.json'));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');

test('runtime overlay input preserves the exact source-only transferred bytes outside ignored work', async () => {
  const bytes = await read('assets/roster-room-pose-gaps/source/primary-input-scope.json');
  assert.equal(bytes.length, 207633);assert.equal(sha(bytes), '91b6df75937cbdd6d13ea4e54c719fd7de65ddba9f6c85e8555aa7a66b17b9da');
  assert.ok(bytes.includes(Buffer.from('\r\n')));
});

test('all43 real source overlays restore exact source roots, palettes, props and independently captured bounds', {timeout: 120000}, async () => {
  const {provider, requested} = await createSourceNodeFixture({remainingPoseOverlay: false}), ready = [];
  let bound = 0, unbound = 0, maximumBoundsError = 0;
  for (const [definition, receipt] of Object.entries(overlay.records)) {
    const lease = await provider.acquire({definition});assert.equal(lease.pending, undefined, definition + ': ' + lease.reason);
    assert.equal(lease.pose.sha256, receipt.sha256);assert.notEqual(lease.pose.sha256, sourceCatalogue.models[receipt.modelKey].primaryPoseSha256);
    assert.equal(lease.pose.time, receipt.sourceTime);assert.equal(lease.pose.presentationTime, 0);assert.equal(lease.pose.binding, 'original-source-exact-transform-overlay');
    const audit = provider.poseAudit().find(a => a.definition === definition);assert.ok(audit.maxSourceBoundsError < .00002);
    maximumBoundsError = Math.max(maximumBoundsError, audit.maxSourceBoundsError);
    const pose = JSON.parse(await read('assets/roster-room-pose-gaps/' + receipt.file));
    bound += pose.gapResolutions.filter(x => x.resolution.status === 'bound').length;unbound += pose.sourceSample.unboundDirect.length;
    ready.push({definition, modelSha256: lease.modelSha256, poseSha256: lease.pose.sha256, sourceTime: lease.pose.time, presentationTime: lease.pose.presentationTime,
      height: lease.scaleContract.toWorldLength(lease.anatomy.soleToHead), maxSourceBoundsError: audit.maxSourceBoundsError});lease.release();
  }
  assert.equal(ready.length, 43);assert.equal(bound, 16);assert.equal(unbound, 757);
  assert.ok(requested.every(file => !file.startsWith('work/')));assert.equal(provider.diagnostics().retainedBytes, 0);
  await fs.mkdir(path.join(root, 'work/roster-room/pose-overlay'), {recursive: true});
  await fs.writeFile(path.join(root, 'work/roster-room/pose-overlay/node-report.json'), JSON.stringify({ready, bound, unbound, maximumBoundsError}, null, 2));
  provider.destroy();
});

test('new own idles, source endpoints and native weighted Euler remain source-identified', async () => {
  const {provider} = await createSourceNodeFixture({remainingPoseOverlay: false});
  for (const [definition, name] of [['CALKESTIS', 'hmn_sbr_calkestisscrapper_detailscreen_idle'], ['IG11', 'gen_rfl_ig11nurse_homescreen_idle']]) {
    const lease = await provider.acquire({definition});assert.equal(lease.pending, undefined, lease.reason);assert.equal(lease.pose.name, name);lease.release();
  }
  for (const [definition, time] of [['ENFYSNEST', 6.083332061767578], ['NIGHTSISTERZOMBIE', 3.4583334922790527]]) {
    const lease = await provider.acquire({definition});assert.equal(lease.pending, undefined, lease.reason);assert.equal(lease.pose.time, time);assert.equal(lease.pose.presentationTime, 0);assert.equal(lease.pose.clipStop, time);lease.release();
  }
  const talon = await provider.acquire({definition: 'DARTHTALON'});assert.equal(talon.pending, undefined, talon.reason);
  assert.ok(provider.poseAudit().find(a => a.definition === 'DARTHTALON').maxSourceBoundsError < .00002);talon.release();
  provider.destroy();
});

test('tampered overlay pose never falls back to an old legacy or foreign-slot pose', async () => {
  const {provider} = await createSourceNodeFixture({tamperOverlayPose: true, remainingPoseOverlay: false});
  const result = await provider.acquire({definition: 'LUKESKYWALKER'});assert.equal(result.pending, true);assert.equal(result.reason, 'native-source-receipt-fingerprint-mismatch');
  assert.equal(provider.diagnostics().activeLeases, 0);provider.destroy();
});

test('original separate math/Euler/duplicate source gaps remain pending until their own evidence arrives', async () => {
  const {provider} = await createSourceNodeFixture({remainingPoseOverlay: false});
  for (const [definition, reason] of [['FULCRUMAHSOKA', 'native-source-quaternion-matrix-proof-unavailable'], ['BAILORGANA', 'native-source-euler-order-proof-unavailable'], ['IDENVERSIOEMPIRE', 'native-source-pose-node-ambiguous']]) {
    const result = await provider.acquire({definition});assert.equal(result.pending, true);assert.equal(result.reason, reason);
  }
  provider.destroy();
});
