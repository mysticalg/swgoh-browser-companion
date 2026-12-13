import {createModernCantinaRoom as createNativeRoom} from './assets/cantina-modern-runtime/room.mjs';
import {createModernCantinaAssetCache} from './modern-cantina-asset-cache.js';
export {MODERN_BASE_COMMIT} from './assets/cantina-modern-runtime/room.mjs';

/** The immutable factory still constructs/validates the exact native scene.
 * Preload only changes static transport concurrency; no long-lived byte copy.
 */
export async function createModernCantinaRoom(options = {}) {
  const cache = createModernCantinaAssetCache(options);
  try {await cache.prime();return await createNativeRoom({...options, fetcher: cache.fetch});}
  finally {await cache.clear();}
}
