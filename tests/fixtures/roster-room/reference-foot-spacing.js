export function measureReferenceFootSpacing(state) {
  const rows = new Map();
  for (const entry of state.entries) {
    if (!entry.photoPacking) continue;
    const key = entry.side + ':' + entry.placement.row;
    if (!rows.has(key)) rows.set(key, []);
    rows.get(key).push(entry);
  }
  const left = entry => entry.placement.x + entry.photoPacking.feetWorld.min[0];
  const right = entry => entry.placement.x + entry.photoPacking.feetWorld.max[0];
  const gaps = [];
  for (const row of rows.values()) {
    // Native model origins need not be centered on their feet. Compare the
    // actual world-space intervals, in physical left-to-right order.
    row.sort((a, b) => left(a) - left(b));
    for (let index = 1; index < row.length; index++) gaps.push(left(row[index]) - right(row[index - 1]));
  }
  gaps.sort((a, b) => a - b);
  return {adjacentReferenceFootPairs: gaps.length, minReferenceFootXGap: gaps[0],
    medianReferenceFootXGap: gaps[Math.floor(gaps.length / 2)],
    negativeReferenceFeetXPairs: gaps.filter(gap => gap < -1e-8).length};
}
