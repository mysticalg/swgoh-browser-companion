"""Read-only admission of actual Coliseum inputs for the local executor.

Every returned enemy reference and reachable effect participates. An accepted
server score or a catalogue's empty special-handler list proves no combat.
"""
from copy import deepcopy
import coliseum_era_inputs
import coliseum_enemy_inputs
import journey_combat as combat
import journey_stats


def graph_issues(ability_id,tier,*,data=None,passive=False):
    data=data or combat.catalogue()
    ability=data.get('ability',{}).get(ability_id)
    if not ability:return [dict(kind='missing-ability',ability=ability_id,reason='Native ability definition is unavailable')]
    issues=[]
    if type(tier) is not int or tier < -1 or tier >= len(ability.get('tier',[])):
        return [dict(kind='ability-tier',ability=ability_id,reason='Native ability rank is outside the definition')]
    # Ability admission and each effect are independent. A parent wrapper's
    # first failure must not hide another required mechanic on a later branch.
    try:combat.ability_plan(ability_id,tier,data,passive=passive,defer_triggered_effects=True)
    except combat.UnsupportedCombat as error:
        issues.append(dict(kind='ability-admission',ability=ability_id,reason=str(error)))
    active=ability['tier'][tier] if tier>=0 else ability
    visited=set();pending=[r['id'] for r in active.get('effectReference',[])]
    while pending:
        identity=pending.pop()
        if identity in visited:continue
        visited.add(identity)
        if len(visited)>20000:raise ValueError('Native graph inspection exceeded its bounded source size')
        effect=data.get('effect',{}).get(identity)
        if not effect:
            issues.append(dict(kind='missing-effect',ability=ability_id,effect=identity,reason='Native effect definition is unavailable'))
            continue
        leaf=deepcopy(effect);leaf['effectReference']=[]
        try:combat.validate_effect({identity:leaf},identity,defer_triggered_effects=False)
        except combat.UnsupportedCombat as error:
            issues.append(dict(kind='effect',ability=ability_id,effect=identity,effectType=effect.get('type'),reason=str(error)))
        pending.extend(row['id'] for row in effect.get('effectReference',[]))
    return issues


def inspect(state,initial,squad,now,*,data=None):
    """Return precise component blockers without sending an account request."""
    data=data or combat.catalogue()
    if state.get('battleType')!=11:raise ValueError('Native Coliseum battle type is required')
    era=coliseum_era_inputs.resolve(initial,squad,now,data=data)
    enemies=coliseum_enemy_inputs.resolve(state)
    report=dict(combatReady=False,playerInputs=era,enemyInputs=enemies['units'],abilities=[],issues=[],
                qualification='Preflight only. No turns, battle result or account mutation executed.')
    for issue in era['blockers']:report['issues'].append(dict(kind='player-input',reason=issue))
    for issue in enemies['blockers']:report['issues'].append(dict(kind='enemy-input',reason=issue))
    for row in era['units']:
        for identity,reference in (row.get('abilities') or {}).items():
            problems=graph_issues(identity,reference['tier'],data=data,passive=reference['kind'] in ('unique','leader'))
            report['abilities'].append(dict(side='player',unit=row['base'],ability=identity,tier=reference['tier'],kind=reference['kind'],issues=problems))
            report['issues'].extend(problems)
    definitions={row['id']:row for row in state.get('definitions',[])}
    for encounter in state.get('encounters',[]):
        for cell in encounter['cells']:
            definition=definitions.get(cell['definition'])
            if definition is None:
                report['issues'].append(dict(kind='enemy-definition',unit=cell['definition'],reason='Returned native enemy definition is missing'))
                continue
            skills={r['id']:r['tier'] for r in cell.get('skills',[])}
            mapped={data['skill'][r['id']]['abilityReference']:r['id'] for r in definition.get('skillReferences',[]) if r['id'] in data.get('skill',{})}
            for reference in definition.get('abilityReferences',[]):
                identity=reference['id'];ability=data.get('ability',{}).get(identity,{})
                if reference['kind']=='leader' and cell['role'] not in (2,4):continue
                tier=skills.get(mapped.get(identity),0) if ability.get('tier') else -1
                problems=graph_issues(identity,tier,data=data,passive=reference['kind'] in ('unique','leader'))
                report['abilities'].append(dict(side='opponent',unit=definition['id'],ability=identity,tier=tier,kind=reference['kind'],issues=problems))
                report['issues'].extend(problems)
    # These controller adapters still explicitly admit ordinary PvE only.
    # Leaf graph support cannot erase these separate execution dependencies.
    report['issues'].extend([
        dict(kind='controller',reason='Coliseum type 11 NPC targeting and chance configuration are not connected'),
        dict(kind='controller',reason='Coliseum terminal state and result serialization are not connected')])
    return report
