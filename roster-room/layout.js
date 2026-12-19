const finite = value => typeof value === 'number' && Number.isFinite(value);
const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;

/** Authored display stage, not native Cantina navigation. Only measured native
 * world-space anatomy and inclusive static-pose radii determine spacing/order.
 */
export function layoutSchoolPhoto(records, {maxColumns = 16, gap = 0, rowGap = .22, tierRatio = .18} = {}) {
  if (!Array.isArray(records) || records.length > 1024 || !Number.isInteger(maxColumns) || maxColumns < 1 || maxColumns > 32
      || ![gap, rowGap, tierRatio].every(finite) || gap < 0 || rowGap < 0 || tierRatio < 0 || tierRatio > .5) throw new TypeError('Bounded measured school-photo layout required');
  const buckets = {light: [], center: [], dark: []}, seen = new Set();
  for (const row of records) {
    if (!row || typeof row.definition !== 'string' || seen.has(row.definition) || row.measured !== true || !finite(row.height) || row.height <= 0 || !finite(row.radius) || row.radius <= 0 || !['light', 'dark', 'neutral', 'unknown'].includes(row.side)) throw new TypeError('Unique verified anatomical height and inclusive radius required');
    if (row.bounds && (!Array.isArray(row.bounds.min) || !Array.isArray(row.bounds.max) || row.bounds.min.length !== 3 || row.bounds.max.length !== 3 || !row.bounds.min.every(finite) || !row.bounds.max.every(finite) || row.bounds.min.some((v, i) => v > row.bounds.max[i]))) throw new TypeError('Finite exact posed source bounds required');
    if(row.bodyBounds && (row.bodyBounds.verified!==true || !Array.isArray(row.bodyBounds.min) || !Array.isArray(row.bodyBounds.max) || row.bodyBounds.min.length!==3 || row.bodyBounds.max.length!==3 || !row.bodyBounds.min.every(finite) || !row.bodyBounds.max.every(finite) || row.bodyBounds.min.some((v,i)=>v>row.bodyBounds.max[i])))throw new TypeError('Verified measured body bounds required');
    seen.add(row.definition);buckets[row.side === 'light' ? 'light' : row.side === 'dark' ? 'dark' : 'center'].push(row);
  }
  const heights = records.map(row => row.height).sort((a, b) => a - b), median = heights.length ? heights[Math.floor(heights.length / 2)] : 3.5;
  const tierRise = median * tierRatio, groups = {}, placements = {}, originals = new Map(records.map(row => [row.definition, row]));
  for (const [side, rows] of Object.entries(buckets)) {
    rows.sort((a, b) => a.height - b.height || compare(a.definition, b.definition));
    const columns = Math.max(1, Math.min(maxColumns, Math.ceil(Math.sqrt(rows.length * 1.5)))), ordered = [];
    let depth = 0, width = 0, previousBack = null;
    for (let index = 0; index < rows.length; index += columns) {
      // Proven body geometry controls side contact; all held prop geometry is
      // still rendered and reserved in front/back rows and camera framing.
      // Unknown/mixed geometry remains included by the source provider.
      const line = rows.slice(index, index + columns).map(row => ({...row, envelope: row.bounds ? {
        minX: row.bodyBounds?.min[0] ?? row.bounds.min[0], maxX: row.bodyBounds?.max[0] ?? row.bounds.max[0], minZ: row.bounds.min[2], maxZ: row.bounds.max[2], source: row.bodyBounds ? 'verified-body-side-full-prop-depth' : 'inclusive-posed-bounds',
      } : {minX: -row.radius, maxX: row.radius, minZ: -row.radius, maxZ: row.radius, source: 'inclusive-radius'}}));
      const front = Math.max(...line.map(row => row.envelope.maxZ)), back = Math.min(...line.map(row => row.envelope.minZ));
      if (previousBack !== null) depth = front - previousBack + rowGap;
      previousBack = -depth + back;
      const lineWidth = line.reduce((sum, row) => sum + row.envelope.maxX - row.envelope.minX, 0) + gap * (line.length - 1);
      // Alternate rows by a measured quarter-cell, preserving height ordering.
      // Radius-only callers retain their historical centered geometry.
      const stagger = Math.floor(index / columns) % 2 && line.every(row => row.bounds) ? lineWidth / line.length * .25 : 0;
      let cursor = -lineWidth / 2 + stagger;
      width = Math.max(width, lineWidth + stagger * 2);
      for (const row of line) {ordered.push({definition: row.definition, side: row.side, x: cursor - row.envelope.minX, y: Math.floor(index / columns) * tierRise, z: -depth,
        row: Math.floor(index / columns), height: row.height, radius: row.radius, envelope: row.envelope});cursor += row.envelope.maxX - row.envelope.minX + gap;}
    }
    groups[side] = {side, width: rows.length ? Math.max(median, width) : 0, depth, rows: Math.ceil(rows.length / columns), count: rows.length, ordered};
  }
  const separation = median * .65, centerWidth = groups.center.width;
  groups.center.x = 0;groups.light.x = -centerWidth / 2 - separation - groups.light.width / 2;groups.dark.x = centerWidth / 2 + separation + groups.dark.width / 2;
  const min = [Math.min(...Object.values(groups).map(group => group.x - group.width / 2)), 0, -median],
    max = [Math.max(...Object.values(groups).map(group => group.x + group.width / 2)), 0, median];
  for (const group of Object.values(groups)) {
    for (const row of group.ordered) {
      const placed = {...row, x: row.x + group.x};placements[row.definition] = placed;
      min[0] = Math.min(min[0], placed.x + row.envelope.minX);max[0] = Math.max(max[0], placed.x + row.envelope.maxX);
      min[2] = Math.min(min[2], placed.z + row.envelope.minZ);max[2] = Math.max(max[2], placed.z + row.envelope.maxZ);max[1] = Math.max(max[1], placed.y + row.height);
      const bounds = originals.get(row.definition).bounds;
      if (bounds) for (let axis = 0; axis < 3; axis++) {const origin = [placed.x, placed.y, placed.z][axis];min[axis] = Math.min(min[axis], origin + bounds.min[axis]);max[axis] = Math.max(max[axis], origin + bounds.max[axis]);}
    }
  }
  if (!records.length) max[1] = median;
  return {placements, groups: Object.fromEntries(Object.entries(groups).map(([key, {ordered, ...value}]) => [key, value])),
    bounds: {min, max}, tierRise, total: records.length};
}


/** Same authored camera direction/FOV/margins as view.fitCamera. Only body
 * height is scored; source bounds still reserve every visible weapon/prop.
 * The scalar is projected anatomy, not a guessed facial/head pixel count.
 */
export function measureSchoolPhotoFraming(layout, {width, height}) {
  if (!finite(width) || !finite(height) || width <= 0 || height <= 0 || width > 32768 || height > 32768 || !layout?.bounds) throw new TypeError('Finite photo viewport required');
  const b = layout.bounds, center = b.min.map((v, i) => (v + b.max[i]) / 2), cosine = 1 / Math.hypot(1, .47), sine = .47 * cosine, tangent = Math.tan(Math.PI / 10);
  let distance = 5;
  for (const x of [b.min[0], b.max[0]]) for (const y of [b.min[1] - .4, b.max[1] + .7]) for (const z of [b.min[2], b.max[2]]) {
    const dx = x - center[0], dy = y - center[1], dz = z - center[2], py = dy * cosine - dz * sine, pz = dy * sine + dz * cosine;
    distance = Math.max(distance, Math.abs(dx) / (tangent * width / height * .86) + pz, Math.abs(py) / (tangent * .76) + pz);
  }
  distance += 1;
  function screenY(y, z) {const dy = y - center[1], dz = z - center[2];return (1 - (dy * cosine - dz * sine) / (tangent * (distance - dy * sine - dz * cosine))) * height / 2;}
  const pixels = [], screen = [];
  for (const p of Object.values(layout.placements)) {const sole = screenY(p.y, p.z), head = screenY(p.y + p.height, p.z);pixels.push(Math.abs(head - sole));screen.push(sole, head);}
  pixels.sort((a, b) => a - b);
  return {medianBodyPixels: pixels.length ? pixels[Math.floor(pixels.length / 2)] : 0, minBodyPixels: pixels[0] ?? 0,
    bodyBand: screen.length ? [Math.min(...screen), Math.max(...screen)] : [height / 2, height / 2], distance};
}

/** Bounded deterministic choice of measured rows for the actual viewport.
 * No body is scaled/cropped/dropped. A 1% previous-choice band limits column
 * jitter from tiny resizes; order/identity/spacing remain layoutSchoolPhoto's.
 */
export function layoutResponsiveSchoolPhoto(records, {width, height, previousColumns, maxColumns = 16, ...options} = {}) {
  if (!Number.isInteger(maxColumns) || maxColumns < 4 || maxColumns > 32 || previousColumns !== undefined && (!Number.isInteger(previousColumns) || previousColumns < 4 || previousColumns > maxColumns)) throw new TypeError('Bounded responsive photo columns required');
  const candidates = [];
  for (let columns = maxColumns; columns >= 4; columns--) {const layout = layoutSchoolPhoto(records, {...options, maxColumns: columns});candidates.push({layout, columns, ...measureSchoolPhotoFraming(layout, {width, height})});}
  let best = candidates[0];for (const row of candidates) if (row.medianBodyPixels > best.medianBodyPixels * 1.000001) best = row;
  const previous = candidates.find(row => row.columns === previousColumns);if (previous && previous.medianBodyPixels >= best.medianBodyPixels * .99) best = previous;
  return {...best.layout, framing: {columns: best.columns, width, height, medianBodyPixels: best.medianBodyPixels, bodyBand: best.bodyBand, distance: best.distance}};
}
