import {publishedModelUrls, publishedAnimationUrls} from '../roster-models.js';

/** Enumerates the WHOLE exact native catalogue without loading any GLB/clip. */
export function enumerateRosterModelCoverage({catalogue, bindings, manifest, baseURL}) {
  if (!catalogue?.units || !bindings?.units || !baseURL) throw new TypeError('Native UnitDef bindings/manifest required');
  const models = publishedModelUrls(manifest, baseURL), poses = publishedAnimationUrls(manifest, baseURL);
  return Object.entries(catalogue.units).filter(([, meta]) => meta.type === 1).map(([definition]) => {
    const key = bindings.units[definition], row = manifest?.models?.[key], modelURL = models.get(key), poseURL = poses.get(key);
    return {definition, modelKey: key || null, modelAvailable: Boolean(modelURL), poseSidecarAvailable: Boolean(poseURL),
      modelURL: modelURL || null, poseURL: poseURL || null, modelSha256: modelURL ? row.sha256 : null,
      poseSha256: poseURL ? row.animation.sha256 : null,
      reason: !key ? 'exact-unit-model-binding-unavailable' : !modelURL ? 'exact-model-file-unavailable' : !poseURL ? 'native-idle-sidecar-unavailable' : 'source-pose-scale-anatomy-validation-required'};
  }).sort((a, b) => a.definition < b.definition ? -1 : a.definition > b.definition ? 1 : 0);
}
