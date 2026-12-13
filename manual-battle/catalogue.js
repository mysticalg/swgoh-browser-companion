const MODES = new Set(['C01L', 'C01D', 'C01H']);
const exactModels = Object.freeze({
  ANAKINKNIGHT: { kind: 'anakin', prefab: 'unit.char_anakinknight_pre' },
  AHSOKATANO: { kind: 'ahsoka', prefab: 'unit.char_ahsoka_pre' },
  ASAJVENTRESS: { kind: 'ventress', prefab: 'unit.char_ventress_pre' },
  DROIDEKA: { kind: 'droideka', prefab: 'unit.char_droideka_pre' },
});

export function validateCatalogue(input) {
  const data = structuredClone(input);
  if (data?.schema !== 1 || typeof data.version !== 'string' || !Array.isArray(data.missions)
      || !data.missions.length || data.missions.length > 48 || !Array.isArray(data.modelUnits) || data.modelUnits.length > 4) throw Error('Campaign catalogue missing or unsupported');
  const modelIds = new Set();
  for (const unit of data.modelUnits) {
    if (!exactModels[unit.baseId] || unit.prefab !== exactModels[unit.baseId].prefab
        || unit.definitionId !== `${unit.baseId}:ONE_STAR` || modelIds.has(unit.baseId)
        || !/^[a-f0-9]{64}$/.test(unit.sha256)) throw Error('Invalid exact model identity evidence');
    modelIds.add(unit.baseId);
  }
  const ids = new Set();
  for (const m of data.missions) {
    if (!MODES.has(m.campaign) || m.map !== 'M01' || ![4,5].includes(m.difficulty)
        || m.id !== [m.campaign,m.map,m.node,m.difficulty,m.mission].join(':') || ids.has(m.id)
        || typeof m.label !== 'string' || !m.label || !Array.isArray(m.waves) || !m.waves.length || m.waves.length > 8
        || m.nativePlayable !== false || !m.blockers?.length || !/^[a-f0-9]{64}$/.test(m.provenance?.missionSha256)
        || !Array.isArray(m.enemyPreviews) || m.enemyPreviews.length > 32) throw Error('Invalid bounded campaign mission');
    if (m.waves.some(w => typeof w.id !== 'string' || !w.id || w.units !== null)
        || new Set(m.waves.map(w=>w.id)).size !== m.waves.length
        || m.enemyPreviews.some(u=>typeof u.definitionId !== 'string' || typeof u.prefab !== 'string')) throw Error('Unsupported or ambiguous wave data');
    ids.add(m.id);
  }
  return data;
}

export function browseMissions(catalogue, { campaign = '', difficulty = '', query = '' } = {}) {
  const needle = String(query).trim().toLowerCase();
  return structuredClone(catalogue.missions.filter(m => (!campaign || m.campaign === campaign)
    && (!difficulty || m.difficulty === Number(difficulty))
    && `${m.id} ${m.mode} ${m.label} ${m.description} ${m.enemyPreviews.map(u=>u.definitionId).join(' ')}`.toLowerCase().includes(needle)));
}

// The owner supplies an already confirmed read-only projection. This module
// never reads account-roster, infers ownership from shards, or queries a server.
export function readConfirmedOwnedSquad(input, catalogue) {
  if (input == null) return { source: null, units: [], notice: 'No confirmed owned squad supplied. Ownership and mission unlocks are unknown.' };
  if (input.schema !== 1 || input.confirmedOwned !== true || typeof input.source !== 'string' || !input.source.trim()
      || typeof input.observedAt !== 'string' || !Number.isFinite(Date.parse(input.observedAt))
      || !Array.isArray(input.units) || input.units.length < 1 || input.units.length > 5) throw Error('Invalid confirmed-owned-squad contract');
  const ids = new Set(), bases = new Set();
  const units = input.units.map(u => {
    if (!u || typeof u.instanceId !== 'string' || !u.instanceId || ids.has(u.instanceId)
        || typeof u.baseId !== 'string' || !/^[A-Z0-9_]+$/.test(u.baseId) || bases.has(u.baseId) || u.owned !== true) throw Error('Squad requires unique confirmed owned unit identities');
    ids.add(u.instanceId); bases.add(u.baseId);
    const exact = exactModels[u.baseId];
    const evidence = catalogue?.modelUnits.find(m=>m.baseId===u.baseId && m.prefab===exact?.prefab);
    return { instanceId: u.instanceId, baseId: u.baseId, name: evidence?.name ?? u.baseId,
      modelKind: evidence && exact ? exact.kind : null,
      presentation: evidence && exact ? 'Exact local model identity' : 'Missing exact model — text fallback; no character substitution' };
  });
  return { source: input.source, observedAt: input.observedAt, units,
    notice: 'Owner-confirmed ownership only. No unlock, eligibility, stats or native ability verification. Practice retains its separately labelled fixed squad.' };
}

export async function loadCampaignCatalogue({ signal } = {}) {
  const response = await fetch(new URL('../assets/manual-battle/campaign-catalogue.json', import.meta.url), { signal });
  if (!response.ok) throw Error(`Local campaign catalogue unavailable (${response.status})`);
  const text = await response.text();
  if (text.length > 512 * 1024) throw Error('Campaign catalogue exceeds size bound');
  return validateCatalogue(JSON.parse(text));
}
