/** Optional provider-supplied native/derived LODs. No proxy generation and no
 * cross-character swap: the same exact source model/pose must back every level.
 */
export function verifiedRosterLodLevels(lease) {
  if (lease.lods === undefined) return [];
  if (!Array.isArray(lease.lods) || lease.lods.length > 3) throw TypeError('At most three verified roster LOD levels');
  const seen = new Set([lease.object]);let previous = 0;
  return lease.lods.map(level => {
    if (level?.verified !== true || level.baked !== true || level.definition !== lease.definition
        || level.sourceModelSha256 !== lease.modelSha256 || level.poseSha256 !== lease.pose.sha256
        || !level.object?.isObject3D || level.object.parent || seen.has(level.object)
        || typeof level.provenance !== 'string' || !level.provenance || level.provenance.length > 1024
        || !Number.isFinite(level.distanceInHeights) || level.distanceInHeights <= previous || level.distanceInHeights > 1000) throw TypeError('Exact native model/pose LOD identity and increasing distance required');
    seen.add(level.object);previous = level.distanceInHeights;return {object: level.object, distanceInHeights: level.distanceInHeights};
  });
}
