import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import {layoutSchoolPhoto, layoutResponsiveSchoolPhoto, measureSchoolPhotoFraming} from '../roster-room/layout.js';

const records = Array.from({length: 214}, (_, i) => ({definition: `UNIT_${String(i).padStart(3, '0')}`, measured: true,
  side: i < 124 ? 'light' : i === 124 ? 'neutral' : 'dark', height: .7 + i % 21 * .065, radius: .35 + i % 9 * .035}));

test('responsive measured rows improve full-photo anatomy pixels without changing identities, species heights or side order', () => {
  const original = structuredClone(records), results = [];
  for (const viewport of [{width: 746, height: 620}, {width: 1686, height: 1080}, {width: 390, height: 740}]) {
    const baseline = layoutSchoolPhoto(records), after = layoutResponsiveSchoolPhoto(records, viewport);
    const before = measureSchoolPhotoFraming(baseline, viewport);
    assert.ok(after.framing.medianBodyPixels >= before.medianBodyPixels * 1.05);
    assert.deepEqual(Object.keys(after.placements).sort(), records.map(r => r.definition).sort());
    for (const row of records) {assert.equal(after.placements[row.definition].height, row.height);assert.equal(after.placements[row.definition].radius, row.radius);}
    for (const a of Object.values(after.placements)) for (const b of Object.values(after.placements)) {
      if (a.side === b.side && a.row < b.row) assert.ok(a.height <= b.height);
      if (a.definition !== b.definition) assert.ok(Math.hypot(a.x - b.x, a.z - b.z) >= a.radius + b.radius - 1e-9);
    }
    assert.ok(Object.values(after.placements).filter(r => r.side === 'light').every(r => r.x < 0));
    assert.ok(Object.values(after.placements).filter(r => r.side === 'dark').every(r => r.x > 0));
    assert.equal(after.placements.UNIT_124.x, 0);results.push(after.framing.columns);
  }
  assert.ok(results[2] <= results[0]);assert.deepEqual(records, original);
});

test('source prop bounds are reserved while only anatomical height is scored', () => {
  const rows = records.map(row => ({...row, bounds: {min: [-row.radius, -.01, -row.radius], max: [row.radius, row.height + .6, row.radius]}}));
  const room = layoutResponsiveSchoolPhoto(rows, {width: 746, height: 620});
  for (const row of rows) assert.ok(room.bounds.max[1] >= room.placements[row.definition].y + row.height + .6);
  assert.deepEqual(rows.map(row => room.placements[row.definition].height), records.map(row => row.height));
});

test('pure framing estimate matches the actual Three camera projection rather than screen-aspect heuristics', () => {
  const width = 746, height = 620, layout = layoutSchoolPhoto(records, {maxColumns: 8}), result = measureSchoolPhotoFraming(layout, {width, height});
  const center = new THREE.Vector3(...layout.bounds.min).add(new THREE.Vector3(...layout.bounds.max)).multiplyScalar(.5), direction = new THREE.Vector3(0, .47, 1).normalize();
  const camera = new THREE.PerspectiveCamera(36, width / height, .1, 1000);camera.position.copy(center).addScaledVector(direction, result.distance);camera.lookAt(center);camera.updateMatrixWorld(true);
  const pixels = Object.values(layout.placements).map(p => Math.abs(new THREE.Vector3(p.x, p.y, p.z).project(camera).y - new THREE.Vector3(p.x, p.y + p.height, p.z).project(camera).y) * height / 2).sort((a, b) => a - b);
  assert.ok(Math.abs(pixels[Math.floor(pixels.length / 2)] - result.medianBodyPixels) < 1e-10);
});

test('choices are deterministic under shuffled arrivals and stable across small resize changes', () => {
  const first = layoutResponsiveSchoolPhoto(records, {width: 746, height: 620});
  assert.deepEqual(first, layoutResponsiveSchoolPhoto([...records].reverse(), {width: 746, height: 620}));
  const next = layoutResponsiveSchoolPhoto(records, {width: 748, height: 620, previousColumns: first.framing.columns});
  assert.equal(next.framing.columns, first.framing.columns);
  assert.equal(layoutResponsiveSchoolPhoto([], {width: 746, height: 620}).total, 0);
});

test('invalid viewport, bounds and unbounded column requests fail without mutating source records', () => {
  for (const viewport of [{width: 0, height: 620}, {width: NaN, height: 620}, {width: 400, height: Infinity}, {width: 746, height: 620, maxColumns: 1024}, {width: 746, height: 620, previousColumns: -1}]) assert.throws(() => layoutResponsiveSchoolPhoto(records, viewport));
  assert.throws(() => layoutResponsiveSchoolPhoto([{...records[0], bounds: {min: [0, 1, 0], max: [0, 0, 0]}}], {width: 746, height: 620}));
});
