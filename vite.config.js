import {nativeSceneAssets} from './build-native-scene-assets.js';
export default {
 plugins:[nativeSceneAssets()],
 build:{
  // Keep immutable assets referenced by open pages, including incrementally
  // published character models. Staging builds explicitly opt into cleanup.
  emptyOutDir:false,
 },
};
