// Restricted 0.41.1 leaves transcribed from read-only native evidence adapters.
// No claim of complete ability execution, turn scheduling, targeting or combat.
// Sources: helper/journey_turns.py (ProcessCooldowns19B2430 /
// SetCooldown1717F70), helper/journey_targeting.py (IsTargetValid19A8EB0).
export function nativeCooldown(value, maximum, decrement = false) {
  if (!Number.isInteger(value) || value < -2147483648 || value > 2147483647
      || !Number.isInteger(maximum) || maximum < 0 || maximum > 32767 || typeof decrement !== 'boolean')
    throw Error('Explicit native signed32 cooldown and nonnegative short maximum required');
  return Math.max(0, Math.min(maximum, decrement ? (value - 1) | 0 : value));
}
export function nativeCooldownDefinition(definition, tierIndex) {
  if (!definition || !Array.isArray(definition.tier) || !Number.isInteger(tierIndex)
      || tierIndex < -1 || tierIndex >= definition.tier.length) throw Error('Explicit native tier index required');
  const selected = tierIndex >= 0 ? definition.tier[tierIndex] : definition;
  const type = definition.cooldownType ?? 1;
  if (![1,2].includes(type)) throw Error('Unsupported native cooldown type');
  if (type === 2 && selected.cooldownMaxOverride) throw Error('Speed cooldown tier override is unverified');
  const maximum = type === 2 ? 1000 : selected.cooldownMaxOverride || definition.cooldown || 0;
  nativeCooldown(0, maximum);
  return { maximum, type, timing: type === 2 ? 'speed-based; rate is not a turn count' : 'turn-based' };
}
export function nativeTargetValid(unit) {
  if (unit == null) return false;
  if (!Number.isInteger(unit.health) || typeof unit.fled !== 'boolean') throw Error('Explicit stored HP and fled state required');
  return !unit.fled && unit.health > 0;
}
