import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import crypto from 'node:crypto';

const root = new URL('../assets/ship-hangar-space/', import.meta.url);
const read = name => fs.readFileSync(new URL(name, root));
const sha256 = bytes => crypto.createHash('sha256').update(bytes).digest('hex');

test('native space-combat environment is source-pinned and complete', () => {
  const record = JSON.parse(read('source.json'));
  const glb = read(record.file.replace(/^ship-hangar-space\//, ''));
  assert.equal(record.schema, 'original-space-environment/v1');
  assert.equal(record.bundle, 'env_space_deathstar_01_pre');
  assert.equal(record.sha256, sha256(glb));
  assert.ok(record.vertices > 10000);
  assert.deepEqual(record.nativeShaders, [
    'Custom/Env/Additive Cull',
    'Custom/Env/Planet Shader Unlit 2022 (Additive)',
    'Custom/Unlit/Texture (No Fog)',
    'Legacy Shaders/Particles/Additive',
  ]);
  assert.equal(glb.subarray(0, 4).toString(), 'glTF');
});
