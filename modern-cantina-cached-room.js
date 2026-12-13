import {createModernCantinaRoom as createNativeRoom} from './assets/cantina-modern-runtime/room.mjs';
import {createModernCantinaAssetCache} from './modern-cantina-asset-cache.js';
import {applyModernNativeColorPipeline, MODERN_COLOR_POLICY} from './modern-native-color-pipeline.js';
export {MODERN_BASE_COMMIT} from './assets/cantina-modern-runtime/room.mjs';

/** The immutable factory still constructs/validates the exact native scene.
 * Preload changes static transport concurrency; the separate room-only color
 * adapter presents the source Gamma result without another sRGB encoding.
 */
export async function createModernCantinaRoom(options = {}) {
  const cache = createModernCantinaAssetCache(options);
  let room;
  try {
    await cache.prime();room = await createNativeRoom({...options, fetcher: cache.fetch});
    const pipeline = applyModernNativeColorPipeline(room, {THREE: options.THREE, mode: options.colorPolicy || MODERN_COLOR_POLICY});
    const describe = room.getDiagnostics.bind(room), dispose = room.dispose.bind(room);
    room.getDiagnostics = () => ({...describe(), colorPresentation: pipeline.describe()});
    room.dispose = () => {pipeline.restore();dispose();};
    return room;
  } catch (error) {room?.dispose();throw error;}
  finally {await cache.clear();}
}
