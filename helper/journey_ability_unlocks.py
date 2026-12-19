"""Native UnitDO.IsAbilityUnlocked1075730 and fresh AbilityContext state.

Static source implementation, build0.41.1. This neither upgrades units nor
constructs/executes abilities. Mapping absence, missing skill and unknown
source data are distinct; no player/NPC ownership shortcut is used.
"""
from dataclasses import dataclass


class UnsupportedAbilityUnlock(ValueError):
    pass


def _int32(value):
    if type(value) is not int or not -(1 << 31) <= value < 1 << 31:
        raise UnsupportedAbilityUnlock('Actual native signed int32 value is required')
    return value


def _byte(value):
    if type(value) is not int or not 0 <= value <= 255:
        raise UnsupportedAbilityUnlock('Actual native unsigned byte is required')
    return value


def signed_short(value):
    # AbilityDO.Factory narrows RequiredSkillTier from protocol int32 to Int16.
    return (_int32(value) + (1 << 15)) % (1 << 16) - (1 << 15)


def rarity_from_protocol(value):
    if type(value) is not int or value not in range(1, 9):
        raise UnsupportedAbilityUnlock('Unknown protocol rarity')
    return 0 if value == 8 else value


def unit_class_from_protocol(value):
    if type(value) is not int or value not in (6, 7):
        raise UnsupportedAbilityUnlock('Unknown protocol UnitDef.unitClass70')
    return value - 6


@dataclass(frozen=True)
class AbilityReference:
    definition_id: str
    required_tier: int
    required_rarity: int
    required_relic: int
    required_skill_tier: int
    unlock_recipe_id: str | None

    @classmethod
    def from_protocol(cls, row):
        if type(row) is not dict or not isinstance(row.get('id', row.get('abilityId')), str):
            raise UnsupportedAbilityUnlock('Actual ability reference is required')
        tier = row.get('requiredTier', 1)
        relic = row.get('requiredRelicTier', 1)
        if type(tier) is not int or not 1 <= tier <= 20:
            raise UnsupportedAbilityUnlock('Unsupported protocol gear requirement')
        if type(relic) is not int or not 1 <= relic <= 52:
            raise UnsupportedAbilityUnlock('Unsupported protocol relic requirement')
        result = cls(row.get('id', row.get('abilityId')), tier - 1,
            rarity_from_protocol(row.get('requiredRarity', 1)), relic - 1,
            signed_short(row.get('requiredSkillTier', 0)), row.get('unlockRecipeId'))
        result.validate(); return result

    def validate(self):
        if not isinstance(self.definition_id, str) or not self.definition_id:
            raise UnsupportedAbilityUnlock('Actual ability definition ID is required')
        for value in (self.required_tier, self.required_rarity, self.required_relic):
            _byte(value)
        if not -32768 <= _int32(self.required_skill_tier) <= 32767:
            raise UnsupportedAbilityUnlock('Native required skill tier must already be signed Int16')
        if self.unlock_recipe_id is not None and not isinstance(self.unlock_recipe_id, str):
            raise UnsupportedAbilityUnlock('Actual nullable unlock-recipe ID is required')


@dataclass(frozen=True)
class UnitUnlockState:
    current_tier: int
    relic_tier: int | None
    definition_rarity: int
    skills: dict
    purchased_ability_ids: tuple | None

    def validate(self):
        _byte(self.current_tier)
        if self.relic_tier is not None:
            _byte(self.relic_tier)
        if type(self.definition_rarity) is not int or self.definition_rarity not in range(8):
            raise UnsupportedAbilityUnlock('Actual UnitDefinition rarity is required')
        if type(self.skills) is not dict:
            raise UnsupportedAbilityUnlock('Actual UnitDO skill dictionary is required')
        for key, tier in self.skills.items():
            if not isinstance(key, str) or not key:
                raise UnsupportedAbilityUnlock('Actual native skill ID is required')
            _int32(tier)


def is_unlocked(reference, unit, *, mapped_skill_id):
    """Native predicate, with explicit FindSkillByAbilityID lookup result.

    mapped_skill_id=None means lookup returned NULL (skill requirement bypass).
    A mapped ID missing from unit.skills uses native -1, NOT context default0.
    Unknown mappings must be rejected by the caller instead of passed asNone.
    Native checks UnitDefinition rarity, not a guessed current-rarity field.
    """
    if not isinstance(reference, AbilityReference) or not isinstance(unit, UnitUnlockState):
        raise UnsupportedAbilityUnlock('Explicit native reference/unit state is required')
    reference.validate(); unit.validate()
    if mapped_skill_id is not None and (not isinstance(mapped_skill_id, str) or not mapped_skill_id):
        raise UnsupportedAbilityUnlock('Actual nullable native skill mapping is required')
    if reference.unlock_recipe_id:
        if type(unit.purchased_ability_ids) is not tuple:
            raise UnsupportedAbilityUnlock('Purchased ability IDs are required for recipe-gated ability')
        if reference.definition_id not in unit.purchased_ability_ids:
            return False
    if reference.required_tier > unit.current_tier:
        return False
    if reference.required_relic > (0 if unit.relic_tier is None else unit.relic_tier):
        return False
    if reference.required_rarity > unit.definition_rarity and unit.definition_rarity != 0:
        return False
    if mapped_skill_id is None:
        return True
    return reference.required_skill_tier <= unit.skills.get(mapped_skill_id, -1)


@dataclass(frozen=True)
class FreshContextState:
    skill_tier: int
    cooldown: int
    has_been_granted: bool


def fresh_context_state(reference_key, *, ability_was_constructed, skill_tier,
                        granted_reference_keys):
    """State before opening/encounter effects and saved-state restoration.

    Constructor1717450 initializes HasBeenGranted=true, CooldownCounter=0 and
    absent-skill SkillTier=0 for ALL owners. Initialize1C4183B later marks a
    context false if its actual AbilityDO reference is in grantedAbilities.

    Keys must preserve actual AbilityDO reference identity/provenance. Definition
    IDs can be used only when their one-to-one identity has been independently
    verified. Equal-definition different-reference objects need distinct keys.
    Current/continued state must not be overwritten by these fresh defaults.
    """
    if ability_was_constructed is not True:
        raise UnsupportedAbilityUnlock('Actual fresh AbilityContext construction must be established first')
    if not isinstance(reference_key, str) or not reference_key:
        raise UnsupportedAbilityUnlock('Actual AbilityDO reference identity key is required')
    if type(granted_reference_keys) is not tuple or any(not isinstance(k, str) or not k for k in granted_reference_keys):
        raise UnsupportedAbilityUnlock('Actual granted AbilityDO reference-key list is required')
    tier = 0 if skill_tier is None else _int32(skill_tier)
    return FreshContextState(tier, 0, reference_key not in granted_reference_keys)
