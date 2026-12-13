import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import path from 'node:path';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const revision = '89a42c3fffc072263482f0d1e75306afd305f6726d29cadea4d8fb797bc6c9de';

test('immutable Cantina publication audit verifies metadata and admitted media', () => {
  const output = execFileSync('python', [
    path.join(root, 'tools', 'cantina_custom_interactions_release_audit.py'),
    '--assets', path.join(root, 'assets', 'cantina-custom-interactions'),
    '--revision', revision,
  ], {encoding: 'utf8'});
  const result = JSON.parse(output);
  assert.equal(result.ready, true);
  assert.equal(result.metadata, 5);
  assert.equal(result.media, 1233);
  assert.equal(result.approvedDialogueIds, 9);
  assert.deepEqual(result.missing, []);
  assert.deepEqual(result.mismatched, []);
});
