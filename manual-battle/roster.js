// Owner-fed, read-only roster projection and detached manual squad selection.
// No account discovery, transport, persistence, timers, unlocks or job controls.
const SIDES = new Set(['light', 'dark']);
const BASE_ID = /^[A-Z0-9_]{1,128}$/;
const DEFINITION_ID = /^[A-Z0-9_]+(?::[A-Z0-9_]+)*$/;
const REFERENCE_ID = /^[A-Za-z0-9_.:-]{1,192}$/;
const STAT_KEYS = ['maxHealth', 'protection', 'speed', 'physicalDamage', 'specialDamage'];
const MAX_ORIGINAL_PROJECTION_BYTES = 512 * 1024;
const MAX_NORMALIZED_PROJECTION_BYTES = 4 * 1024 * 1024;
const MAX_ACCOUNT_WATERMARKS = 64;
const EXACT_MODELS = Object.freeze({
  ANAKINKNIGHT: ['anakin', 'unit.char_anakinknight_pre'],
  AHSOKATANO: ['ahsoka', 'unit.char_ahsoka_pre'],
  ASAJVENTRESS: ['ventress', 'unit.char_ventress_pre'],
  DROIDEKA: ['droideka', 'unit.char_droideka_pre'],
});

function fail(message) { throw Error(message); }
function text(value, maximum, label) {
  if (typeof value !== 'string' || !value.trim() || value.length > maximum || /[\u0000-\u001f\u007f]/.test(value)) fail(`Invalid ${label}`);
  return value;
}
function optionalInteger(value, minimum, maximum, label) {
  if (value == null) return null;
  if (!Number.isSafeInteger(value) || value < minimum || value > maximum) fail(`Invalid ${label}`);
  return value;
}
function localPortrait(value) {
  return typeof value === 'string' && value.length <= 256 && /^\/assets\/roster\/[A-Za-z0-9_.-]+\.webp$/.test(value) ? value : null;
}
function boundJson(value, maximum, label) {
  let serialized;
  try { serialized = JSON.stringify(value); } catch { fail(`Invalid ${label}`); }
  if (typeof serialized !== 'string' || serialized.length > maximum || new TextEncoder().encode(serialized).byteLength > maximum) fail(`${label} exceeds the bounded data size`);
  return serialized;
}
function nativeIdentity(baseId, nativeData, definitionId) {
  const meta = nativeData?.units?.[baseId];
  if (!meta || meta.baseId !== baseId || !Number.isInteger(meta.combatType)) return {
    nativeKnown: false, name: baseId, categories: [], categoriesExact: false, categoryEvidence: 'unknown', alignment: 'unknown', combatType: null,
    prefab: null, portrait: null, modelKind: null, abilityReferences: [], skillReferences: [], legend: null, big: null,
  };
  const variants = meta.categoryVariants && typeof meta.categoryVariants === 'object' && !Array.isArray(meta.categoryVariants) ? meta.categoryVariants : {};
  const hasVariantCategories = Object.keys(variants).length > 0 || meta.variantDifferences?.includes('categories') === true;
  const exactCategories = definitionId != null && Array.isArray(variants[definitionId]) ? variants[definitionId] : null;
  const rawCategories = exactCategories ?? (Array.isArray(meta.commonCategories) ? meta.commonCategories : hasVariantCategories ? [] : meta.categories);
  if (rawCategories != null && (!Array.isArray(rawCategories) || rawCategories.length > 256 || rawCategories.some(v => typeof v !== 'string' || v.length > 192))) fail('Invalid bounded native category metadata');
  const categories = structuredClone(rawCategories ?? []);
  const categoriesExact = exactCategories !== null || !hasVariantCategories && Array.isArray(rawCategories);
  const categoryEvidence = exactCategories !== null ? 'exact-definition' : hasVariantCategories ? 'common-variants' : Array.isArray(rawCategories) ? 'native-base' : 'unknown';
  const alignment = ['light', 'dark', 'neutral'].includes(meta.alignment) ? meta.alignment : 'unknown';
  const categorySides = ['light', 'dark', 'neutral'].filter(side => categories.includes(`alignment_${side}`));
  if (categorySides.length > 1 || categorySides.length === 1 && alignment !== 'unknown' && categorySides[0] !== alignment) fail('Native alignment evidence disagrees');
  const exact = EXACT_MODELS[baseId];
  return {
    nativeKnown: true, name: typeof meta.name === 'string' && meta.name.length <= 256 ? meta.name : baseId,
    categories, categoriesExact, categoryEvidence, alignment, combatType: meta.combatType,
    prefab: typeof meta.prefab === 'string' ? meta.prefab : null, portrait: localPortrait(meta.portrait),
    modelKind: exact && meta.modelKind === exact[0] && meta.prefab === exact[1] ? exact[0] : null,
    abilityReferences: structuredClone(Array.isArray(meta.abilityReferences) ? meta.abilityReferences : []),
    skillReferences: structuredClone(Array.isArray(meta.skillReferences) ? meta.skillReferences : []),
    legend: typeof meta.legend === 'boolean' ? meta.legend : null,
    big: typeof meta.big === 'boolean' ? meta.big : null,
  };
}

export function normalizeRosterProjection(input, nativeData = {}) {
  if (input == null) return null;
  if (typeof input !== 'object' || Array.isArray(input) || input.schema !== 2 || input.confirmedOwned !== true || !Array.isArray(input.units) || input.units.length > 512) fail('Invalid confirmed-owned roster projection');
  boundJson(input, MAX_ORIGINAL_PROJECTION_BYTES, 'Original roster projection');
  const accountId = text(input.accountId, 128, 'account identity');
  const revision = optionalInteger(input.revision, 0, Number.MAX_SAFE_INTEGER, 'roster revision');
  if (revision === null) fail('Roster revision is required');
  const observedAt = text(input.observedAt, 64, 'roster observation timestamp');
  if (!Number.isFinite(Date.parse(observedAt))) fail('Invalid roster observation timestamp');
  const source = text(input.source, 512, 'roster source');
  const instances = new Set(), bases = new Set();
  const units = input.units.map(unit => {
    if (!unit || unit.owned !== true || typeof unit.baseId !== 'string' || !BASE_ID.test(unit.baseId)) fail('Roster units require exact base IDs and explicit ownership');
    const instanceId = text(unit.instanceId, 256, 'owned instance identity');
    if (instances.has(instanceId) || bases.has(unit.baseId)) fail('Roster requires unique instance and base identities');
    instances.add(instanceId); bases.add(unit.baseId);
    let definitionId = null;
    if (unit.definitionId != null) {
      definitionId = text(unit.definitionId, 256, 'owned unit definition');
      if (!DEFINITION_ID.test(definitionId) || definitionId.split(':')[0] !== unit.baseId) fail('Owned definition does not match its exact base identity');
    }
    const native = nativeIdentity(unit.baseId, nativeData, definitionId);
    let stats = null;
    if (unit.stats != null) {
      if (typeof unit.stats !== 'object' || Array.isArray(unit.stats)) fail('Invalid original stat projection');
      stats = { source: text(unit.stats.source, 512, 'original stat source') };
      for (const key of STAT_KEYS) {
        const value = unit.stats[key];
        if (value == null) stats[key] = null;
        else {
          if (typeof value !== 'number' || !Number.isFinite(value) || value > 1e12 || value < 0 || ['maxHealth', 'speed'].includes(key) && value === 0) fail(`Invalid original ${key}`);
          stats[key] = value;
        }
      }
    }
    if (unit.abilities != null && (!Array.isArray(unit.abilities) || unit.abilities.length > 64)) fail('Invalid owned ability levels');
    const abilityIds = new Set();
    const knownReferences = new Set([...native.abilityReferences, ...native.skillReferences].map(r => r.id));
    const abilities = (unit.abilities ?? []).map(ability => {
      if (!ability || typeof ability.id !== 'string' || !REFERENCE_ID.test(ability.id) || abilityIds.has(ability.id)) fail('Ability levels require unique exact native reference IDs');
      abilityIds.add(ability.id);
      return { id: ability.id,
        level: optionalInteger(ability.level, 0, 1000, 'displayed ability level'),
        tierIndex: optionalInteger(ability.tierIndex, -1, 64, 'native ability tier index'),
        source: ability.source == null ? null : text(ability.source, 512, 'ability level source'),
        referenceKnown: knownReferences.has(ability.id) };
    });
    const selectable = native.nativeKnown && native.combatType === 1 && SIDES.has(native.alignment);
    return { instanceId, baseId: unit.baseId, definitionId, owned: true,
      level: optionalInteger(unit.level, 1, 1000, 'owned unit level'),
      rarity: optionalInteger(unit.rarity, 1, 8, 'native rarity value'),
      gearTier: optionalInteger(unit.gearTier, 1, 100, 'owned gear tier'),
      relicTier: optionalInteger(unit.relicTier, 1, 100, 'native relic tier'),
      stats, abilities, ...native, selectable,
      reason: selectable ? null : !native.nativeKnown ? 'Native identity/side metadata is unavailable.'
        : native.combatType !== 1 ? 'Only character squads are supported.' : 'This unit has no Light/Dark native alignment.' };
  });
  const result = { schema: 2, accountId, revision, observedAt, source, confirmedOwned: true, units };
  boundJson(result, MAX_NORMALIZED_PROJECTION_BYTES, 'Normalized roster projection');
  return result;
}

function ownerSignature(projection) {
  return JSON.stringify({ schema: projection.schema, accountId: projection.accountId, revision: projection.revision,
    observedAt: projection.observedAt, source: projection.source, confirmedOwned: true,
    units: projection.units.map(unit => ({ instanceId: unit.instanceId, baseId: unit.baseId, definitionId: unit.definitionId,
      owned: true, level: unit.level, rarity: unit.rarity, gearTier: unit.gearTier, relicTier: unit.relicTier, stats: unit.stats,
      abilities: unit.abilities.map(({ id, level, tierIndex, source }) => ({ id, level, tierIndex, source })) })) });
}

function active(value) {
  return value != null && value !== false && value !== 0 && value !== '' && (!Array.isArray(value) || value.length > 0);
}

export class ManualRosterState {
  #nativeData;
  #projection = null;
  #alignment = 'light';
  #selected = [];
  #watermarks = new Map();
  constructor({ nativeData = {} } = {}) { this.#nativeData = structuredClone(nativeData); }
  update(input, { expectedAccountId } = {}) {
    if (expectedAccountId != null) text(expectedAccountId, 128, 'expected account identity');
    if (input == null) {
      if (expectedAccountId != null && this.#projection?.accountId !== expectedAccountId) fail('Roster clear does not match the expected account');
      this.#projection = null; this.#selected = [];
      return this.snapshot();
    }
    const next = normalizeRosterProjection(input, this.#nativeData);
    if (expectedAccountId != null && next.accountId !== expectedAccountId) fail('Roster update does not match the expected account');
    const signature = ownerSignature(next);
    const previous = this.#watermarks.get(next.accountId);
    if (previous && next.revision < previous.revision) fail('Stale roster revision');
    if (previous && next.revision === previous.revision && signature !== previous.signature) fail('Roster content changed without a new revision');
    if (!previous && this.#watermarks.size >= MAX_ACCOUNT_WATERMARKS) fail('Roster account-isolation watermark limit reached');
    const sameAccount = this.#projection?.accountId === next.accountId;
    this.#projection = next;
    if (!sameAccount) this.#selected = [];
    else this.#selected = this.#selected.filter(id => next.units.some(unit => unit.instanceId === id && unit.selectable && unit.alignment === this.#alignment));
    this.#watermarks.set(next.accountId, { revision: next.revision, signature });
    return this.snapshot();
  }
  clear(options) { return this.update(null, options); }
  setAlignment(alignment) {
    if (!SIDES.has(alignment)) fail('Choose Light Side or Dark Side');
    if (alignment !== this.#alignment) { this.#alignment = alignment; this.#selected = []; }
    return this.snapshot();
  }
  toggle(instanceId) {
    if (this.#selected.includes(instanceId)) { this.#selected = this.#selected.filter(id => id !== instanceId); return this.snapshot(); }
    const unit = this.#projection?.units.find(row => row.instanceId === instanceId);
    if (!unit?.selectable || unit.alignment !== this.#alignment) fail('Choose an available confirmed-owned character of this native side');
    if (this.#selected.length >= 5) fail('A manual practice squad can contain at most five units');
    this.#selected.push(instanceId);
    return this.snapshot();
  }
  selectedUnits() {
    return this.#selected.map(id => structuredClone(this.#projection.units.find(unit => unit.instanceId === id)));
  }
  snapshot() {
    const units = this.#projection?.units ?? [];
    return { alignment: this.#alignment, accountId: this.#projection?.accountId ?? null,
      revision: this.#projection?.revision ?? null, projection: structuredClone(this.#projection), selected: [...this.#selected],
      units: units.filter(unit => unit.selectable && unit.alignment === this.#alignment).map(unit => ({ ...structuredClone(unit), selected: this.#selected.includes(unit.instanceId) })),
      selectionValid: this.#selected.length > 0 && this.#selected.length <= 5,
      counts: Object.fromEntries(['light', 'dark', 'neutral', 'unknown'].map(side => [side, units.filter(unit => unit.alignment === side).length])),
      notice: this.#projection ? 'Owner-confirmed roster only. No account unlock, native encounter or overall mission eligibility is inferred.' : 'No confirmed owned roster supplied.' };
  }
  eligibility(missionId) {
    const selected = this.selectedUnits();
    const entry = this.#nativeData?.missions?.[missionId];
    const blockers = [], unknown = [], checks = [];
    const add = (status, message) => { checks.push({ status, message }); if (status === 'ineligible') blockers.push(message); if (status === 'unknown') unknown.push(message); };
    if (!entry) add('unknown', 'Exact native entry metadata is unavailable.');
    if (!this.#projection) add('unknown', 'No confirmed account roster is supplied.');
    if (!selected.length) add('ineligible', 'Select at least one confirmed-owned character.');
    if (entry?.combatType !== 1 && entry) add('unknown', 'This entry is not a confirmed ordinary character battle.');
    if (entry?.supplied || entry?.forcedSquad) add('unknown', 'Native supplied/forced squad handling is not implemented here.');
    if (entry && !Array.isArray(entry.requirements)) add('unknown', 'Native entry requirement structure is unavailable.');
    const rules = Array.isArray(entry?.requirements) ? entry.requirements : [];
    for (let index = 0; index < rules.length; index++) {
      const rule = rules[index]; const prefix = `Rule ${index + 1}`;
      if (!rule || typeof rule !== 'object' || Array.isArray(rule)) { add('unknown', `${prefix}: unsupported native requirement.`); continue; }
      const supported = new Set(['categoryId', 'matchType', 'excludeCategoryId', 'maximumAllowedUnitQuantity', 'minimumRequiredUnitQuantity',
        'minimumOwnedUnitQuantity', 'minimumUnitLevel', 'minimumUnitTier', 'minimumUnitRarity', 'minimumRelicTier', 'mandatoryRosterUnit']);
      for (const [key, value] of Object.entries(rule)) {
        if (supported.has(key)) continue;
        const inactive = (key === 'maximumReinforcement' && value === -1) || (key === 'minimumModRarity' && [0, 8].includes(value))
          || (key === 'unitGuideMinimumRequiredUnitQuantity' && [0, 1].includes(value));
        if (!inactive && (active(value) || ['legendLimit', 'bigUnitLimit'].includes(key) && value != null)) add('unknown', `${prefix}: unsupported native clause ${key}.`);
      }
      const maximum = rule.maximumAllowedUnitQuantity;
      const minimum = rule.minimumRequiredUnitQuantity;
      if (maximum != null) {
        if (!Number.isSafeInteger(maximum) || maximum < 0) add('unknown', `${prefix}: invalid native maximum quantity.`);
        else if (maximum > 0 && selected.length > maximum) add('ineligible', `${prefix}: squad exceeds ${maximum} units.`);
      }
      if (minimum != null) {
        if (!Number.isSafeInteger(minimum) || minimum < 0) add('unknown', `${prefix}: invalid native minimum quantity.`);
        else if (selected.length < minimum) add('ineligible', `${prefix}: squad needs at least ${minimum} units.`);
      }
      if (rule.minimumOwnedUnitQuantity != null) {
        if (!Number.isSafeInteger(rule.minimumOwnedUnitQuantity) || rule.minimumOwnedUnitQuantity < 0) add('unknown', `${prefix}: invalid native owned-unit quantity.`);
        else if (rule.minimumOwnedUnitQuantity > selected.length) add('unknown', `${prefix}: required owned-unit quantity beyond the selected lower bound is not established.`);
      }
      const categories = rule.categoryId ?? [], excluded = rule.excludeCategoryId ?? [];
      if (!Array.isArray(categories) || !Array.isArray(excluded) || [...categories, ...excluded].some(tag => typeof tag !== 'string')) {
        add('unknown', `${prefix}: unsupported native category list.`); continue;
      }
      const matchType = rule.matchType ?? 2;
      if (![1, 2].includes(matchType)) add('unknown', `${prefix}: unsupported native category match type.`);
      for (const unit of selected) {
        if (!unit.nativeKnown) { add('unknown', `${prefix}: native unit categories unavailable.`); continue; }
        if (categories.length && [1, 2].includes(matchType)) {
          const matches = matchType === 1 ? categories.every(tag => unit.categories.includes(tag)) : categories.some(tag => unit.categories.includes(tag));
          if (!matches) add(unit.categoriesExact ? 'ineligible' : 'unknown', unit.categoriesExact
            ? `${prefix}: ${unit.baseId} fails the native category requirement.`
            : `${prefix}: ${unit.baseId} category membership needs its exact native definition.`);
        }
        if (excluded.some(tag => unit.categories.includes(tag))) add('ineligible', `${prefix}: ${unit.baseId} has a native excluded category.`);
        else if (excluded.length && !unit.categoriesExact) add('unknown', `${prefix}: ${unit.baseId} category exclusions need its exact native definition.`);
        for (const [nativeKey, suppliedKey, sentinel] of [['minimumUnitLevel', 'level', null], ['minimumUnitTier', 'gearTier', null],
          ['minimumUnitRarity', 'rarity', 8], ['minimumRelicTier', 'relicTier', null]]) {
          const required = rule[nativeKey];
          if (required == null || required === 0 || required === sentinel) continue;
          if (!Number.isSafeInteger(required) || required < 0 || nativeKey === 'minimumUnitRarity' && required > 7) { add('unknown', `${prefix}: unsupported native ${nativeKey}.`); continue; }
          const actual = unit[suppliedKey];
          if (actual == null || nativeKey === 'minimumUnitRarity' && actual === 8) add('unknown', `${prefix}: ${unit.baseId} ${suppliedKey} is unavailable for this requirement.`);
          else if (actual < required) add('ineligible', `${prefix}: ${unit.baseId} is below native ${nativeKey} ${required}.`);
        }
      }
      if (rule.mandatoryRosterUnit != null) {
        if (!Array.isArray(rule.mandatoryRosterUnit)) add('unknown', `${prefix}: unsupported mandatory roster structure.`);
        else for (const mandatory of rule.mandatoryRosterUnit) {
          if (!mandatory || typeof mandatory.id !== 'string' || !BASE_ID.test(mandatory.id.split(':')[0])) { add('unknown', `${prefix}: unsupported mandatory unit identity.`); continue; }
          if (mandatory.slot != null && (!Number.isSafeInteger(mandatory.slot) || mandatory.slot < -1)) { add('unknown', `${prefix}: unsupported mandatory unit slot.`); continue; }
          const position = selected.findIndex(unit => unit.baseId === mandatory.id.split(':')[0]);
          if (position < 0) add('ineligible', `${prefix}: required ${mandatory.id} is not selected.`);
          else if (mandatory.slot != null && mandatory.slot >= 0 && position !== mandatory.slot) add('ineligible', `${prefix}: required ${mandatory.id} is in the wrong native slot.`);
        }
      }
    }
    return { missionId, status: blockers.length ? 'ineligible' : unknown.length ? 'unknown' : 'eligible-for-known-rules',
      blockers, unknown, checks, accountEligibility: 'unknown', nativePlayable: false,
      notice: 'Native entry metadata checks only. Account/node availability, current Era exclusions, attempts, energy and full native combat are not established.' };
  }
}
