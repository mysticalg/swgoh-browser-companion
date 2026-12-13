import test from 'node:test';
import assert from 'node:assert/strict';
import {cantinaLabelKey, createCantinaHoverLabels} from '../cantina-custom-interactions/hover-labels.js';

function element() {
  const classes = new Set();
  const listeners = new Map();
  return {
    hidden: false,
    dataset: {},
    classList: {toggle(name, value) { value ? classes.add(name) : classes.delete(name); }, remove(name) { classes.delete(name); }, contains(name) { return classes.has(name); }},
    addEventListener(type, fn) { listeners.set(type, fn); },
    removeEventListener(type) { listeners.delete(type); },
    dispatch(type, event = {}) { listeners.get(type)?.(event); },
    contains() { return false; },
    get classes() { return classes; },
  };
}

function record(accountKey, instanceId) {
  const label = element();
  const line = {hidden: false, attributes: {}, setAttribute(name, value) { this.attributes[name] = value; }};
  return {element: label, line, anchor: {userData: {accountKey, instanceId}}};
}

test('label keys preserve account identity and instance identity', () => {
  assert.equal(cantinaLabelKey(record('A', 'one')), 'A:one');
  assert.equal(cantinaLabelKey({element: {dataset: {cantinaAccount: 'A'}}, anchor: {userData: {}}}), 'account:A');
  assert.equal(cantinaLabelKey({anchor: {userData: {actorId: 'one'}}}), 'actor:one');
});

test('all labels start hidden, hovering one actor reveals only that head label, and lines stay hidden', () => {
  const one = record('A', 'one'), two = record('A', 'two');
  const hover = createCantinaHoverLabels({records: [one, two]});
  hover.apply();
  assert.equal(one.element.hidden, true);
  assert.equal(two.element.hidden, true);
  hover.setHovered('A:one');
  assert.equal(one.element.hidden, false);
  assert.equal(one.element.dataset.hovered, 'true');
  assert(one.element.classes.has('cantina-hovered'));
  assert.equal(two.element.hidden, true);
  assert.equal(one.line.hidden, true);
  assert.equal(two.line.hidden, true);
  assert.equal(one.line.attributes['aria-hidden'], 'true');
  hover.clear();
  assert.equal(one.element.hidden, true);
  assert.equal(hover.hoveredKey, '');
});

test('placement and stale or unknown hover keys never leak a label', () => {
  const one = record('A', 'one'), two = record('A', 'two');
  const hover = createCantinaHoverLabels({records: [one, two], isPlaced: row => row !== two});
  hover.setHovered(one);
  assert.equal(one.element.hidden, false);
  hover.setHovered(two);
  assert.equal(one.element.hidden, true);
  assert.equal(two.element.hidden, true);
  hover.setHovered('A:missing');
  assert.deepEqual(hover.visibleKeys(), []);
});

test('pointer/focus binding can retain a visible label and clears on leave', () => {
  const one = record('A', 'one');
  const hover = createCantinaHoverLabels({records: [one]});
  const unbind = hover.bind(one);
  one.element.dispatch('pointerenter');
  assert.equal(one.element.hidden, false);
  one.element.dispatch('pointerleave', {});
  assert.equal(one.element.hidden, true);
  one.element.dispatch('focusin');
  assert.equal(one.element.hidden, false);
  unbind();
  one.element.dispatch('focusout');
  assert.equal(one.element.hidden, false);
  hover.dispose();
  assert.equal(one.element.hidden, true);
});

