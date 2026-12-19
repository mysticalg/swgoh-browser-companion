import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
import {createSourceNodeFixture} from './fixtures/roster-room/source-node-utils.js';
const root = fileURLToPath(new URL('../', import.meta.url)), read = name => fs.readFile(path.join(root, name));
const catalogue = JSON.parse(await read('assets/roster-room-pose-remaining15/catalogue.json'));

test('final runtime input preserves exact CRLF bytes and pinned source scope', async () => {
  const bytes = await read('assets/roster-room-pose-remaining15/source/primary-input-scope.json');
  assert.equal(bytes.length, 230745);assert.equal(createHash('sha256').update(bytes).digest('hex'), 'adf83f1a6b4a5656756a49ddeb81abed0e775d2bf821317a28dd3fb2a2567a37');assert.ok(bytes.includes(Buffer.from('\r\n')));
});

test('all15 actual models apply445 exact native columns without generic decomposition/normalization and match original source bounds', {timeout: 120000}, async () => {
  let parsed;const {provider} = await createSourceNodeFixture({onParsed(value) {parsed = value;value.scene.traverse(node => {
    node.matrix.decompose = () => {throw Error('Native local matrix was decomposed');};
    node.quaternion.normalize = () => {throw Error('Raw source quaternion was normalized in JS');};
  });}});
  let matrixCount = 0, maximumBoundsError = 0;const ready = [];
  for (const [definition, receipt] of Object.entries(catalogue.records)) {
    const lease = await provider.acquire({definition});assert.equal(lease.pending, undefined, definition + ': ' + lease.reason);
    const pose = JSON.parse(await read('assets/roster-room-pose-remaining15/' + receipt.file)), nodes = new Map();
    for (const [object, association] of parsed.parser.associations) if (association.nodes !== undefined) nodes.set(association.nodes, object);
    const hierarchy = new Map(pose.hierarchy.map(n => [n.transformPathId, n]));
    for (const local of pose.localMatrices) {
      matrixCount++;
      for (const binding of pose.exportNodeBindings.filter(b => b.transformPathId === local.transformPathId)) {
        const node = nodes.get(binding.nodeIndex);assert.equal(node.matrixAutoUpdate, false);
        if (hierarchy.has(hierarchy.get(local.transformPathId).parentTransformPathId)) assert.deepEqual(node.matrix.elements, local.nativeLocalMatrix);
      }
    }
    assert.equal(lease.pose.binding, 'original-native-local-matrix-source');assert.equal(lease.pose.sha256, receipt.sha256);assert.equal(lease.pose.time, 0);assert.equal(lease.pose.presentationTime, 0);
    const audit = provider.poseAudit().find(a => a.definition === definition);assert.ok(audit.maxSourceBoundsError < .00002);maximumBoundsError = Math.max(maximumBoundsError, audit.maxSourceBoundsError);
    ready.push({definition, modelSha256: lease.modelSha256, poseSha256: lease.pose.sha256, maxSourceBoundsError: audit.maxSourceBoundsError,
      height: lease.scaleContract.toWorldLength(lease.anatomy.soleToHead), staticRendererLimitations: lease.pose.staticRendererLimitations});
    lease.release();
  }
  assert.equal(matrixCount, 445);assert.equal(ready.length, 15);assert.equal(provider.diagnostics().retainedBytes, 0);
  await fs.mkdir(path.join(root, 'work/roster-room/native-matrices'), {recursive: true});
  await fs.writeFile(path.join(root, 'work/roster-room/native-matrices/node-report.json'), JSON.stringify({ready, matrixCount, maximumBoundsError}, null, 2));provider.destroy();
});

test('Iden preserves both weighted heads and never applies a bone matrix twice to the actor-space weapon mesh', async () => {
  let captured, before;
  const {provider} = await createSourceNodeFixture({onParsed(gltf) {captured = new Map();for (const [object, association] of gltf.parser.associations) if (association.nodes !== undefined) captured.set(association.nodes, object);
    before = {droid: [...captured.get(0).matrix.elements], weaponMesh: [...captured.get(41).matrix.elements]};}});
  const lease = await provider.acquire({definition: 'IDENVERSIOEMPIRE'});assert.equal(lease.pending, undefined, lease.reason);
  assert.deepEqual(captured.get(0).matrix.elements, before.droid);assert.deepEqual(captured.get(41).matrix.elements, before.weaponMesh);
  const receipt = catalogue.records.IDENVERSIOEMPIRE, pose = JSON.parse(await read('assets/roster-room-pose-remaining15/' + receipt.file));
  const head = pose.localMatrices.find(m => m.transformPathId === '-2069399238036106088');assert.ok(head);assert.deepEqual(captured.get(17).matrix.elements, head.nativeLocalMatrix);
  assert.ok(lease.object.children.some(mesh => mesh.name === 'id10_mesh'));lease.release();provider.destroy();
});

test('Captain Rex keeps only its explicitly qualified captured static helmet, with no invented dynamic weights', async () => {
  const {provider} = await createSourceNodeFixture(), lease = await provider.acquire({definition: 'CAPTAINREX'});
  assert.equal(lease.pending, undefined, lease.reason);assert.equal(lease.pose.staticRendererLimitations.length, 1);assert.match(lease.pose.renderingNote, /reference pose/);
  assert.equal(lease.pose.staticRendererLimitations[0].renderer, 'commanderrex_helm_mesh');
  const audit = provider.poseAudit().find(a => a.definition === 'CAPTAINREX');assert.equal(audit.staticReferenceVertices, 1531);
  const helmet = lease.object.children.find(mesh => mesh.name === 'commanderrex_helm_mesh');assert.ok(helmet);assert.equal(helmet.isSkinnedMesh, undefined);assert.equal(helmet.geometry.attributes.skinWeight, undefined);
  lease.release();provider.destroy();
});

test('altered native-matrix receipt fails without admitting a raw quaternion/legacy pose fallback', async () => {
  const {provider} = await createSourceNodeFixture({tamperRemainingPose: true});
  const result = await provider.acquire({definition: 'FULCRUMAHSOKA'});assert.equal(result.pending, true);assert.equal(result.reason, 'native-source-receipt-fingerprint-mismatch');assert.equal(provider.diagnostics().activeLeases, 0);provider.destroy();
});
