import { MISSIONS } from '../engine.js';

// These are engine presets, never aliases for native campaign missions.
export const PRACTICE_MISSIONS = Object.freeze(MISSIONS.map((mission, index) =>
  Object.freeze({ id: `practice-${index}`, index, name: mission.name,
    place: mission.place.replaceAll('Â·', '·'), waves: mission.waves.length,
    provenance: 'Reconstructed engine.js preset; not a native campaign encounter' })));

export const PRACTICE_NOTICE = 'Local practice only. Reconstructed combat; no energy, rewards, saved stars, quests or account progress. Native passives, mods, protection, status effects and ability graphs are missing.';
