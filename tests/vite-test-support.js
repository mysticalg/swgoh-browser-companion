import {build} from 'vite';
import {mkdir, mkdtemp, writeFile, rm} from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';

// Import production modules through the same transform that expands their
// asset globs. A direct Node import cannot implement Vite's import.meta.glob.
export async function importViteModule(file) {
  const root = process.cwd(), cache = path.resolve(root, 'node_modules/.cache');
  await mkdir(cache, {recursive: true});
  const directory = await mkdtemp(path.join(cache, 'swgoh-ssr-test-'));
  try {
    const result = await build({configFile: false, publicDir: false, logLevel: 'error',
      build: {ssr: path.resolve(root, '.' + file), write: false, emptyOutDir: false,
        rollupOptions: {output: {format: 'es', inlineDynamicImports: true}}}});
    const entry = result.output.find(item => item.type === 'chunk' && item.isEntry);
    const filename = path.join(directory, 'entry.mjs');
    await writeFile(filename, entry.code);
    return await import(pathToFileURL(filename).href);
  } finally {
    if (path.dirname(directory) !== cache) throw Error('Invalid test module directory');
    await rm(directory, {recursive: true, force: true});
  }
}
