import test from 'node:test';
import assert from 'node:assert/strict';
import {measureReferenceFootSpacing} from './fixtures/roster-room/reference-foot-spacing.js';

const entry = (x, min, max) => ({side: 'light', placement: {x, row: 0},
  photoPacking: {feetWorld: {min: [min, 0, 0], max: [max, 1, 1]}}});

test('offset native origins cannot turn disjoint world-space feet into a reported overlap', () => {
  const result = measureReferenceFootSpacing({entries: [entry(0, 1.2, 2.2), entry(2, -2, -1)]});
  assert.equal(result.adjacentReferenceFootPairs, 1);
  assert.equal(result.negativeReferenceFeetXPairs, 0);
  assert.ok(Math.abs(result.minReferenceFootXGap - .2) < 1e-12);
});

test('actual overlapping foot intervals are still reported with offset native origins', () => {
  const result = measureReferenceFootSpacing({entries: [entry(0, .8, 1.6), entry(2, -2, -1)]});
  assert.equal(result.negativeReferenceFeetXPairs, 1);
  assert.ok(Math.abs(result.minReferenceFootXGap + .2) < 1e-12);
});
