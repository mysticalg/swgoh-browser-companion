"""Pure, qualified native loaned UnitDO inputs, without a game process.

SetupLoanedUnits1AB0430 passes no inherited source to UnitDO.Factory.Get.
ApplyEraLevelDefinition1072080 clears loaned skills/equipment, then stores
the last skill-tier index before the first recipe above the held Era level.
SkillTierDefinitionDO.RequiredEraLevel1065FC0 reads Recipe.RequiredEraLevel.
This constructs inputs only. It neither opens nor reports a battle.
"""
from copy import deepcopy
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path

import journey_ability_unlocks as unlocks
import journey_stats


class UnsupportedLoanedInput(ValueError):
    pass


def _require(condition, reason):
    if not condition:
        raise UnsupportedLoanedInput(reason)


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


@lru_cache(maxsize=1)
def catalogue():
    with gzip.open(Path(__file__).with_name('coliseum-loaned-catalogue.json.gz'), 'rt', encoding='utf8') as source:
        return json.load(source)


def _qualified(definition_id, data):
    held = catalogue()
    _require(data.get('version') == journey_stats.DATA.get('version') == held['version'],
             'Loaned ability and stat catalogue versions disagree with the qualified source')
    loan = held['units'].get(definition_id)
    _require(loan is not None, 'The exact loaned UnitDefinition is unavailable')
    base = loan['base']
    proof = held['qualification'][base]
    _require(_digest(journey_stats.DATA['unitData'].get(base)) == proof['statUnitSha256'],
             'Loaned base stat inputs changed since the native source comparison')
    _require(_digest(data.get('unit', {}).get(base + ':SEVEN_STAR')) == proof['baseUnitSha256'],
             'Loaned ability references changed since the native source comparison')
    for ref in loan['skillReferences']:
        _require(data.get('skill', {}).get(ref['id']) == held['skill'].get(ref['id']),
                 'Loaned skill definition changed or is absent')
    for ref in loan['abilityReferences']:
        _require(_digest(data.get('ability', {}).get(ref['id'])) == held['abilitySha256'][ref['id']],
                 'Loaned ability definition changed or is absent')
    return held, loan, proof


def skill_tiers(loan, era_level, held):
    """An absent skill is distinct from a stored index zero.

    Native iteration stops at the first threshold greater than the Era level,
    and does not search ahead for a later lower threshold.
    """
    result = {}
    for ref in loan['skillReferences']:
        skill = held['skill'].get(ref['id'])
        _require(skill is not None, 'Loaned native skill mapping is unavailable')
        selected = -1
        for index, tier in enumerate(skill.get('tier', [])):
            recipe = tier.get('recipeId')
            _require(recipe in held['recipeThresholds'], 'Loaned Era skill recipe is unavailable')
            threshold = held['recipeThresholds'][recipe]
            _require(type(threshold) is int and threshold >= 0, 'Loaned Era skill threshold is invalid')
            if threshold > era_level:
                break
            selected = index
        if selected >= 0:
            result[ref['id']] = selected
    return result


def _abilities(loan, skills, unit, role, data, held):
    mapped = {}
    for ref in loan['skillReferences']:
        mapped.setdefault(held['skill'][ref['id']]['abilityReference'], ref['id'])
    state = unlocks.UnitUnlockState(unit['gear'] - 1, unit['relic'] - 1,
                                   unlocks.rarity_from_protocol(loan['rarity']), skills, ())
    result = {}
    for ref in loan['abilityReferences']:
        identity = ref['id']
        if ref['kind'] == 'leader' and role not in (2, 4):
            continue
        # InheritMappingId is a label. This native construction passes no
        # inherited source, so AddSourceSkillProgression is never invoked.
        if not unlocks.is_unlocked(unlocks.AbilityReference.from_protocol(ref), state,
                                   mapped_skill_id=mapped.get(identity)):
            continue
        ability = data['ability'][identity]
        native_tier = skills.get(mapped.get(identity), 0)
        tier = native_tier if ability.get('tier') else -1
        _require(0 <= tier < len(ability['tier']) if ability.get('tier') else tier == -1,
                 'Loaned skill tier is outside the exact native ability definition')
        result[identity] = dict(kind=ref['kind'], tier=tier, nativeSkillTier=native_tier,
                                mappedSkill=mapped.get(identity), unlockVerified=True,
                                inheritedSource=None)
    return result


def project_loaned(definition_id, era_level, era_definition, role, data):
    """Return only fresh loan inputs after the held Era definition is applied.

    The caller owns active-Era, release/expiry, squad identity and Overcharge
    admission. Missing or changed definitions fail before stat calculation.
    """
    _require(isinstance(definition_id, str) and definition_id.endswith(':LOANED'),
             'An exact native loaned definition identity is required')
    _require(type(era_level) is int and era_level > 0, 'The held loaned Era level is unavailable')
    _require(isinstance(era_definition, dict) and era_definition.get('level') == era_level,
             'The exact loaned Era level definition is unavailable')
    _require(type(role) is int and role in (1, 2, 3, 4), 'The native loaned squad role is invalid')
    held, loan, proof = _qualified(definition_id, data)
    keys = ('currentUnitLevel', 'currentGearTier', 'currentGearPieces', 'currentRelicTier')
    _require(all(type(era_definition.get(key)) is int for key in keys), 'Loaned Era progression is invalid')
    level, gear, pieces, relic = (era_definition[key] for key in keys)
    _require(1 <= level <= 85 and 1 <= gear <= 20 and 0 <= pieces <= 6 and 1 <= relic <= 52,
             'Loaned Era progression is outside native input bounds')
    # Current neutral proof covers base/tier stats, additive growth and every
    # real equipped gear piece. Relic stat-group factory contributions still
    # need their separate adapter; never substitute ordinary guessed values.
    _require(relic <= 2, 'Loaned Era relic stat-group contribution is not yet qualified')
    source = journey_stats.DATA['unitData'][loan['base']]['gearLvl'].get(str(gear))
    _require(source is not None and len(source.get('gear', [])) == 6 and proof['checks']['gear'].get(str(gear)),
             'The exact loaned Era gear-tier input is unavailable')
    equipment = source['gear'][:pieces]
    _require(all(proof['checks']['gearStats'].get(identity) for identity in equipment),
             'The loaned Era equipment contribution is not qualified')
    unit = dict(base=loan['base'], level=level, rarity=loan['rarity'], gear=gear,
                relic=relic, equipment=list(equipment), mods=[])
    skills = skill_tiers(loan, era_level, held)
    computed = journey_stats.character(unit)
    computed.update(includesOvercharge=False, completeForEra=True)
    return dict(unitInput=unit, skills=skills, abilities=_abilities(loan, skills, unit, role, data, held),
                computed=computed, initialState=journey_stats.initialize(computed),
                equipmentSlots=dict(enumerate(equipment)),
                nativeDefinition=deepcopy(loan), inheritedSource=None,
                source='Native loaned UnitDO factory with no inherited source and held Era progression',
                combatReady=False)
