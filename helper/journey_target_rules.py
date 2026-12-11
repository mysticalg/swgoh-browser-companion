"""Native all/selected/self/previous/random/survivability/role preferred targeting, build0.41.1.

Deterministic qualification/reduction over the actual supplied pool. The caller
owns the genuine rule-seed draw; this module consumes no additional RNG.
"""
from journey_targeting_data import DATA_VERSION
from journey_damage import f32
from journey_final_state import health_percent
from journey_encounter_recovery import cvttss2si
from journey_shields import UnitShieldPool, validate_generated_pools, integer, i32


class UnsupportedTargetRule(ValueError):pass


def force_alignment_from_protocol(value):
    if type(value) is not int or value not in (1,2,3):raise UnsupportedTargetRule('Actual native force alignment is required')
    # ForceAlignmentEnum NEUTRAL0/LIGHT1/DARK2, protocol NEUTRAL1/LIGHT2/DARK3.
    return value-1


def current_survivability(unit):
    """CurrentSurvivability1C3DCB0 and CurrentShield1C3DBE0."""
    health=integer(unit.health);permanent=integer(unit.protection)
    if type(getattr(unit,'bonus_shields',None)) is not list:
        raise UnsupportedTargetRule('Actual bonus-shield state is required')
    validate_generated_pools(unit);pool=UnitShieldPool(unit)
    health=min(max(0,health),cvttss2si(unit.stat(1)))
    maximum=max(0,i32(cvttss2si(unit.stat(28))+pool.maximum_bonus))
    shield=min(max(0,i32(max(0,permanent)+pool.bonus)),maximum)
    return i32(health+shield)


def _category(group,categories,required):
    if group is None:return True
    if type(group) is not dict or group.get('exclude') is not False or group.get('categoryId')!=[] or type(group.get('category')) is not list:
        raise UnsupportedTargetRule('Native legacy/group-negated categories are not implemented')
    positive=[];excluded=[]
    for row in group['category']:
        if not isinstance(row.get('categoryId'),str) or not row['categoryId'] or type(row.get('exclude')) is not bool:
            raise UnsupportedTargetRule('Actual native category criteria are required')
        (excluded if row['exclude'] else positive).append(row['categoryId'])
    return not any(tag in categories for tag in excluded) and (all(tag in categories for tag in positive) if required else not positive or any(tag in categories for tag in positive))


def _tags(rows,active,required):
    if type(rows) is not list:raise UnsupportedTargetRule('Native active-effect criteria are required')
    positive=[];excluded=[]
    for row in rows:
        if not isinstance(row.get('tag'),str) or not row['tag'] or type(row.get('exclude')) is not bool:
            raise UnsupportedTargetRule('Actual native active-effect tag criterion is required')
        (excluded if row['exclude'] else positive).append(row['tag'])
    return not any(tag in active for tag in excluded) and (all(tag in active for tag in positive) if required else not positive or any(tag in active for tag in positive))


def _health_ranges(rows):
    if type(rows) is not list:raise UnsupportedTargetRule('Actual native stat ranges are required')
    result=[]
    for row in rows:
        # Protocol stat1 is UNDEFINED0. A defined unit stat would override
        # BattleUnitStateStat; do not confuse stat1 with native max-health1.
        if type(row) is not dict or set(row)!={'stat','battleStat','min','max'} or type(row['stat']) is not int or row['stat']!=1 or type(row['battleStat']) is not int or row['battleStat']!=3:
            raise UnsupportedTargetRule('Only native health-percentage battle-stat ranges are implemented')
        limits=[]
        for key in ('min','max'):
            bound=row[key]
            if bound is None:limits.append(None);continue
            if type(bound) is not dict or set(bound)!={'value','inclusive'} or type(bound['value']) is not int or not -(1<<31)<=bound['value']<1<<31 or type(bound['inclusive']) is not bool:
                raise UnsupportedTargetRule('Actual native signed range value/inclusivity is required')
            # Factory106F9B0..106F9D3: four DOUBLE divisions by10,
            # captured build0.41.1 DecimalScale4, then CVTSD2SS.
            value=float(bound['value'])
            for _ in range(4):value/=10.0
            limits.append((f32(value),bound['inclusive']))
        result.append(tuple(limits))
    return result


def _passes_health_ranges(unit,ranges):
    for minimum,maximum in ranges:
        # GetStatValue1C3F175 -> CurrentHPPercent1C3D990. It clamps HP
        # and performs native Decimal division/multiply before ToSingle.
        value=health_percent(integer(unit.health),unit.stat(1),unit.stat(1))
        if minimum is not None and (value<minimum[0] or value==minimum[0] and not minimum[1]):return False
        if maximum is not None and (value>maximum[0] or value==maximum[0] and not maximum[1]):return False
    return True


def evaluate_preferred_rule(runtime,rule,potential,context,seed):
    from journey_npc_adapter import persistent_effect_active
    if runtime.data.get('version')!=DATA_VERSION or type(seed) is not int or not -(1<<31)<=seed<1<<31:
        raise UnsupportedTargetRule('Version-matched native rule seed is required')
    required={'unitClass','forceAlignment','statValue','activeEffectTagCriteria','requiredActiveEffectTagCriteria','unitSelect','battleSide','category','healthState','battleDeploymentState','id','excludeSelf','excludeSelectedTarget','requiredCategory'}
    if type(rule) is not dict or set(rule)!=required or type(rule.get('unitSelect')) is not int or rule.get('unitSelect') not in (1,2,3,4,5,7,8,9,10):
        raise UnsupportedTargetRule('Only complete native all/selected/self/previous/random/survivability/role rules are implemented')
    if type(rule['forceAlignment']) is not list or type(rule['statValue']) is not list:
        raise UnsupportedTargetRule('Actual native alignment/stat criterion lists are required')
    alignments={force_alignment_from_protocol(value) for value in rule['forceAlignment']}
    ranges=_health_ranges(rule['statValue'])
    if type(rule['excludeSelectedTarget']) is not bool or type(rule['excludeSelf']) is not bool or type(rule['unitClass']) is not list or any(type(value) is not int or value not in (6,7) for value in rule['unitClass']):
        raise UnsupportedTargetRule('Actual native class/self filters are required')
    if any(type(rule[key]) is not int for key in ('battleSide','healthState','battleDeploymentState')) or rule['battleSide'] not in (1,2,3,4,5) or rule['healthState'] not in (1,2,3) or rule['battleDeploymentState'] not in (1,2,3):
        raise UnsupportedTargetRule('Native side/health/deployment rule state is unknown')
    source=context.self_unit
    if runtime.units.get(source.id) is not source or type(potential) is not tuple or len({unit.id for unit in potential})!=len(potential):
        raise UnsupportedTargetRule('Actual native source and ordered candidate pool are required')
    selected=None
    if rule['excludeSelectedTarget'] or rule['unitSelect']==2 and rule['battleSide'] in (1,2,3):
        # PassesAllChecks1C34ECB selects ally28 only for ALLY_SIDE2;
        # every other side uses enemy20. Explicit null is a native value.
        key='selected_ally' if rule['battleSide']==2 else 'selected_enemy'
        if not hasattr(context,key):raise UnsupportedTargetRule('Actual native selected-target context is required')
        selected=getattr(context,key)
        if selected is not None and runtime.units.get(getattr(selected,'id',None)) is not selected:
            raise UnsupportedTargetRule('Selected-target controller is not the current native instance')
    previous=()
    if rule['unitSelect']==5:
        if not hasattr(context,'previous_targets'):raise UnsupportedTargetRule('Actual native previous-target context is required')
        previous=context.previous_targets
        if previous is None:previous=()
        if type(previous) is not tuple or any(runtime.units.get(getattr(unit,'id',None)) is not unit for unit in previous):
            raise UnsupportedTargetRule('Previous-target controllers must be current native instances')
    matched=[]
    for unit in potential:
        if runtime.units.get(unit.id) is not unit or unit.side not in ('player','opponent') or type(unit.fled) is not bool or type(getattr(unit,'deployed',None)) is not bool or type(getattr(unit,'categories',None)) is not set:
            raise UnsupportedTargetRule('Actual current candidate class/deployment/category state is required')
        if unit.fled:continue
        side=rule['battleSide']
        if side==2 and unit.side!=source.side or side==3 and unit.side==source.side or side==4 and unit.side!='player' or side==5 and unit.side!='opponent':continue
        if rule['excludeSelf'] and unit is source or rule['excludeSelectedTarget'] and unit is selected:continue
        if rule['unitClass'] and (type(unit.unit_class) is not int or unit.unit_class not in (0,1)):raise UnsupportedTargetRule('Actual candidate class is required by this rule')
        if rule['unitClass'] and unit.unit_class not in {value-6 for value in rule['unitClass']}:continue
        if alignments:
            if type(getattr(unit,'force_alignment',None)) is not int or unit.force_alignment not in (0,1,2):raise UnsupportedTargetRule('Current native unit alignment is unavailable')
            if unit.force_alignment not in alignments:continue
        health=integer(unit.health);state=rule['healthState'];deployed=rule['battleDeploymentState']
        if state==2 and health<=0 or state==3 and health>0 or deployed==2 and not unit.deployed or deployed==3 and unit.deployed:continue
        if not _passes_health_ranges(unit,ranges):continue
        if not _category(rule['category'],unit.categories,False) or not _category(rule['requiredCategory'],unit.categories,True):continue
        tags={row['tag'] for key in ('activeEffectTagCriteria','requiredActiveEffectTagCriteria') for row in rule[key]}
        active={tag for tag in tags if persistent_effect_active(runtime,unit,tag)}
        if not _tags(rule['activeEffectTagCriteria'],active,False) or not _tags(rule['requiredActiveEffectTagCriteria'],active,True):continue
        matched.append(unit)
    selector=rule['unitSelect']
    if selector==2:return tuple(unit for unit in matched if unit is selected) if rule['battleSide'] in (1,2,3) else ()
    if selector in (9,10):
        chosen=[]
        for unit in matched:
            if type(getattr(unit,'squad_role',None)) is not int or unit.squad_role not in (1,2,3,4,5):raise UnsupportedTargetRule('Actual native squad roles are required')
            if unit.squad_role==(2 if selector==9 else 4):
                chosen.append(unit)
                if selector==9:break
        # Evaluate compares native Unit148 to LEADER0/SUPPORT1. Its
        # IsTargetLimitOne1059E58 table stops only LEADER, not SUPPORT.
        return tuple(chosen)
    if selector==5:return tuple(unit for unit in matched if any(unit is old for old in previous))
    if selector==4:return tuple(unit for unit in matched if unit is source)
    if selector==1:return tuple(matched)
    if not matched:return ()
    if selector in (7,8):
        values=[(unit,current_survivability(unit)) for unit in matched]
        best=(min if selector==7 else max)(value for _,value in values)
        matched=[unit for unit,value in values if value==best]
    # Evaluate1C34150's jump table routes RANDOM and BOTH extrema to
    # 1C343BA: Abs(signed remainder(RandomUnitIndex, qualifying.Count)).
    # Python's negative modulo has different semantics; take abs(seed) first.
    return (matched[abs(seed)%len(matched)],)


def evaluate_survivability_rule(runtime,rule,potential,context,seed):
    """Compatibility entry point restricted to survivability rules."""
    if type(rule) is not dict or rule.get('unitSelect') not in (7,8):
        raise UnsupportedTargetRule('A native lowest/highest survivability rule is required')
    return evaluate_preferred_rule(runtime,rule,potential,context,seed)
