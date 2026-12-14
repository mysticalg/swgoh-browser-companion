import {createModernMinimapFactory} from './assets/cantina-modern-minimap/factory.mjs';
import {attachModernHolograms} from './modern-cantina-holograms.js';
import {attachModernMatcap} from './modern-cantina-matcap.js';
import {createModernCantinaRoom as createNativeRoom} from './assets/cantina-modern-runtime/room.mjs';
import {createModernCantinaAssetCache} from './modern-cantina-asset-cache.js';
import {attachModernLightingFx} from './assets/cantina-modern-lighting-fx/effects.mjs';
import {applyModernNativeColorPipeline, MODERN_COLOR_POLICY} from './modern-native-color-pipeline.js';
export {MODERN_BASE_COMMIT} from './assets/cantina-modern-runtime/room.mjs';

/** The immutable factory still constructs/validates the exact native scene.
 * Preload changes static transport concurrency; the separate room-only color
 * adapter presents the source Gamma result without another sRGB encoding.
 */
export async function createModernCantinaRoom(options = {}) {
  const cache = createModernCantinaAssetCache(options);
  let room, lightingFx, holograms, minimap, matcap;
  try {
    await cache.prime();room = await createNativeRoom({...options, fetcher: cache.fetch});
    // Draw hooks need a lifetime check, not a full reconstruction of the native
    // scene's diagnostic catalogue for every material on every frame.
    let disposed=false;const releaseNative=room.dispose.bind(room);room.isDisposed=()=>disposed;
    room.dispose=(...args)=>{disposed=true;return releaseNative(...args);};
    if (options.lightingFx !== false) lightingFx = await attachModernLightingFx({room, THREE: options.THREE,
      resolveAsset: options.resolveAsset, fetcher: options.fetcher, signal: options.signal,
      keywordState: {softParticles: false, authority: 'authored-quality-default'},
      // Existing fallback also supplies opaque white for the absent vertex color.
      // This is an explicit parent review input, NOT a proved native filler.
      missingColorRGBA: [1, 1, 1, 1]});
    if(options.holograms===true) holograms=await attachModernHolograms({room,THREE:options.THREE,
      resolveAsset:options.resolveAsset,fetcher:options.fetcher,textureFetcher:cache.fetch,signal:options.signal,getFrame:options.getHologramFrame});
    if(options.holograms===true && options.minimap!==false) minimap=await attachModernHolograms({room,THREE:options.THREE,
      resolveAsset:options.resolveAsset,fetcher:options.fetcher,textureFetcher:cache.fetch,signal:options.signal,getFrame:options.getHologramFrame,
      sourceFactory:createModernMinimapFactory,sourcePath:'assets/cantina-modern-minimap/source.json'});
    if(options.matcap!==false) matcap=await attachModernMatcap({room,THREE:options.THREE,
      resolveAsset:options.resolveAsset,fetcher:options.fetcher,assetFetcher:cache.fetch,
      signal:options.signal,getFrame:options.getMatcapFrame});
    const pipeline = applyModernNativeColorPipeline(room, {THREE: options.THREE, mode: options.colorPolicy || MODERN_COLOR_POLICY});
    const singlePass=new Set();room.root.traverse(node=>{if(!node.isMesh)return;for(const material of [node.material].flat())if(material.transparent&&material.side===options.THREE.DoubleSide&&!material.forceSinglePass){singlePass.add(material);material.forceSinglePass=true;}});
    // ShaderLab Cull Off submits both faces in one draw. Three's default
    // back-then-front transparency path otherwise submits the native pass twice.
    const describe = room.getDiagnostics.bind(room), dispose = room.dispose.bind(room), update = room.update.bind(room);
    room.update = (...args) => {update(...args);holograms?.update(args[0]);minimap?.update(args[0]);matcap?.update(args[0]);};
    room.getDiagnostics = () => ({...describe(), nativeSinglePassMaterials:singlePass.size,colorPresentation: pipeline.describe(), ...(lightingFx ? {lightingFx: lightingFx.getDiagnostics()} : {}), ...(holograms ? {holograms:holograms.diagnostics()} : {}), ...(minimap ? {minimap:minimap.diagnostics()} : {}), ...(matcap ? {matcap:matcap.diagnostics()} : {})});
    room.dispose = () => {for(const material of singlePass)material.forceSinglePass=false;singlePass.clear();pipeline.restore();matcap?.dispose();void minimap?.dispose();void holograms?.dispose();lightingFx?.dispose();dispose();};
    return room;
  } catch (error) {matcap?.dispose();await minimap?.dispose();await holograms?.dispose();lightingFx?.dispose();room?.dispose();throw error;}
  finally {await cache.clear();}
}
