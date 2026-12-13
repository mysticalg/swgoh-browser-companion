// The original Gamma project samples these room textures as raw encoded bytes.
// Its translated programs already produce the source-domain RGB. Three's final
// linear-to-sRGB chunk is a second encoding for that path, not native lighting.
// Keep the renderer/standard character pipeline unchanged; adapt only this room.
export const MODERN_COLOR_POLICY = 'native-gamma-identity';
export const LEGACY_MODERN_COLOR_POLICY = 'legacy-three-srgb';
const active = new WeakMap();
const outputChunk = /#include\s*<colorspace_fragment>/g;
const nativeCoverage = new Set(['native-equations-engine-globals-unverified', 'source-texture-fallback-not-native-program', 'original-824-VS2-PS6-conditional-COLOR0-and-parent-output']);

function textures(material) {
  if (material.isShaderMaterial) return Object.values(material.uniforms || {}).map(uniform => uniform.value).filter(value => value?.isTexture);
  return [material.map, material.alphaMap].filter(value => value?.isTexture);
}

/** Source-matched Gamma presentation, NOT a global exposure/tone-map change.
 * The original active Home RTV/blit chain remains unobserved. This implements
 * the authored Gamma/raw-input branch and records that boundary explicitly.
 */
export function applyModernNativeColorPipeline(room, {THREE, mode = MODERN_COLOR_POLICY} = {}) {
  if (![MODERN_COLOR_POLICY, LEGACY_MODERN_COLOR_POLICY].includes(mode)) throw TypeError('Explicit Modern room color policy required');
  const root = room?.root;
  if (!root?.isObject3D || root.userData.nativeRoomVariant !== 'modern' || root.userData.sourceRoot !== 'env_home_pre'
    || !THREE || typeof THREE.NoColorSpace !== 'string') throw TypeError('Original Modern room and source texture color-space contract required');
  const existing = active.get(root);
  if (existing?.mode === mode) return existing;
  existing?.restore();
  const originals = new Map(), seen = new Set(), skipped = [];
  let translated = 0, fallback = 0, disposed = false;
  const prior = root.userData.nativeColorPipeline;
  if (mode === MODERN_COLOR_POLICY) root.traverse(node => {
    for (const material of Array.isArray(node.material) ? node.material : [node.material]) {
      if (!material || seen.has(material)) continue; seen.add(material);
      if (!material.userData.nativeMaterialId || !nativeCoverage.has(material.userData.coverage)) continue;
      if (textures(material).some(texture => texture.colorSpace !== THREE.NoColorSpace)) {
        skipped.push({material: material.userData.nativeMaterialId, reason: 'different-texture-color-domain'}); continue;
      }
      const original = {fragmentShader: material.fragmentShader, onBeforeCompile: material.onBeforeCompile,
        customProgramCacheKey: material.customProgramCacheKey, diagnostic: material.userData.nativeColorPipeline};
      if (material.isShaderMaterial && typeof material.fragmentShader === 'string' && material.fragmentShader.includes('colorspace_fragment')) {
        material.fragmentShader = material.fragmentShader.replace(outputChunk, '// Native Gamma-domain RGB: no additional encoding.'); translated++;
      } else if (material.isMeshBasicMaterial) {
        material.onBeforeCompile = function(program, renderer) {
          original.onBeforeCompile.call(this, program, renderer);
          program.fragmentShader = program.fragmentShader.replace(outputChunk, '// Raw native Gamma texture presentation: no additional encoding.');
        }; fallback++;
      } else {skipped.push({material: material.userData.nativeMaterialId, reason: 'unrecognized-room-program'}); continue;}
      material.customProgramCacheKey = function() {return original.customProgramCacheKey.call(this) + '|modern-native-gamma-identity-v1';};
      material.userData.nativeColorPipeline = {mode, inputDomain: 'original-raw-Gamma', nativeFinalTargetVerified: false};
      material.needsUpdate = true; originals.set(material, original);
    }
  });
  const describe = () => ({mode, sourceDomain: 'authored-Gamma/raw-texture', translatedMaterials: translated,
    fallbackMaterials: fallback, skipped: skipped.map(value => ({...value})), rendererColorSpaceChanged: false,
    exposureChanged: false, sourceEquationsChanged: false, nativeFinalTargetVerified: false, restored: disposed});
  root.userData.nativeColorPipeline = describe();
  const controller = {mode, describe, restore() {
    if (disposed) return; disposed = true;
    for (const [material, original] of originals) {
      material.fragmentShader = original.fragmentShader; material.onBeforeCompile = original.onBeforeCompile;
      material.customProgramCacheKey = original.customProgramCacheKey;
      if (original.diagnostic === undefined) delete material.userData.nativeColorPipeline;
      else material.userData.nativeColorPipeline = original.diagnostic;
      material.needsUpdate = true;
    }
    originals.clear();
    if (prior === undefined) delete root.userData.nativeColorPipeline; else root.userData.nativeColorPipeline = prior;
    if (active.get(root) === controller) active.delete(root);
  }};
  active.set(root, controller); return controller;
}
