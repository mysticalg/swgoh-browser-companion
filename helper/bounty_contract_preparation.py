"""Owned-resource Boba leader preparation, capped at the contract unlock rank.

Only leaderskill_BOBAFETT is admitted. Full native leader/payout references
come from ability-catalogue; CraftSkill recipes come from the existing pinned
skill-upgrade catalogue. Reserve every remaining step before the first request.
"""
import bounty_contracts as contracts
from protocol import decode, first, field, account_snapshot, ALLOWED_METHODS
from farming import balance
from operation_log import emit
import job_control, traincraft

ALLOWED_METHODS.add(('UnitRpc', 'CraftSkill'))
TARGET_TIER = 3
TARGET_RANK = 5
ALLOWED_MATERIALS = {'ability_mat_A', 'ability_mat_B', 'ability_mat_C'}


def recipes():
    import questskills
    return questskills.DATA['recipes']


def _limit(credit_limit):
    if type(credit_limit) is not int or not 0 <= credit_limit <= 10**12:
        raise ValueError('Choose a valid owned-credit limit for the Boba contract unlock')
    return credit_limit


def requirements(initial, profile, credit_limit):
    """Describe the exact remaining rank-5 chain, including owned shortfalls."""
    _limit(credit_limit)
    row = dict(base=contracts.BASE, name='Boba Fett', ability='Dead or Alive',
               skillId=contracts.LEADER_SKILL, rank=TARGET_RANK, targetTier=TARGET_TIER,
               eligible=False, preparationNeeded=True, affordable=False, credits=0,
               creditsShortfall=0, missingMaterials={}, steps=[], reason=None)
    try:
        catalogue = contracts.data()
        candidates = [u for u in contracts._owned(initial).values()
                      if contracts._name(u, 2).split(':')[0] == contracts.BASE]
        if len(candidates) != 1:
            raise ValueError('One owned Boba Fett is required for the supported contract route')
        unit = candidates[0]
        definition = contracts._name(unit, 2)
        metadata = catalogue['unit'].get(definition, {})
        if (metadata.get('combatType') != 1 or contracts.CATEGORY not in metadata.get('categories', [])
                or 'release_era_00_legacy' not in metadata.get('categories', [])):
            raise ValueError('An owned legacy Boba Fett native definition is required')
        skills = contracts._skills(unit)
        current, _ = contracts._active(unit, metadata, skills, contracts.LEADER_SKILL,
                                       contracts.LEADER_ABILITY, 'leader', catalogue)
        row.update(unitId=contracts._name(unit, 1), definition=definition,
                   beforeTier=current, beforeRank=current + 2, level=first(unit, 9),
                   sourceVersion=catalogue.get('version'))
        if current >= TARGET_TIER:
            ready = contracts.plan(initial)
            if not ready['eligible']:
                raise ValueError(ready['reason'])
            row.update(eligible=True, preparationNeeded=False, affordable=True)
            return row
        # Check the actual owned payout as well as the target leader graph.
        # A rank upgrade cannot repair a missing/overridden native ability.
        _, payout = contracts._active(unit, metadata, skills, contracts.PAYOUT_SKILL,
                                      contracts.PAYOUT_ABILITY, 'unique', catalogue)
        leader_ability = catalogue['ability'][contracts.LEADER_ABILITY]
        contracts._payout_effect(leader_ability['tier'][TARGET_TIER], payout, catalogue)
        skill = catalogue['skill'][contracts.LEADER_SKILL]
        held_materials = traincraft.counts(decode(first(initial, 5, b'')), 5)
        needed = {}
        gates = []
        for tier in range(current + 1, TARGET_TIER + 1):
            gate = skill['tier'][tier]
            relic = first(decode(first(unit, 22, b'')), 1, 1)
            native_gate = dict(tier=tier, level=gate.get('requiredUnitLevel', 1),
                               rarity=gate.get('requiredUnitRarity', 1),
                               gear=gate.get('requiredUnitTier', 1),
                               relic=gate.get('requiredUnitRelicTier', 1))
            gates.append(native_gate)
            if (gate.get('isZetaTier') or gate.get('isOmicronTier')
                    or native_gate['level'] > first(unit, 9)
                    or native_gate['rarity'] > first(unit, 8)
                    or native_gate['gear'] > first(unit, 19, 1)
                    or native_gate['relic'] > relic):
                row['requiredGates'] = gates
                raise ValueError('Boba rank 5 requires an unmet native level, rarity, gear or relic gate; no upgrade sent')
            recipe_id = gate.get('recipeId')
            recipe = recipes().get(recipe_id, {})
            # CanUpgradeAbilityOnUnit uses the legacy skill gates above, not
            # recipe.RequiredEraLevel. Do not apply Era levels 15/35/50/65 here.
            if (recipe.get('type') != 6 or recipe.get('craftRequirement')
                    or recipe.get('unlockLevel', 0) > profile.get('level', 0)
                    or not recipe.get('ingredients')):
                raise ValueError('Boba leader rank has no admitted native owned-material recipe')
            credits, materials = 0, {}
            for item in recipe['ingredients']:
                quantity = item.get('minQuantity')
                if type(quantity) is not int or quantity <= 0 or quantity != item.get('maxQuantity'):
                    raise ValueError('Boba leader recipe has an unverified native quantity')
                if item.get('type') == 3 and item.get('id') == 'GRIND':
                    credits += quantity
                elif item.get('type') == 7 and item.get('id') in ALLOWED_MATERIALS:
                    identifier = item['id']
                    materials[identifier] = materials.get(identifier, 0) + quantity
                else:
                    raise ValueError('Boba contract preparation allows owned credits and Mk I/II/III materials only')
            if not materials:
                raise ValueError('Boba leader recipe has no verified owned ability materials')
            row['credits'] += credits
            for identifier, quantity in materials.items():
                needed[identifier] = needed.get(identifier, 0) + quantity
            row['steps'].append(dict(tier=tier, recipeId=recipe_id, credits=credits, materials=materials))
        row.update(eligible=True, requiredGates=gates, materials=needed,
                   creditsShortfall=max(0, row['credits'] - min(credit_limit, balance(profile, 1))),
                   missingMaterials={identifier: quantity - held_materials.get(identifier, 0)
                                     for identifier, quantity in needed.items()
                                     if held_materials.get(identifier, 0) < quantity})
        row['affordable'] = not row['creditsShortfall'] and not row['missingMaterials']
        if not row['affordable']:
            missing = []
            if row['creditsShortfall']:
                missing.append(f"{row['creditsShortfall']:,} credits within the remaining allowance")
            missing.extend(f'{quantity} {identifier}' for identifier, quantity in sorted(row['missingMaterials'].items()))
            row['reason'] = 'Boba contract unlock needs ' + ', '.join(missing)
    except (ValueError, TypeError, KeyError, AttributeError, UnicodeError, IndexError) as failure:
        row.update(eligible=False, affordable=False, reason=str(failure))
    return row


def quote(initial, profile, credit_limit, *, requirements_only=False):
    """Quote the whole remaining native chain, never a partial resource spend."""
    row = requirements(initial, profile, credit_limit)
    if not row['eligible'] or not row['preparationNeeded']:
        return None
    return row if requirements_only or row['affordable'] else None


def craft_quote(session, profile, row):
    """Apply a fresh exact quote and reconcile every rank/material/currency debit."""
    fresh = quote(session._initial, profile, row.get('credits', 0))
    if fresh is None or fresh != row:
        return profile, dict(activity='Boba contract unlock preparation', status='blocked',
                             reason='The owned Boba leader quote changed; no upgrade sent',
                             creditsSpent=0, crystalsSpent=0, error=None)
    spent, crystals, error, verified = 0, 0, None, 0
    for step in row['steps']:
        job_control.checkpoint()
        before = {c['type']: c['quantity'] for c in profile['currencies']}
        before_materials = traincraft.counts(decode(first(session._initial, 5, b'')), 5)
        try:
            session.rpc('UnitRpc', 'CraftSkill', field(1, row['unitId'])
                        + field(2, contracts.LEADER_SKILL) + field(3, step['tier']))
            profile = account_snapshot(session)
        except Exception:
            error = 'Boba leader upgrade could not be confirmed; stopped without retrying'
            break
        debit = before.get(1, 0) - balance(profile, 1)
        spent += max(0, debit)
        crystals += max(0, before.get(2, 0) - balance(profile, 2))
        try:
            after_materials = traincraft.counts(decode(first(session._initial, 5, b'')), 5)
            unit = contracts._owned(session._initial).get(row['unitId'])
            ranks = contracts._skills(unit) if unit is not None else None
            identity_matches = unit is not None and contracts._name(unit, 2) == row['definition']
            currency_kinds = set(before) | {c['type'] for c in profile['currencies']}
            currency_matches = all(before.get(kind, 0) - balance(profile, kind)
                                   == (step['credits'] if kind == 1 else 0) for kind in currency_kinds)
            material_matches = all(before_materials.get(identifier, 0) - after_materials.get(identifier, 0)
                                   == step['materials'].get(identifier, 0)
                                   for identifier in set(before_materials) | set(after_materials))
            if (not identity_matches or ranks is None or ranks.get(contracts.LEADER_SKILL) != step['tier']
                    or not currency_matches or not material_matches or spent > row['credits']):
                raise ValueError('Native rank or debit mismatch')
        except (ValueError, TypeError, KeyError, AttributeError, UnicodeError):
            error = 'Boba leader rank or debit did not match the native quote; stopped without retrying'
            break
        verified += 1
        emit(f"Boba Fett · Dead or Alive rank {step['tier'] + 2} verified · {debit:,} credits", 'success')
    ready = contracts.plan(session._initial)
    if not error and not ready['eligible']:
        error = 'Boba rank chain finished but the owned contract graph could not be confirmed'
    result = dict(activity='Boba contract unlock preparation', base=contracts.BASE,
                  skillId=contracts.LEADER_SKILL, beforeRank=row['beforeRank'], rank=TARGET_RANK,
                  status='unverified' if error else 'upgraded', stepsVerified=verified,
                  creditsSpent=spent, crystalsSpent=crystals, error=error,
                  contractReady=bool(ready['eligible']))
    if error:
        result.update(reconciliationNeeded=True, spendingUncertain=True)
    return profile, result


def pending(initial, profile):
    import questcombat
    return any(row.get('kind') == 'bounty-contract' and row.get('remaining', 0) > 0
               for row in questcombat.conditions(initial, profile))


def run(session, payload, progress):
    if set(payload) - {'creditLimit'}:
        raise ValueError('Unknown Boba contract preparation option')
    limit = _limit(payload.get('creditLimit', 0))
    profile = account_snapshot(session)
    results, spent, crystals, upgraded, error = [], 0, 0, 0, None
    if pending(session._initial, profile):
        row = requirements(session._initial, profile, limit)
        if row['eligible'] and row['affordable'] and row['preparationNeeded']:
            progress(dict(current='Unlock Boba Fett leader contract with owned materials',
                          results=[], creditsSpent=0, crystalsSpent=0, running=True))
            profile, result = craft_quote(session, profile, row)
            results.append(result)
            spent, crystals, error = result.get('creditsSpent', 0), result.get('crystalsSpent', 0), result.get('error')
            upgraded = int(result['status'] == 'upgraded')
        elif row['preparationNeeded']:
            results.append(dict(row, activity='Boba contract unlock preparation', status='blocked'))
    return profile, dict(results=results, abilitiesUpgraded=upgraded, creditsSpent=spent,
                         crystalsSpent=crystals, running=False, error=error)
