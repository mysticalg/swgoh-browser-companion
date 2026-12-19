import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {nativeSceneAssets} from '../build-native-scene-assets.js';

async function temporary(run) {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'swgoh-native-assets-'));
  try {await run(root);} finally {
    assert.equal(path.dirname(root), path.resolve(os.tmpdir()));
    assert.ok(path.basename(root).startsWith('swgoh-native-assets-'));
    await fs.rm(root, {recursive: true, force: true});
  }
}
test('native runtime paths and original bytes survive a build; unrelated private files are not emitted', async () => temporary(async root => {
  const originalMotion=Buffer.from('{\"native\":true}');
  await fs.mkdir(path.join(root, 'assets/cantina-modern/meshes'), {recursive: true});
  await fs.mkdir(path.join(root, 'assets/cantina/mandalorian-locomotion'), {recursive: true});
  await fs.writeFile(path.join(root, 'assets/cantina/mandalorian-locomotion/exact.json'), originalMotion);
  await fs.mkdir(path.join(root, 'private'), {recursive: true});
  const original = Buffer.from([0, 255, 128, 13, 10, 42]);
  await fs.writeFile(path.join(root, 'assets/cantina-modern/meshes/exact.bin'), original);
  await fs.writeFile(path.join(root, 'private/credentials.json'), 'not-an-asset');
  const emitted = [];await nativeSceneAssets({root}).generateBundle.call({emitFile: asset => emitted.push(asset)});
  assert.equal(emitted.length, 2);assert.equal(emitted[0].fileName, 'assets/cantina-modern/meshes/exact.bin');assert.deepEqual(emitted[1].source,originalMotion);assert.equal(emitted[1].fileName,'assets/cantina/mandalorian-locomotion/exact.json');
  assert.deepEqual(emitted[0].source, original);
}));
test('source links cannot expose files outside an allowed native package', async t => temporary(async root => {
  await fs.mkdir(path.join(root, 'assets/cantina-modern'), {recursive: true});
  await fs.writeFile(path.join(root, 'private-key.txt'), 'never-copy');
  try {await fs.symlink(path.join(root, 'private-key.txt'), path.join(root, 'assets/cantina-modern/link.txt'));}
  catch (error) {if (error.code === 'EPERM') return t.skip('File symlink privilege unavailable');throw error;}
  await assert.rejects(nativeSceneAssets({root}).generateBundle.call({emitFile() {throw Error('Should never emit');}}), /links are not permitted/);
}));
