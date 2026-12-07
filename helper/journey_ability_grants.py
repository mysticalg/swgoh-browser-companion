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
