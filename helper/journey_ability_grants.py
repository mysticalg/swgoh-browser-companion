"""Static proof of the ordinary fresh native grant collector's empty case.

UnitDefinition.Factory.AddGrantedAbilities1082020 inspects every ability's
BASE direct effect references, not chosen tier effects or recursively linked
children. UnitDO factories clone every definition grant; AssignSquad's
GetAllGrantedAbilitiesForUnit1D855A0 scans all player/encounter source units.
This proves emptiness only. Nonempty grants require actual object provenance
and targeting/leader rules; equal ability IDs are not reference identity.
"""


class UnsupportedAbilityGrants(ValueError):
    pass


def empty_ordinary_collector(state, definitions, data):
    """True only if all ordinary source definitions have zero direct grants."""
    if data.get('version') != '0.41.1:e3_sd4ruRxmH3SwIiNsItA':
        raise UnsupportedAbilityGrants('Native grant-collector version is not verified')
    cells = list(state['playerCells'])
    for encounter in state['encounters']:
        cells.extend(encounter['cells'])
    for cell in cells:
        if cell.get('inheritedSource'):
            raise UnsupportedAbilityGrants('Inherited native UnitDO grant membership is not established')
        definition = definitions.get(cell['definition'])
        if not definition or 'abilityReferences' not in definition:
            raise UnsupportedAbilityGrants('Complete native definition ability references are required')
        for reference in definition['abilityReferences']:
            if reference.get('inheritMappingId'):
                raise UnsupportedAbilityGrants('Inherited native ability grant membership is not established')
            ability = data.get('ability', {}).get(reference['id'])
            if not ability or 'effectReference' not in ability:
                raise UnsupportedAbilityGrants('Native base ability effects are required for grant proof')
            for effect_ref in ability['effectReference']:
                effect = data.get('effect', {}).get(effect_ref['id'])
                if effect is None:
                    raise UnsupportedAbilityGrants('Native direct grant effect definition is absent')
                if effect.get('type') == 19:
                    return False
    return True


def ordinary_context_order(definition, active, *, version, empty_grants,
                           additional_abilities, equipped_mods, inherited_source,
                           resumed):
    """Native base iterator order for the proven ordinary modless fresh case.

    UnitDO limit-break/unique iterators preserve definition reference order.
    StatModEquipmentSetDO can add unique contexts; nonempty sets need their
    actual ability construction. Grants/additional contexts remain separate.
    Never sort by ID, cooldown, AI eligibility or display priority here.
    """
    if version != '0.41.1:e3_sd4ruRxmH3SwIiNsItA':
        raise UnsupportedAbilityGrants('Native context-order version is not verified')
    if type(additional_abilities) not in (tuple, list) or any(type(flag) is not bool for flag in (empty_grants, equipped_mods, inherited_source, resumed)):
        raise UnsupportedAbilityGrants('Explicit native addition membership and lifecycle inputs are required')
    if empty_grants is not True or additional_abilities or equipped_mods or inherited_source or resumed:
        raise UnsupportedAbilityGrants('Fresh ordinary context order requires proven empty additions/mods/grants and no inherited or resumed state')
    refs = definition.get('abilityReferences')
    if type(refs) is not list:
        raise UnsupportedAbilityGrants('Complete native ability references are required')
    result = {}
    for kind in ('special', 'unique'):
        ids = tuple(row['id'] for row in refs if row.get('kind') == kind and row['id'] in active)
        expected = {id for id, row in active.items() if row.get('kind') == kind}
        if len(ids) != len(set(ids)) or set(ids) != expected or any(active[id].get('kind') != kind for id in ids):
            raise UnsupportedAbilityGrants('Native context references are duplicated, incomplete or inconsistent')
        result[kind] = ids
    return result
