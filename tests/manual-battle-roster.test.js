import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ManualRosterState, normalizeRosterProjection } from '../manual-battle/roster.js';

const native = {
  schema: 1,
  units: {
    ANAKINKNIGHT: { baseId: 'ANAKINKNIGHT', name: 'Jedi Knight Anakin', alignment: 'light', combatType: 1,
      categories: ['alignment_light', 'affiliation_jedi', 'role_attacker'], prefab: 'unit.char_anakinknight_pre',
      modelKind: 'anakin', portrait: '/assets/roster/tex.charui_anakinknight.webp',
      abilityReferences: [{ id: 'basicability_anakinknight', kind: 'basic' }], skillReferences: [{ id: 'basicskill_ANAKINKNIGHT' }] },
    AHSOKATANO: { baseId: 'AHSOKATANO', name: 'Ahsoka Tano', alignment: 'light', combatType: 1,
      categories: ['alignment_light', 'affiliation_jedi'], prefab: 'unit.char_ahsoka_pre', modelKind: 'ahsoka', portrait: null },
    GLREY: { baseId: 'GLREY', name: 'Rey', alignment: 'light', combatType: 1,
      categories: ['alignment_light', 'affiliation_resistance'], prefab: 'unit.char_glrey_pre', modelKind: null, portrait: '/assets/roster/rey.webp' },
    ASAJVENTRESS: { baseId: 'ASAJVENTRESS', name: 'Asajj Ventress', alignment: 'dark', combatType: 1,
      categories: ['alignment_dark', 'affiliation_nightsisters'], prefab: 'unit.char_ventress_pre', modelKind: 'ventress', portrait: null },
    DROIDEKA: { baseId: 'DROIDEKA', name: 'Droideka', alignment: 'dark', combatType: 1,
      categories: ['alignment_dark', 'affiliation_separatist', 'species_droid'], prefab: 'unit.char_droideka_pre', modelKind: 'droideka' },
    UNKNOWN_MODEL: { baseId: 'UNKNOWN_MODEL', name: 'Synthetic test character', alignment: 'light', combatType: 1,
      categories: ['alignment_light'], prefab: 'unit.char_synthetic_pre', modelKind: 'anakin', portrait: 'https://example.invalid/wrong.png' },
    NEUTRAL: { baseId: 'NEUTRAL', name: 'Neutral test', alignment: 'neutral', combatType: 1, categories: ['alignment_neutral'] },
    SHIP: { baseId: 'SHIP', name: 'Ship test', alignment: 'light', combatType: 2, categories: ['alignment_light'] },
    LIGHT5: { baseId: 'LIGHT5', name: 'Light 5', alignment: 'light', combatType: 1, categories: ['alignment_light'] },
    LIGHT6: { baseId: 'LIGHT6', name: 'Light 6', alignment: 'light', combatType: 1, categories: ['alignment_light'] },
  },
  missions: {
    'C01L:M01:N01:4:Mi01': { combatType: 1, supplied: false, requirements: [
      { maximumAllowedUnitQuantity: 5, minimumRequiredUnitQuantity: 1, minimumOwnedUnitQuantity: 1,
        minimumUnitLevel: 1, minimumUnitTier: 1, minimumUnitRarity: 8, minimumRelicTier: 1 },
      { categoryId: ['alignment_light'], matchType: 2 },
    ] },
    'C01D:M01:N01:4:Mi01': { combatType: 1, supplied: false, requirements: [{ categoryId: ['alignment_dark'], matchType: 2 }] },
  },
};

function unit(baseId, instanceId = baseId, overrides = {}) {
  return { instanceId, baseId, owned: true, level: 85, rarity: 7, gearTier: 12, relicTier: 1, ...overrides };
}
function projection(overrides = {}) {
  return { schema: 2, accountId: 'account-a', revision: 1, observedAt: '2026-12-13T00:00:00Z',
    source: 'Synthetic owner fixture, no real account', confirmedOwned: true,
    units: [unit('ANAKINKNIGHT'), unit('AHSOKATANO'), unit('GLREY'), unit('ASAJVENTRESS'), unit('DROIDEKA')], ...overrides };
}
function roster(data = native) { return new ManualRosterState({ nativeData: data }); }

test('normalization preserves exact owned identities, original stats/levels and independent native tier indices', () => {
  const input = projection({ units: [unit('ANAKINKNIGHT', 'original-instance', {
    definitionId: 'ANAKINKNIGHT:SEVEN_STAR',
    name: 'Wrong injected name', alignment: 'dark', categories: ['alignment_dark'], modelKind: 'ventress',
    stats: { source: 'Original owner stat snapshot', maxHealth: 1234.5, protection: 0, speed: 1, physicalDamage: 0 },
    abilities: [{ id: 'basicability_anakinknight', level: 0, tierIndex: -1, source: 'Original owner skill levels' },
      { id: 'unknown_original_reference', level: 8 }],
  })] });
  const before = structuredClone(input);
  const result = normalizeRosterProjection(input, native);
  assert.deepEqual(input, before);
  const row = result.units[0];
  assert.equal(row.instanceId, 'original-instance'); assert.equal(row.baseId, 'ANAKINKNIGHT');
  assert.equal(row.definitionId, 'ANAKINKNIGHT:SEVEN_STAR');
  assert.equal(row.name, 'Jedi Knight Anakin'); assert.equal(row.alignment, 'light'); assert.equal(row.modelKind, 'anakin');
  assert.equal(row.portrait, '/assets/roster/tex.charui_anakinknight.webp');
  assert.equal(row.stats.maxHealth, 1234.5); assert.equal(row.stats.protection, 0); assert.equal(row.stats.physicalDamage, 0);
  assert.equal(row.stats.specialDamage, null);
  assert.deepEqual(row.abilities.map(a => [a.level, a.tierIndex, a.referenceKnown]), [[0, -1, true], [8, null, false]]);
  result.units[0].stats.maxHealth = 2; result.units[0].categories.push('wrong');
  assert.deepEqual(input, before); assert.equal(native.units.ANAKINKNIGHT.categories.length, 3);
});

test('optional original data remains unknown and exact missing models never substitute a different character', () => {
  const result = normalizeRosterProjection(projection({ units: [unit('UNKNOWN_MODEL'), unit('NO_METADATA'), unit('GLREY'), unit('NEUTRAL'), unit('SHIP')] }), native);
  assert.equal(result.units[0].modelKind, null); assert.equal(result.units[0].portrait, null);
  assert.equal(result.units[1].alignment, 'unknown'); assert.equal(result.units[1].nativeKnown, false);
  assert.equal(result.units[1].selectable, false); assert.equal(result.units[2].modelKind, null);
  assert.equal(result.units[3].selectable, false); assert.equal(result.units[4].selectable, false);
  const absent = normalizeRosterProjection(projection({ units: [{ instanceId: 'bare', baseId: 'ANAKINKNIGHT', owned: true }] }), native).units[0];
  assert.equal(absent.definitionId, null); assert.equal(absent.stats, null); assert.equal(absent.level, null); assert.equal(absent.relicTier, null);
  assert.deepEqual(absent.abilities, []); assert.equal(normalizeRosterProjection(null, native), null);
});

test('invalid ownership, variants, duplicates, fields and bounded projections fail closed without untrusted strings in errors', () => {
  const invalid = [
    projection({ confirmedOwned: false }), projection({ schema: 1 }), projection({ revision: -1 }), projection({ observedAt: 'invalid' }),
    projection({ units: [unit('ANAKINKNIGHT', 'one', { owned: false })] }),
    projection({ units: [unit('ANAKINKNIGHT', 'one'), unit('AHSOKATANO', 'one')] }),
    projection({ units: [unit('ANAKINKNIGHT', 'one'), unit('ANAKINKNIGHT', 'two')] }),
    projection({ units: [unit('ANAKINKNIGHT', 'one', { definitionId: 'GLREY:SEVEN_STAR' })] }),
    projection({ units: [unit('ANAKINKNIGHT', 'one', { stats: { maxHealth: 5 } })] }),
    projection({ units: [unit('ANAKINKNIGHT', 'one', { stats: { source: 'snapshot', maxHealth: 0 } })] }),
    projection({ units: [unit('ANAKINKNIGHT', 'one', { stats: { source: 'snapshot', speed: Infinity } })] }),
    projection({ units: [unit('ANAKINKNIGHT', 'one', { stats: { source: 'snapshot', protection: -1 } })] }),
    projection({ units: [unit('ANAKINKNIGHT', 'one', { abilities: [{ id: 'move', level: 1 }, { id: 'move', level: 2 }] })] }),
    projection({ units: [unit('ANAKINKNIGHT', 'one', { abilities: [{ id: 'move', tierIndex: 65 }] })] }),
    projection({ units: [unit('ANAKINKNIGHT', 'one', { abilities: [{ id: 'move', tierIndex: -2 }] })] }),
    projection({ units: Array.from({ length: 513 }, (_, i) => unit(`UNIT_${i}`)) }),
  ];
  for (const input of invalid) assert.throws(() => normalizeRosterProjection(input, native));
  assert.throws(() => normalizeRosterProjection(projection({ accountId: 'PRIVATE_INPUT\n' }), native), error => !error.message.includes('PRIVATE_INPUT'));
  const contradictory = structuredClone(native); contradictory.units.ANAKINKNIGHT.categories = ['alignment_dark'];
  assert.throws(() => normalizeRosterProjection(projection(), contradictory), /evidence disagrees/);
});

test('squad selection uses exact instance IDs, original selection order and native Light/Dark sides', () => {
  const state = roster(); state.update(projection());
  assert.equal(state.snapshot().selectionValid, false);
  state.toggle('AHSOKATANO'); state.toggle('ANAKINKNIGHT');
  assert.deepEqual(state.selectedUnits().map(u => u.instanceId), ['AHSOKATANO', 'ANAKINKNIGHT']);
  assert.throws(() => state.toggle('ASAJVENTRESS'), /native side/);
  assert.throws(() => state.toggle('ANAKINKNIGHT:SEVEN_STAR'), /native side/);
  const copy = state.selectedUnits(); copy[0].baseId = 'wrong';
  assert.equal(state.selectedUnits()[0].baseId, 'AHSOKATANO');
  state.setAlignment('dark'); assert.deepEqual(state.selectedUnits(), []);
  assert.deepEqual(state.snapshot().units.map(u => u.baseId), ['ASAJVENTRESS', 'DROIDEKA']);
  state.toggle('DROIDEKA'); state.toggle('ASAJVENTRESS'); state.toggle('DROIDEKA');
  assert.deepEqual(state.snapshot().selected, ['ASAJVENTRESS']);
  assert.throws(() => state.setAlignment('neutral'), /Light Side or Dark Side/);
});

test('five-unit cap rejects a sixth without replacing or reordering existing selection', () => {
  const state = roster(); state.update(projection({ units: ['ANAKINKNIGHT', 'AHSOKATANO', 'GLREY', 'UNKNOWN_MODEL', 'LIGHT5', 'LIGHT6'].map(base => unit(base)) }));
  for (const id of ['LIGHT5', 'AHSOKATANO', 'GLREY', 'UNKNOWN_MODEL', 'ANAKINKNIGHT']) state.toggle(id);
  const before = state.snapshot(); assert.equal(before.selectionValid, true);
  assert.throws(() => state.toggle('LIGHT6'), /at most five/); assert.deepEqual(state.snapshot(), before);
});

test('account switches, expected-scope guards and disconnect prevent selection or revision leakage', () => {
  const state = roster(); state.update(projection()); state.toggle('ANAKINKNIGHT');
  const accountA = state.snapshot();
  assert.throws(() => state.update(projection({ accountId: 'account-b' }), { expectedAccountId: 'account-a' }), /expected account/);
  assert.deepEqual(state.snapshot(), accountA);
  state.update(projection({ accountId: 'account-b', units: [unit('ANAKINKNIGHT', 'b-instance')] }), { expectedAccountId: 'account-b' });
  assert.deepEqual(state.snapshot().selected, []); assert.equal(state.snapshot().accountId, 'account-b');
  assert.throws(() => state.toggle('ANAKINKNIGHT'), /native side/);
  state.toggle('b-instance');
  assert.throws(() => state.clear({ expectedAccountId: 'account-a' }), /expected account/);
  state.clear({ expectedAccountId: 'account-b' }); assert.equal(state.snapshot().projection, null); assert.deepEqual(state.selectedUnits(), []);
  assert.throws(() => state.update(projection({ accountId: 'account-b', revision: 0, units: [unit('ANAKINKNIGHT', 'b-instance')] })), /Stale/);
  state.update(projection()); assert.deepEqual(state.snapshot().selected, []);
  state.clear(); state.clear(); assert.equal(state.snapshot().accountId, null);
});

test('same-account revisions are atomic, reject stale/equal changes and reconcile removed owned units', () => {
  const state = roster(); const first = projection(); state.update(first); state.toggle('ANAKINKNIGHT'); state.toggle('AHSOKATANO');
  const before = state.snapshot(); state.update(first); assert.deepEqual(state.snapshot(), before);
  assert.throws(() => state.update(projection({ revision: 0 })), /Stale/); assert.deepEqual(state.snapshot(), before);
  const changed = projection(); changed.units[0].level = 84;
  assert.throws(() => state.update(changed), /without a new revision/); assert.deepEqual(state.snapshot(), before);
  state.update(projection({ revision: 2, units: [unit('AHSOKATANO'), unit('GLREY')] }));
  assert.deepEqual(state.snapshot().selected, ['AHSOKATANO']); assert.equal(state.snapshot().revision, 2);
  first.units[0].level = 1; assert.equal(state.snapshot().projection.units[0].level, 85);
});

test('eligibility checks native categories, quantities, mandatory slots and provided original progression only', () => {
  const data = structuredClone(native);
  data.missions.required = { combatType: 1, requirements: [{ categoryId: ['alignment_light', 'affiliation_jedi'], matchType: 1,
    maximumAllowedUnitQuantity: 2, minimumRequiredUnitQuantity: 2, minimumUnitLevel: 80, minimumUnitTier: 12,
    minimumUnitRarity: 7, minimumRelicTier: 1, mandatoryRosterUnit: [{ id: 'ANAKINKNIGHT', slot: 0 }] }] };
  const state = roster(data); state.update(projection()); state.toggle('ANAKINKNIGHT'); state.toggle('AHSOKATANO');
  const eligible = state.eligibility('required'); assert.equal(eligible.status, 'eligible-for-known-rules');
  assert.equal(eligible.accountEligibility, 'unknown'); assert.equal(eligible.nativePlayable, false);
  assert.equal(state.eligibility('C01D:M01:N01:4:Mi01').status, 'ineligible');
  state.toggle('ANAKINKNIGHT'); state.toggle('ANAKINKNIGHT');
  assert.ok(state.eligibility('required').blockers.some(message => message.includes('wrong native slot')));
  state.toggle('ANAKINKNIGHT'); state.toggle('GLREY');
  assert.ok(state.eligibility('required').blockers.some(message => message.includes('category')));
  assert.equal(state.eligibility('unknown-mission').status, 'unknown');
});

test('unverified native constraints and missing original values remain unknown, rarity8 never fabricates seven stars', () => {
  const data = structuredClone(native);
  data.missions.special = { combatType: 1, requirements: [{ minimumUnitRarity: 7, minimumUnitLevel: 50,
    minimumRelicTier: 2, minimumGalacticPower: 1000, legendLimit: 1, bigUnitLimit: 1 }] };
  const state = roster(data); state.update(projection({ units: [unit('ANAKINKNIGHT', 'one', { level: null, rarity: 8, relicTier: null })] })); state.toggle('one');
  const report = state.eligibility('special');
  assert.equal(report.status, 'unknown'); assert.equal(report.blockers.length, 0);
  assert.ok(report.unknown.some(message => message.includes('rarity')));
  assert.ok(report.unknown.some(message => message.includes('minimumGalacticPower')));
  assert.ok(report.unknown.some(message => message.includes('legendLimit')));
  const noMinimum = state.eligibility('C01L:M01:N01:4:Mi01');
  assert.ok(noMinimum.unknown.some(message => message.includes('level')));
});

test('native metadata and snapshots are detached; there is no account discovery or persistence', () => {
  const data = structuredClone(native); const state = roster(data);
  data.units.ANAKINKNIGHT.alignment = 'dark';
  state.update(projection()); assert.equal(state.snapshot().units[0].alignment, 'light');
  const view = state.snapshot(); view.projection.units.splice(0); view.units[0].categories.push('wrong'); view.selected.push('wrong');
  assert.equal(state.snapshot().projection.units.length, 5); assert.deepEqual(state.snapshot().selected, []);
  assert.equal(state.snapshot().units[0].categories.length, 3);
});

test('exact definition categories override variants; missing definitions use only common native categories', () => {
  const data = structuredClone(native);
  data.units.VARIANT = { baseId: 'VARIANT', name: 'Variant test', alignment: 'light', combatType: 1,
    categories: ['alignment_light', 'affiliation_jedi', 'forbidden'], commonCategories: ['alignment_light'],
    variantDifferences: ['categories'], categoryVariants: {
      'VARIANT:ONE_STAR': ['alignment_light', 'affiliation_jedi', 'forbidden'],
      'VARIANT:SEVEN_STAR': ['alignment_light', 'affiliation_republic'],
    } };
  data.missions.jedi = { combatType: 1, requirements: [{ categoryId: ['affiliation_jedi'], matchType: 2 }] };
  data.missions.exclude = { combatType: 1, requirements: [{ excludeCategoryId: ['forbidden'] }] };
  let state = roster(data); state.update(projection({ units: [unit('VARIANT', 'variant', { definitionId: 'VARIANT:SEVEN_STAR' })] })); state.toggle('variant');
  assert.deepEqual(state.selectedUnits()[0].categories, ['alignment_light', 'affiliation_republic']);
  assert.equal(state.selectedUnits()[0].categoryEvidence, 'exact-definition');
  assert.equal(state.eligibility('jedi').status, 'ineligible'); assert.equal(state.eligibility('exclude').status, 'eligible-for-known-rules');
  state = roster(data); state.update(projection({ units: [unit('VARIANT', 'variant')] })); state.toggle('variant');
  assert.deepEqual(state.selectedUnits()[0].categories, ['alignment_light']);
  assert.equal(state.selectedUnits()[0].categoriesExact, false);
  assert.equal(state.eligibility('jedi').status, 'unknown'); assert.equal(state.eligibility('exclude').status, 'unknown');
  assert.equal(state.eligibility('C01L:M01:N01:4:Mi01').status, 'eligible-for-known-rules');
});

test('all installed native character identities normalize without truncation; original input and expanded output have independent bounds', () => {
  const actual = JSON.parse(readFileSync(new URL('../assets/manual-battle/roster-native.json', import.meta.url)));
  const bases = Object.keys(actual.units);
  assert.equal(bases.length, 459);
  const input = projection({ units: bases.map((baseId, index) => ({ instanceId: `synthetic-owned-${index}`, baseId, owned: true })) });
  const output = normalizeRosterProjection(input, actual);
  assert.equal(output.units.length, 459); assert.deepEqual(output.units.map(u => u.baseId), bases);
  assert.ok(new TextEncoder().encode(JSON.stringify(output)).byteLength < 4 * 1024 * 1024);
  assert.ok(output.units.filter(u => u.portrait !== null).every(u => /^\/assets\/roster\/[A-Za-z0-9_.-]+\.webp$/.test(u.portrait)));
  assert.throws(() => normalizeRosterProjection({ ...input, ignoredOversize: 'x'.repeat(512 * 1024) }, actual), /Original roster projection/);
  const huge = structuredClone(native); huge.units.ANAKINKNIGHT.abilityReferences = [{ id: 'x', hugeMetadata: 'x'.repeat(4 * 1024 * 1024) }];
  assert.throws(() => normalizeRosterProjection(projection({ units: [unit('ANAKINKNIGHT')] }), huge), /Normalized roster projection/);
});
