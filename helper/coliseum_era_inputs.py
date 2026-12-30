"""Pure Era input construction for the executable-free combat work.

UnitDO.ApplyEraLevelDefinition1072080..1072C09 sets the level, tier,
tier stat definition and relic. Its LoanedUnit branch clears skills and
equipment before rebuilding them. Stat groups are retained as native inputs
but never approximated. This component performs no combat or account calls.
"""
from copy import deepcopy
from functools import lru_cache
import gzip
import json
import math
from pathlib import Path

from protocol import decode, field, first, text
import journey_stats
import journey_ability_unlocks as unlocks
import coliseum_loaned_inputs
import journey_native_stats


@lru_cache(maxsize=1)
def _eras():
    with gzip.open(Path(__file__).with_name('era-upgrade-catalogue.json.gz'), 'rt', encoding='utf8') as source:
        return json.load(source)['eras']


@lru_cache(maxsize=1)
def _schedules():
    with gzip.open(Path(__file__).with_name('era-catalogue.json.gz'), 'rt', encoding='utf8') as source:
        return json.load(source)


def _catalogue():
    from journey_combat import catalogue
    return catalogue()


@lru_cache(maxsize=1)
def _overcharge_catalogue():
    """Exact public4024/4025/33 rows, identical in both qualified u2 caches.

    Native group/tier factories1AC3700/1AC4310 retain protocol stat order;
    PrimaryStat/SecondaryStat are the first two stats of tier0. Native
    GetOverchargeStatValue1AB0010 iterates configured slots, then tier capacity
    rows indexed1..N; capacities4/8/12 are consumed, not cumulative thresholds.
    Its f32 multiply/add is unrounded until UnitDO's noncompound query rounds.
    """
    with gzip.open(Path(__file__).with_name('overcharge-catalogue.json.gz'), 'rt', encoding='utf8') as source:
        return json.load(source)


def overcharge_stats(era_id, groups, *, enabled, data):
    """Resolve actual held group levels; applied points never imply stats."""
    _require(type(groups) is dict and all(type(identity) is str and identity and
             type(level) is int and 0 <= level <= 0x7fffffff for identity,level in groups.items()),
             'Native Overcharge group levels are invalid')
    if not groups:
        return {}, None
    _require(type(enabled) is bool, 'Actual native EraOverchargeEnabled is required for held Overcharge groups')
    if not enabled:
        return {}, dict(enabled=False, source='Actual native EraOverchargeEnabled excludes Overcharge')
    catalogue = _overcharge_catalogue()
    binding = data.get('coliseumCurrentData') if isinstance(data,dict) else None
    valid_source = isinstance(binding,dict) and (binding.get('metadataVersion') == catalogue['metadataVersion']
        and binding.get('segmentedContentVersion') in catalogue['segments'])
    if not valid_source and isinstance(binding,dict) and binding.get('boss') in ('PIRATEATST','DRYAX','TERENTATEK'):
        # These current native revisions independently bind every shared
        # definition/group/tier/table row. Reuse equal values, not version IDs.
        import coliseum_data_qualification as qualification
        proof = qualification.boss_catalogue(binding['boss'],binding.get('metadataVersion'))
        valid_source = (qualification._digest(catalogue) == proof.get('overchargeCatalogueSha256')
            and binding.get('metadataVersion') == proof['metadataVersion']
            and binding.get('segmentedContentVersion') in proof['segments']
            and binding == qualification._current_binding(proof,binding['boss'],
                binding['metadataVersion'],binding['segmentedContentVersion']))
    _require(isinstance(data,dict) and data.get('version') == catalogue['nativeDataVersion'] and valid_source,
             'Native Overcharge public metadata and segment are unqualified')
    definition = catalogue['definitions'].get(catalogue['eras'].get(era_id))
    _require(isinstance(definition,dict), 'Native Overcharge Era definition is unavailable')
    slots = definition['statGroupId']
    _require(len(slots) == len(set(slots)) and set(groups) <= set(slots),
             'Native Overcharge stat group is outside the current Era slots')
    table = catalogue['tables'].get(definition['levelsPerTierTableId'])
    _require(isinstance(table,dict), 'Native Overcharge tier-capacity table is unavailable')
    capacities = {int(row['key']):int(row['value']) for row in table['row']}
    _require(len(capacities) == len(table['row']), 'Native Overcharge tier capacity repeats a key')
    values = {}
    for query in journey_native_stats.PROTOCOL_TO_INTERNAL:
        value = journey_native_stats.f32(0)
        for identity in slots:
            group = catalogue['groups'].get(identity)
            _require(isinstance(group,dict) and group.get('tier'), 'Native Overcharge stat group definition is unavailable')
            first_stats = group['tier'][0]['statProgression']['stat']['stat']
            #1AC3B09/1AC3B8F: first-tier native stat-order entries0/1.
            predicate = tuple(row['unitStatId'] for row in first_stats[:2])
            if query not in predicate or identity not in groups:
                continue
            remaining = groups[identity]
            for index,tier in enumerate(group['tier'],1):
                capacity = capacities.get(index,0)  # Native Dictionary.TryGetValue default0.
                _require(0 <= capacity <= 0x7fffffff, 'Native Overcharge tier capacity is invalid')
                progression = tier['statProgression']
                _require(progression.get('operation') == 1, 'Native Overcharge stat progression operation is unqualified')
                stats = progression['stat']['stat']
                _require(len({row['unitStatId'] for row in stats}) == len(stats), 'Native Overcharge tier repeats a stat')
                raw = next((row['unscaledDecimalValue'] for row in stats if row['unitStatId'] == query),0)
                _require(type(raw) is int, 'Native Overcharge stat value is invalid')
                per_level = journey_native_stats.f32(raw / 10**8)
                used = capacity if remaining > capacity else remaining
                value = journey_native_stats._add(value,journey_native_stats._mul(used,per_level))
                if remaining <= capacity:
                    break
                remaining -= capacity
        if value:
            values[query] = value
    return values, dict(enabled=True, metadataVersion=binding['metadataVersion'],
        segmentedContentVersion=binding['segmentedContentVersion'],
        sourceProjectionSha256=catalogue['sourceProjectionSha256'],
        definition=definition['id'], source='Native1AB0010 ordered slot/tier f32 contribution')


def _apply_overcharge(entry, era_id, held, enabled, data):
    entry['computed'].update(includesOvercharge=False, completeForEra=False)
    values, proof = overcharge_stats(era_id,held['statGroups'],enabled=enabled,data=data)
    if values:
        entry['unitInput']['overchargeStats'] = values
        native = journey_native_stats.character(entry['unitInput'],journey_stats.DATA)
        entry['computed']['nativeStats'] = native['stats']
    entry['computed'].update(includesOvercharge=bool(values), completeForEra=True,
        overchargeContribution=dict(values), overchargeSource=proof)
    entry['initialState'] = journey_stats.initialize(entry['computed'])


class UnsupportedEraInput(ValueError):
    pass


def _require(condition, reason):
    if not condition:
        raise UnsupportedEraInput(reason)


def _integer(row, tag, default=0):
    values = row.get(tag, [default])
    _require(len(values) == 1 and type(values[0]) is int and 0 <= values[0] <= 0x7fffffff,
             'Native Era integer is missing, repeated or invalid')
    return values[0]


def _identity(row, tag):
    values = row.get(tag, [])
    _require(len(values) == 1 and isinstance(values[0], bytes), 'Native Era identity is missing or repeated')
    value = values[0].decode('utf8', 'strict')
    _require(bool(value) and '\ufffd' not in value, 'Native Era identity is invalid')
    return value


def _seconds(value):
    value = int(value)
    return value / 1000 if value > 10**12 else value


def _statuses(values, *, loaned):
    rows = {}
    for raw in values:
        row = decode(raw)
        base = _identity(row, 1)
        _require(base not in rows, 'Native Era status repeats a unit')
        groups = {}
        for raw_group in row.get(3 if loaned else 4, []):
            group = decode(raw_group)
            name = _identity(group, 1)
            _require(name not in groups, 'Native Overcharge status repeats a stat group')
            groups[name] = _integer(group, 3)
        rows[base] = dict(eraLevel=None if loaned else _integer(row, 2),
                          appliedOverchargePoints=_integer(row, 2 if loaned else 3),
                          statGroups=groups)
    return rows


def _skills(raw):
    values = {}
    for encoded in raw.get(16, []):
        row = decode(encoded)
        key = _identity(row, 1)
        _require(key not in values, 'Owned skill records repeat a skill')
        values[key] = _integer(row, 2)
    return values


def _equipment(raw):
    slots = {}
    for encoded in raw.get(18, []):
        row = decode(encoded)
        slot, identity = _integer(row, 2), _identity(row, 1)
        _require(slot < 6 and slot not in slots, 'Owned equipment slots are invalid or repeated')
        slots[slot] = identity
    return slots


def project_owned(raw, era_level, definition):
    """Apply the proven level/tier/relic and empty/prefix-equipment path.

    A conflicting old equipment slot requires Listionary insertion semantics
    that have not been ported. Such a slot is retained as a blocker.
    """
    unit = journey_stats.owned_input(raw)
    _require(type(era_level) is int and era_level >= 0, 'Owned Era level is invalid')
    record = decode(raw)
    skills = _skills(record)
    slots = _equipment(record)
    if era_level:
        _require(definition is not None and definition.get('level') == era_level,
                 'The exact Era level definition is unavailable')
        target = definition['currentGearTier']
        count = definition['currentGearPieces']
        _require(type(target) is int and 1 <= target <= 20 and type(count) is int and 0 <= count <= 6,
                 'Era equipment progression is invalid')
        gear = journey_stats.DATA['unitData'].get(unit['base'], {}).get('gearLvl', {}).get(str(target))
        _require(gear is not None and len(gear.get('gear', [])) == 6,
                 'The exact Era gear-tier equipment definition is unavailable')
        if slots and target != unit['gear']:
            raise UnsupportedEraInput('Existing equipment crosses an Era gear-tier transform; native Listionary replacement is not ported')
        for index in range(count):
            identity = gear['gear'][index]
            _require(index not in slots or slots[index] == identity,
                     'Existing equipment conflicts with the native Era prefix')
            slots[index] = identity
        unit.update(level=definition['currentUnitLevel'], gear=target, relic=definition['currentRelicTier'])
    unit['equipment'] = [identity for _, identity in sorted(slots.items())]
    computed = journey_stats.character(unit)
    return dict(unitInput=unit, skills=skills, computed=computed,
                initialState=journey_stats.initialize(computed), equipmentSlots=dict(slots))


def _abilities(unit, definition_id, raw, role, data):
    """Owned contexts after resolve has rejected a cell inheritance source.

    Factory.Get(Unit)10798DA..1079913 passes a null inheritAbilitySource.
    Mapping labels alone do not enter AddSourceSkillProgression107AB70.
    AbilityContext17178A2..17178AE copies the recorded skill tier unchanged.
    """
    _require(data.get('version') == journey_stats.DATA.get('version'),
             'Native ability and stat catalogue versions disagree')
    definition = data.get('unit', {}).get(definition_id)
    _require(definition is not None, 'The exact owned ability definition is unavailable')
    _require(definition.get('rarity') == unit['rarity'], 'Ability definition rarity conflicts with the owned unit')
    skill_tiers = _skills(raw)
    mapped = {}
    for ref in definition.get('skillReferences', []):
        skill = data.get('skill', {}).get(ref['id'])
        _require(skill is not None and bool(skill.get('abilityReference')), 'Native skill-to-ability mapping is unavailable')
        mapped.setdefault(skill['abilityReference'], ref['id'])
    purchased = tuple(value.decode('utf8', 'strict') for value in raw.get(23, []))
    state = unlocks.UnitUnlockState(unit['gear']-1, unit['relic']-1,
            unlocks.rarity_from_protocol(definition['rarity']), skill_tiers, purchased)
    active = {}
    for ref in definition.get('abilityReferences', []):
        identity = ref['id']
        ability = data.get('ability', {}).get(identity)
        _require(ability is not None, 'Native ability graph definition is unavailable')
        if not unlocks.is_unlocked(unlocks.AbilityReference.from_protocol(ref), state,
                                   mapped_skill_id=mapped.get(identity)):
            continue
        kind = ref.get('kind')
        _require(kind in ('leader', 'unique', 'basic', 'special'), 'Native ability family is unavailable')
        if kind == 'leader' and role not in (2, 4):
            continue
        tier = skill_tiers.get(mapped.get(identity), 0) if ability.get('tier') else -1
        _require(tier < len(ability.get('tier', [])) if ability.get('tier') else tier == -1,
                 'Owned skill tier is outside the exact ability definition')
        active[identity] = dict(kind=kind, tier=tier, nativeSkillTier=skill_tiers.get(mapped.get(identity), 0),
                                mappedSkill=mapped.get(identity), unlockVerified=True)
    return active


def resolve(initial, squad, now, *, data=None, era_overcharge_enabled=None):
    """Resolve held owned and qualified loaned inputs, retaining unknown groups.

    nativeKnown covers only starting unit stats/ability ranks. Opening effects,
    automatic turns and score production are outside this component.
    """
    result = dict(units=[], nativeKnown=False, blockers=[], combatReady=False,
                  source='Native0.41.1 ApplyEraLevelDefinition and held account state')
    try:
        _require(type(now) in (int, float) and math.isfinite(now) and now >= 0, 'The server clock is unavailable')
        _require(len(initial.get(84, [])) == 1 and len(initial.get(5, [])) == 1, 'Native Era or inventory state is ambiguous')
        status = decode(first(initial, 84))
        era_id = _identity(status, 1)
        schedule = _schedules().get(era_id)
        era = _eras().get(era_id)
        _require(schedule is not None and era is not None and _seconds(schedule['start']) <= now < _seconds(schedule['end']),
                 'The account has no current supported Era')
        statuses = _statuses(status.get(3, []), loaned=False)
        loan_statuses = _statuses(status.get(8, []), loaned=True)
        shared_loan = _integer(status, 5)
        available = _integer(status, 7)
        result.update(eraId=era_id, loanedEraLevel=shared_loan, overchargePoints=available)
        roster = {}
        for encoded in decode(first(initial, 5)).get(1, []):
            owned = decode(encoded)
            identity = _identity(owned, 1)
            _require(identity not in roster, 'Native inventory repeats an owned unit identity')
            roster[identity] = encoded
        cells = [decode(raw) for raw in decode(squad).get(1, [])]
        _require(bool(cells) and len(cells) <= 5, 'A native character squad is required')
        slots, bases = set(), set()
        definitions = {row['level']: row for row in era['eraLevel']}
        _require(len(definitions) == len(era['eraLevel']), 'The Era level catalogue repeats a level')
        for cell in cells:
            identity, definition_id = _identity(cell, 1), _identity(cell, 2)
            base, slot = definition_id.split(':')[0], _integer(cell, 3)
            _require(base not in bases and slot not in slots and slot < 5, 'The native squad repeats a base or slot')
            bases.add(base);slots.add(slot)
            loaned = definition_id == base + ':LOANED'
            entry = dict(id=identity, definition=definition_id, base=base, owned=not loaned,
                          nativeKnown=False, unitInput=None, skills=None, abilities=None, computed=None,
                          initialState=None, blockers=[], reason=None)
            result['units'].append(entry)
            try:
                _require(not cell.get(6) and not cell.get(15) and not cell.get(18) and not cell.get(19),
                         'Supplied, resumed, inherited or forced-level cell construction is not implemented')
                if loaned:
                    _require(identity == definition_id, 'The loaned squad identity is invalid')
                    matches = [row for row in schedule.get('loaned', []) if row['id'] == base and _seconds(row['expireTime']) > now]
                    _require(len(matches) == 1, 'The current Era does not contain this unexpired loan')
                    held = loan_statuses.get(base, dict(statGroups={}, appliedOverchargePoints=0))
                    entry.update(eraLevel=shared_loan, statGroups=dict(held['statGroups']),
                                 appliedOverchargePoints=held['appliedOverchargePoints'],
                                 eraDefinition=deepcopy(definitions.get(shared_loan)))
                    entry.update(coliseum_loaned_inputs.project_loaned(definition_id,shared_loan,
                                 definitions.get(shared_loan),_integer(cell,12,1),data or _catalogue()))
                    _apply_overcharge(entry,era_id,held,era_overcharge_enabled,data or _catalogue())
                    entry['nativeKnown'] = True
                    continue
                _require(base in era['eraUnitId'] and base in schedule.get('units', []), 'The owned unit is outside the current Era')
                _require(0 < _seconds(schedule.get('unitRelease', {}).get(base, 0)) <= now, 'The owned Era unit is unreleased')
                raw = roster.get(identity)
                _require(raw is not None and _identity(decode(raw), 2) == definition_id, 'The exact owned unit and definition are unavailable')
                held = statuses.get(base, dict(eraLevel=0, statGroups={}, appliedOverchargePoints=0))
                entry.update(eraLevel=held['eraLevel'], statGroups=dict(held['statGroups']),
                             appliedOverchargePoints=held['appliedOverchargePoints'],
                             eraDefinition=deepcopy(definitions.get(held['eraLevel'])))
                projected = project_owned(raw, held['eraLevel'], definitions.get(held['eraLevel']))
                entry.update(projected)
                entry['abilities'] = _abilities(projected['unitInput'], definition_id, decode(raw), _integer(cell, 12, 1), data or _catalogue())
                _apply_overcharge(entry,era_id,held,era_overcharge_enabled,data or _catalogue())
                entry['nativeKnown'] = True
            except (ValueError, KeyError, TypeError, ArithmeticError) as failure:
                entry['reason'] = str(failure)
                entry['blockers'].append(str(failure))
            result['blockers'].extend(f"{base}: {reason}" for reason in entry['blockers'])
        result['nativeKnown'] = bool(result['units']) and all(row['nativeKnown'] for row in result['units'])
    except (ValueError, KeyError, TypeError, ArithmeticError) as failure:
        result['blockers'].append(str(failure))
    return result
