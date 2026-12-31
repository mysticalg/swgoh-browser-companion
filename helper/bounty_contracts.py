"""Owned Boba leader-contract admission and one bounded native payout report.

The full ability catalogue proves the leader's contract and Boba's self payout
effect. BattleCriteriaStats.effect_stat is field 3; descriptive tag/count are
fields 1/2. The anniversary task's server evaluator is absent from the native
ChallengeTask schema, so only a refreshed saved objective can prove progress.
This module makes no requests and does not claim that combat was simulated.
"""
from hashlib import sha256

from protocol import decode

BASE = 'BOBAFETT'
CATEGORY = 'profession_bountyhunter'
LEADER_SKILL = 'leaderskill_BOBAFETT'
LEADER_ABILITY = 'leaderability_bobafett_BASE'
PAYOUT_SKILL = 'contractskill_BOBAFETT01'
PAYOUT_ABILITY = 'contractability_bobafett'
COUNTER_TAG = 'contract_complete'
REVISION = 'owned-boba-contract-v1'
SETUP = 'contractability_bobafett_kill_setup_handler_BASE_CE'
ENEMY_SETUP = 'contractability_bobafett_enemy_setup_handler_CE'
TEAM_REWARD = 'contractability_bobafett_kill_handler_team_reward'
TEAM_REWARD_EFFECT = 'contractability_bobafett_tenacity_team_reward'
REQUIRED_TAGS = {'bobafett_bounty_speed', COUNTER_TAG, 'quest_bobafett_contract', 'payout_active'}


def data():
    # Share the existing immutable catalogue cache rather than loading a second
    # large copy. Its full native references include leaders and payouts, which
    # the basic/special-only skill-upgrade catalogue intentionally omits.
    import gac_buff_criteria
    return gac_buff_criteria.data()


def _single(row, number, default=None):
    values = row.get(number, [])
    if len(values) > 1:
        raise ValueError('Duplicate native field')
    return values[0] if values else default


def _name(row, number):
    value = _single(row, number, b'')
    if not isinstance(value, bytes):
        raise ValueError('Invalid native identity')
    return value.decode('utf8')


def _owned(initial):
    packets = initial.get(5, [])
    if len(packets) != 1:
        raise ValueError('One native inventory snapshot is required')
    owned = {}
    for raw in decode(packets[0]).get(1, []):
        unit = decode(raw)
        identifier, definition = _name(unit, 1), _name(unit, 2)
        if not identifier or not definition or identifier in owned:
            raise ValueError('Owned unit identities are missing or ambiguous')
        owned[identifier] = unit
    return owned


def _skills(unit):
    result = {}
    for raw in unit.get(16, []):
        skill = decode(raw)
        identifier, tier = _name(skill, 1), _single(skill, 2, 0)
        if not identifier or identifier in result or type(tier) is not int:
            raise ValueError('Held native skill ranks are ambiguous')
        result[identifier] = tier
    return result


def _available(reference, unit):
    rarity = _single(unit, 8, 0)
    gear = _single(unit, 19, 1)
    relic = _single(decode(_single(unit, 22, b'')), 1, 1)
    if (not all(type(value) is int for value in (rarity, gear, relic))
            or not 1 <= rarity <= 7 or gear < 1 or relic < 1):
        return False
    required_rarity = reference.get('requiredRarity', 8)
    return (reference.get('requiredTier', 1) <= gear
            and (required_rarity in (0, 8) or required_rarity <= rarity)
            and reference.get('requiredRelicTier', 1) <= relic)


def _active(unit, metadata, skills, skill_id, ability_id, kind, catalogue):
    skill_refs = [r for r in metadata.get('skillReferences', []) if r.get('id') == skill_id]
    ability_refs = [r for r in metadata.get('abilityReferences', []) if r.get('id') == ability_id]
    if len(skill_refs) != 1 or len(ability_refs) != 1:
        raise ValueError('Required native skill or ability reference is absent')
    reference = ability_refs[0]
    if (reference.get('kind') != kind or reference.get('requiredSkillTier') != -1
            or reference.get('unlockRecipeId') or reference.get('inheritMappingId')
            or not _available(skill_refs[0], unit) or not _available(reference, unit)):
        raise ValueError('Required native ability gates are not satisfied')
    skill = catalogue['skill'].get(skill_id, {})
    ability = catalogue['ability'].get(ability_id, {})
    tier = skills.get(skill_id, -1)
    if (skill.get('abilityReference') != ability_id or type(tier) is not int
            or not -1 <= tier < len(skill.get('tier', []))
            or tier >= len(ability.get('tier', []))):
        raise ValueError('Held native skill does not resolve to an ability tier')
    for gate in skill.get('tier', [])[:tier + 1]:
        relic = _single(decode(_single(unit, 22, b'')), 1, 1)
        if (gate.get('requiredUnitLevel', 1) > _single(unit, 9, 0)
                or gate.get('requiredUnitRarity', 1) > _single(unit, 8, 0)
                or gate.get('requiredUnitTier', 1) > _single(unit, 19, 1)
                or gate.get('requiredUnitRelicTier', 1) > relic):
            raise ValueError('Held native skill requirements are not satisfied')
    return tier, ability if tier == -1 else ability['tier'][tier]


def _references(row):
    return {reference.get('id') for reference in row.get('effectReference', [])
            if not reference.get('contextIndex')}


def _condition(row, field, condition, value):
    return any(r.get('conditionType') == condition and r.get('conditionValue', '') == value
               for r in row.get(field, []))


def _payout_effect(leader, payout, catalogue):
    effects = catalogue['effect']
    if not {SETUP, ENEMY_SETUP, 'generic_bounty_leader_marker'} <= _references(leader):
        raise ValueError('Boba leader contract is not active; Dead or Alive needs rank 5')
    setup = effects.get(SETUP, {})
    reward = effects.get(TEAM_REWARD, {})
    if (TEAM_REWARD not in _references(setup)
            or not _condition(setup, 'triggerCondition', 35, '')
            or not _condition(setup, 'expirationCondition', 50, 'contract_reward')
            or not _condition(reward, 'triggerCondition', 21, '')
            or TEAM_REWARD_EFFECT not in _references(reward)):
        raise ValueError('Native marked-enemy contract graph is unavailable')
    matches = []
    for handler_id in _references(payout):
        handler = effects.get(handler_id, {})
        if (not _condition(handler, 'triggerCondition', 50, 'contract_reward')
                or not _condition(handler, 'expirationCondition', 50, 'contract_reward')):
            continue
        for effect_id in _references(handler):
            effect = effects.get(effect_id, {})
            tags = {r.get('tag') for r in effect.get('descriptiveTag', []) if not r.get('exclude')}
            targets = effect.get('target', [])
            if (tags != REQUIRED_TAGS or effect.get('type') != 8 or effect.get('chance') != 100
                    or not {'SPEED', 'UNRESISTABLE'} <= set(effect.get('param', []))
                    or len(targets) != 1):
                continue
            target = targets[0]
            if (target.get('unitSelect') != 4 or target.get('battleSide') != 2
                    or target.get('healthState') != 1 or target.get('excludeSelf')
                    or target.get('excludeSelectedTarget')
                    or any(target.get(k) for k in ('category', 'requiredCategory', 'unitClass',
                           'forceAlignment', 'statValue', 'activeEffectTagCriteria',
                           'requiredActiveEffectTagCriteria'))):
                continue
            matches.append((handler_id, effect_id, sorted(tags)))
    if len(matches) != 1:
        raise ValueError('Exactly one native self payout effect is required')
    return matches[0]


def plan(initial):
    """Return current owned Boba admission; never upgrade, enter or report combat."""
    result = dict(eligible=False, reason=None, base=BASE, leaderSlot=0,
                  leaderSkill=LEADER_SKILL, payoutSkill=PAYOUT_SKILL,
                  requiredLeaderRank=5, requiredLeaderTier=3, preparationRequired=False,
                  counterTag=COUNTER_TAG, counterAmount=1, playerCategory=CATEGORY,
                  savedProgressRequired=True, serverEvaluatorKnown=False,
                  executionVerified=False, criteriaRevision=REVISION)
    try:
        catalogue = data()
        owned = _owned(initial)
        candidates = [u for u in owned.values() if _name(u, 2).split(':')[0] == BASE]
        if len(candidates) != 1:
            raise ValueError('One owned Boba Fett is required for the supported contract route')
        unit = candidates[0]
        definition = _name(unit, 2)
        metadata = catalogue['unit'].get(definition, {})
        if metadata.get('combatType') != 1 or CATEGORY not in metadata.get('categories', []):
            raise ValueError('Owned Boba native Bounty Hunter definition is unavailable')
        skills = _skills(unit)
        leader_tier, leader = _active(unit, metadata, skills, LEADER_SKILL, LEADER_ABILITY, 'leader', catalogue)
        result.update(unitId=_name(unit, 1), definition=definition,
                      leaderTier=leader_tier, displayRank=leader_tier + 2)
        if leader_tier < 3:
            result['preparationRequired'] = True
            raise ValueError('Boba Fett Dead or Alive needs rank 5 to activate a contract')
        payout_tier, payout = _active(unit, metadata, skills, PAYOUT_SKILL, PAYOUT_ABILITY, 'unique', catalogue)
        handler_id, effect_id, tags = _payout_effect(leader, payout, catalogue)
        result.update(eligible=True, payoutTier=payout_tier, payoutDisplayRank=payout_tier + 2,
                      leaderAbility=LEADER_ABILITY, payoutAbility=PAYOUT_ABILITY,
                      payoutHandler=handler_id, payoutEffect=effect_id, effectTags=tags,
                      sourceVersion=catalogue.get('version'),
                      contractObjective='Defeat the first enemy to take a turn with a Bounty Hunter ally',
                      contractGraph=[SETUP, ENEMY_SETUP, TEAM_REWARD, TEAM_REWARD_EFFECT, handler_id, effect_id])
    except (ValueError, TypeError, KeyError, AttributeError, UnicodeError) as failure:
        result.update(eligible=False, reason=str(failure))
    return result


def squad_proof(initial, squad, planned=None):
    """Bind current native leader/skill proof to an exact all-owned BH squad."""
    proof = plan(initial)
    if not proof['eligible']:
        return None
    keys = ('unitId', 'definition', 'leaderTier', 'payoutTier', 'payoutEffect', 'sourceVersion')
    if planned is not None and (not isinstance(planned, dict) or not planned.get('eligible')
                               or any(planned.get(k) != proof.get(k) for k in keys)):
        return None
    try:
        if not isinstance(squad, bytes) or not squad:
            return None
        native_squad = decode(squad)
        if _single(native_squad, 4) not in (1, 2, 3, 31):
            return None
        cells = [decode(raw) for raw in native_squad.get(1, [])]
        if not 1 <= len(cells) <= 5:
            return None
        owned, seen_ids, seen_slots, members = _owned(initial), set(), set(), []
        for cell in cells:
            identifier, definition = _name(cell, 1), _name(cell, 2)
            slot, kind = _single(cell, 3, 0), _single(cell, 12, 1)
            if (type(slot) is not int or not 0 <= slot <= 4 or slot in seen_slots
                    or identifier in seen_ids or identifier not in owned
                    or definition != _name(owned[identifier], 2)
                    or _name(cell, 18) or _single(cell, 19, 0)):
                return None
            metadata = data()['unit'].get(definition, {})
            if metadata.get('combatType') != 1 or CATEGORY not in metadata.get('categories', []):
                return None
            if kind != (2 if slot == 0 else 1):
                return None
            if slot == 0 and (identifier != proof['unitId'] or definition != proof['definition']):
                return None
            seen_ids.add(identifier)
            seen_slots.add(slot)
            members.append(dict(slot=slot, unitId=identifier, definition=definition))
        if 0 not in seen_slots:
            return None
        return dict(proof, squadVerified=True, squadHash=sha256(squad).hexdigest(),
                    squadMembers=sorted(members, key=lambda r: r['slot']))
    except (ValueError, TypeError, KeyError, AttributeError, UnicodeError):
        return None


def effect_stats(proof, squad=None):
    """Return exactly one source-bound self payout, never the team reward tag.

    Pass the built squad again at serialization to reject a substituted party.
    This is a bounded native report; a saved checkpoint still decides progress.
    """
    if (not isinstance(proof, dict) or not proof.get('eligible')
            or not proof.get('squadVerified') or proof.get('criteriaRevision') != REVISION
            or proof.get('counterTag') != COUNTER_TAG or proof.get('counterAmount') != 1
            or type(proof.get('counterAmount')) is not int
            or set(proof.get('effectTags', [])) != REQUIRED_TAGS
            or not isinstance(proof.get('squadHash'), str) or len(proof['squadHash']) != 64
            or any(c not in '0123456789abcdef' for c in proof['squadHash'])
            or proof.get('sourceVersion') != data().get('version')):
        raise ValueError('A current squad-bound native contract proof is required')
    if squad is not None and (not isinstance(squad, bytes) or sha256(squad).hexdigest() != proof['squadHash']):
        raise ValueError('Native contract proof does not match the built squad')
    effect = data()['effect'].get(proof.get('payoutEffect'), {})
    tags = {r.get('tag') for r in effect.get('descriptiveTag', []) if not r.get('exclude')}
    if tags != REQUIRED_TAGS:
        raise ValueError('Native contract payout tags changed')
    return {tag: 1 for tag in sorted(tags)}
