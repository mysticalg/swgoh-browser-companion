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


def native_summon_effect_absent(data, ability_id, tier):
    """Prove AbilityContext.HasSummonEffect1717AF0 returns null.

    Constructor17179DC/1717A00 scans selected-rank references. The finder
    recognizes nonempty SummonId, then descends references. This proves only
    the acyclic ordinary case; no summon slot, side or availability is guessed.
    """
    if data.get('version')!='0.41.1:e3_sd4ruRxmH3SwIiNsItA':
        raise UnsupportedAbilityGrants('Native summon context version is unavailable')
    ability=data.get('ability',{}).get(ability_id)
    if not ability or type(tier) is not int or tier < -1 or tier >= len(ability.get('tier',[])):
        raise UnsupportedAbilityGrants('Actual selected native ability rank is required')
    definition=ability['tier'][tier] if tier>=0 else ability
    budget=[4096];known={}
    def scan(refs,path=()):
        if type(refs) is not list:
            raise UnsupportedAbilityGrants('Actual native effect-reference list is required')
        for ref in refs:
            if type(ref) is not dict or not isinstance(ref.get('id'),str) or not ref['id']:
                raise UnsupportedAbilityGrants('Native summon reference identity is unavailable')
            id=ref['id']
            if id in path or len(path)>=64:
                raise UnsupportedAbilityGrants('Native cyclic summon search requires its skip-list handling')
            if id in known:
                if not known[id]:return False
                continue
            budget[0]-=1
            if budget[0]<0:raise UnsupportedAbilityGrants('Native summon search bound exceeded')
            effect=data.get('effect',{}).get(id)
            if not effect or type(effect.get('summonId')) is not str:
                raise UnsupportedAbilityGrants('Actual native effect SummonId is unavailable')
            if effect['summonId']:
                known[id]=False;return False
            if any(effect.get(key) for key in ('effectDefinition','summonEffect','infiniteCycleEffect','replaceTableId')):
                raise UnsupportedAbilityGrants('Native inline/replacement/cyclic summon search is not verified')
            absent=scan(effect.get('effectReference'),path+(id,))
            known[id]=absent
            if not absent:return False
        return True
    return scan(definition.get('effectReference'))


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
            # For an ordinary source cell, the definition's explicit ability
            # ID is the constructed context. inheritMappingId labels a slot
            # offered to inheriting definitions; it does not replace this
            # source ability. Cells with an actual inheritedSource were
            # rejected above and remain unsupported.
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
