const finite = value => typeof value === 'number' && Number.isFinite(value);
const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;

/** Authored display stage, not native Cantina navigation. Only measured native
 * world-space anatomy and inclusive static-pose radii determine spacing/order.
 */
export function layoutSchoolPhoto(records, {maxColumns = 16, gap = .65, rowGap = 1, tierRatio = .18} = {}) {
  if (!Array.isArray(records) || records.length > 1024 || !Number.isInteger(maxColumns) || maxColumns < 1 || maxColumns > 32
      || ![gap, rowGap, tierRatio].every(finite) || gap < 0 || rowGap < 0 || tierRatio < 0 || tierRatio > .5) throw new TypeError('Bounded measured school-photo layout required');
  const buckets = {light: [], center: [], dark: []}, seen = new Set();
  for (const row of records) {
    if (!row || typeof row.definition !== 'string' || seen.has(row.definition) || row.measured !== true || !finite(row.height) || row.height <= 0 || !finite(row.radius) || row.radius <= 0 || !['light', 'dark', 'neutral', 'unknown'].includes(row.side)) throw new TypeError('Unique verified anatomical height and inclusive radius required');
    seen.add(row.definition);buckets[row.side === 'light' ? 'light' : row.side === 'dark' ? 'dark' : 'center'].push(row);
  }
  const heights = records.map(row => row.height).sort((a, b) => a - b), median = heights.length ? heights[Math.floor(heights.length / 2)] : 3.5;
  const tierRise = median * tierRatio, groups = {}, placements = {};
  for (const [side, rows] of Object.entries(buckets)) {
    rows.sort((a, b) => a.height - b.height || compare(a.definition, b.definition));
    const columns = Math.max(1, Math.min(maxColumns, Math.ceil(Math.sqrt(rows.length * 1.5)))), ordered = [];
    let depth = 0, width = 0;
    for (let index = 0; index < rows.length; index += columns) {
      const line = rows.slice(index, index + columns), radius = Math.max(...line.map(row => row.radius));
      if (index) depth += radius + Math.max(...rows.slice(Math.max(0, index - columns), index).map(row => row.radius)) + rowGap;
      const lineWidth = line.reduce((sum, row) => sum + row.radius * 2, 0) + gap * (line.length - 1);let cursor = -lineWidth / 2;
      width = Math.max(width, lineWidth);
      for (const row of line) {ordered.push({definition: row.definition, side: row.side, x: cursor + row.radius, y: Math.floor(index / columns) * tierRise, z: -depth,
        row: Math.floor(index / columns), height: row.height, radius: row.radius});cursor += row.radius * 2 + gap;}
    }
    groups[side] = {side, width: Math.max(median, width), depth, rows: Math.ceil(rows.length / columns), count: rows.length, ordered};
  }
  const separation = median * 1.15, centerWidth = groups.center.width;
  groups.center.x = 0;groups.light.x = -centerWidth / 2 - separation - groups.light.width / 2;groups.dark.x = centerWidth / 2 + separation + groups.dark.width / 2;
  const min = [Math.min(...Object.values(groups).map(group => group.x - group.width / 2)), 0, -median],
    max = [Math.max(...Object.values(groups).map(group => group.x + group.width / 2)), 0, median];
  for (const group of Object.values(groups)) {
    for (const row of group.ordered) {
      const placed = {...row, x: row.x + group.x};placements[row.definition] = placed;
      min[0] = Math.min(min[0], placed.x - row.radius);max[0] = Math.max(max[0], placed.x + row.radius);
      min[2] = Math.min(min[2], placed.z - row.radius);max[2] = Math.max(max[2], placed.z + row.radius);max[1] = Math.max(max[1], placed.y + row.height);
    }
  }
  if (!records.length) max[1] = median;
  return {placements, groups: Object.fromEntries(Object.entries(groups).map(([key, {ordered, ...value}]) => [key, value])),
    bounds: {min, max}, tierRise, total: records.length};
}
