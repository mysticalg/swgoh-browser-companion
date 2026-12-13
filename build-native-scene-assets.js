import {lstat, readdir, readFile, realpath} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

// These original runtime packages resolve hash-pinned relative paths at runtime.
// Emit exact bytes; Vite's normal hashed URL handling cannot rewrite their JSON.
export const NATIVE_SCENE_PACKAGES = Object.freeze([
  'assets/cantina-modern', 'assets/cantina-modern-runtime', 'assets/cantina-modern-engine-globals',
  'assets/cantina-modern-npc-playback', 'assets/cantina-modern-lighting-fx', 'assets/cantina-modern-hologram-shaders', 'assets/cantina-modern-minimap',
  'assets/cantina-modern-home-state', 'assets/cantina-owned-interactions',
  'assets/cantina-owned-social-roster', 'assets/cantina/mandalorian-locomotion',
  'assets/roster-room-native-weapons', 'assets/roster-room-animated-idles', 'assets/roster-room-skin-recovery', 'assets/roster-room-source-evidence', 'assets/roster-room-pose-gaps', 'assets/roster-room-pose-remaining15',
]);
export function nativeSceneAssets({root = fileURLToPath(new URL('.', import.meta.url))} = {}) {
  return {name: 'native-scene-immutable-assets', apply: 'build', async generateBundle() {
    const base = await realpath(root);
    const within = candidate => candidate.startsWith(base + path.sep);
    async function emit(relative) {
      const absolute = path.resolve(base, relative);
      if (!within(absolute)) throw Error('Native package escaped source root');
      const info = await lstat(absolute);
      if (info.isSymbolicLink() || !within(await realpath(absolute))) throw Error('Native package links are not permitted');
      if (info.isDirectory()) {
        for (const name of (await readdir(absolute)).sort()) await emit(path.join(relative, name));
      } else {
        if (!info.isFile() || info.size > 64 * 1024 * 1024) throw Error('Native package file is invalid');
        this.emitFile({type: 'asset', fileName: relative.split(path.sep).join('/'), source: await readFile(absolute)});
      }
    }
    emit = emit.bind(this);
    for (const relative of NATIVE_SCENE_PACKAGES) {
      try {await lstat(path.resolve(base, relative));} catch (error) {if (error.code === 'ENOENT') continue;throw error;}
      await emit(relative);
    }
  }};
}
