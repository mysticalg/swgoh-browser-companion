import {readFile, mkdir, copyFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import path from 'node:path';

const root = fileURLToPath(new URL('../', import.meta.url));
const source = path.join(root, 'character-models');
const destination = path.join(root, 'dist/character-models');
const manifestBytes = await readFile(path.join(source, 'manifest.json'));
const manifest = JSON.parse(manifestBytes);
const files = new Map();
for (const row of Object.values(manifest.models)) {
  files.set(row.file, row.sha256);
  if (row.animation) files.set(row.animation.file, row.animation.sha256);
}
await mkdir(destination, {recursive: true});
const entries = [...files];
await Promise.all(Array.from({length: 4}, async () => {
  while (entries.length) {
    const [name, expected] = entries.pop();
    if (!/^[a-zA-Z0-9_.-]+$/.test(name)) throw Error('Invalid model fixture filename');
    const bytes = await readFile(path.join(source, name));
    if (createHash('sha256').update(bytes).digest('hex') !== expected) throw Error('Model fixture fingerprint mismatch: ' + name);
    await copyFile(path.join(source, name), path.join(destination, name));
  }
}));
await copyFile(path.join(source, 'manifest.json'), path.join(destination, 'manifest.json'));
console.log(`Prepared ${Object.keys(manifest.models).length} pinned character models for frontend tests.`);
