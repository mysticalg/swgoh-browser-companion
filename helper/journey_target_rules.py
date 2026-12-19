"""Native all/selected/self/previous/random/survivability/role preferred targeting, build0.41.1.

Deterministic qualification/reduction over the actual supplied pool. The caller
owns the genuine rule-seed draw; this module consumes no additional RNG.
"""
import math
from journey_targeting_data import DATA_VERSION
from journey_damage import f32
from journey_final_state import health_percent, turn_percent
from journey_encounter_recovery import cvttss2si
from journey_shields import UnitShieldPool, validate_generated_pools, integer, i32


class UnsupportedTargetRule(ValueError):pass


def unit_class_criteria(values):
    if type(values) is not list or any(type(value) is not int or value not in (6,7) for value in values):
        raise UnsupportedTargetRule('Actual native standard/commander class criteria are required')
    return frozenset(value-6 for value in values)


def passes_unit_class(unit,criteria):
    if not criteria:return True
    if type(getattr(unit,'unit_class',None)) is not int or unit.unit_class not in (0,1):
        raise UnsupportedTargetRule('Actual candidate class is required by this rule')
    return unit.unit_class in criteria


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


def stat_ranges(rows):
    if type(rows) is not list:raise UnsupportedTargetRule('Actual native stat ranges are required')
    result=[]
    for row in rows:
        if type(row) is not dict or set(row)!={'stat','battleStat','min','max'} or type(row['stat']) is not int or not -(1<<31)<=row['stat']<1<<31 or type(row['battleStat']) is not int:
            raise UnsupportedTargetRule('Actual native stat-range query is required')
        # Factory106F8B7 checks recognized battle-state queries FIRST.
        # The UnitStat field is ignored in those cases (including its default
        # MAX_HEALTH1). Only undefined BattleStat1 falls back to UnitStat.
        if row['battleStat'] in (2,3,4,5,6):kind,key='battle',row['battleStat']
        elif row['battleStat']==1 and 1<=row['stat']<=62:kind,key='unit',row['stat']
        else:raise UnsupportedTargetRule('Unknown native stat-range query is not implemented')
        limits=[]
        for name in ('min','max'):
            bound=row[name]
            if bound is None:limits.append(None);continue
            if type(bound) is not dict or set(bound)!={'value','inclusive'} or type(bound['value']) is not int or not -(1<<31)<=bound['value']<1<<31 or type(bound['inclusive']) is not bool:
                raise UnsupportedTargetRule('Actual native signed range value/inclusivity is required')
            value=float(bound['value'])
            for _ in range(4):value/=10.0
            limits.append((f32(value),bound['inclusive']))
        result.append((kind,key,*limits))
    return result


def _finite_stat(value):
    if type(value) not in (int,float):raise UnsupportedTargetRule('Actual finite native query value is required')
    try:value=f32(value)
    except (ValueError,OverflowError):raise UnsupportedTargetRule('Actual finite native query value is required') from None
    if not math.isfinite(value):raise UnsupportedTargetRule('Nonfinite native query value is not admitted')
    return value


def current_shield_percent(unit):
    """CurrentShieldPercent1C3DE20, including generated bonus pools."""
    if type(getattr(unit,'bonus_shields',None)) is not list:
        raise UnsupportedTargetRule('Actual bonus-shield state is required')
    validate_generated_pools(unit);pool=UnitShieldPool(unit)
    maximum=lambda:i32(cvttss2si(_finite_stat(unit.stat(28)))+pool.maximum_bonus)
    if maximum()<=0:return 0.0
    permanent=max(0,integer(unit.protection));bonus=pool.bonus
    current=min(max(0,i32(permanent+bonus)),max(0,maximum()))
    denominator=maximum()
    if denominator<=0:raise UnsupportedTargetRule('Positive current native shield denominator is required')
    return f32(f32(f32(current)/f32(denominator))*100.0)


def stat_range_value(unit,kind,key):
    if kind=='unit':
        if type(key) is not int or not 1<=key<=62:raise UnsupportedTargetRule('Actual protocol unit-stat ID is required')
        return _finite_stat(unit.stat(key)) # Protocol IDs, not native enum ordinals.
    if kind!='battle':raise UnsupportedTargetRule('Unknown native stat-range query family')
    if key==2:
        # GetStatValue1C3F189..1C3F1B8: current nonnegative HP clamped to
        # CVTTSS2SI(modified max HP), then CVTDQ2PS. Preserve overflow.
        return f32(min(max(0,integer(unit.health)),cvttss2si(_finite_stat(unit.stat(1)))))
    if key==3:return health_percent(integer(unit.health),unit.stat(1),unit.stat(1))
    if key==4:return _finite_stat(unit.speed_fill) # Stored float208, not a percentage.
    if key==5:return turn_percent(_finite_stat(unit.speed_fill),unit_speed_fill_max=1000.0) # Verified build0.41.1 constant.
    if key==6:return current_shield_percent(unit)
    raise UnsupportedTargetRule('Native stat-range battle query is not implemented')


def passes_stat_ranges(unit,ranges):
    for kind,key,minimum,maximum in ranges:
        value=stat_range_value(unit,kind,key)
        if minimum is not None and (value<minimum[0] or value==minimum[0] and not minimum[1]):return False
        if maximum is not None and (value>maximum[0] or value==maximum[0] and not maximum[1]):return False
    return True


def _health_ranges(rows):
    """Compatibility helper limited to native HEALTH_PERCENT predicates."""
    ranges=stat_ranges(rows)
    if any(kind!='battle' or key!=3 for kind,key,_,_ in ranges):raise UnsupportedTargetRule('A native health-percentage range is required')
    return [row[2:] for row in ranges]


def _passes_health_ranges(unit,ranges):
    return passes_stat_ranges(unit,[('battle',3,*limits) for limits in ranges])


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
    ranges=stat_ranges(rule['statValue'])
    classes=unit_class_criteria(rule['unitClass'])
    if type(rule['excludeSelectedTarget']) is not bool or type(rule['excludeSelf']) is not bool:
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
        if not passes_unit_class(unit,classes):continue
        if alignments:
            if type(getattr(unit,'force_alignment',None)) is not int or unit.force_alignment not in (0,1,2):raise UnsupportedTargetRule('Current native unit alignment is unavailable')
            if unit.force_alignment not in alignments:continue
        health=integer(unit.health);state=rule['healthState'];deployed=rule['battleDeploymentState']
        if state==2 and health<=0 or state==3 and health>0 or deployed==2 and not unit.deployed or deployed==3 and unit.deployed:continue
        if not passes_stat_ranges(unit,ranges):continue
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


def evaluate_preferred_rules(runtime,rules,potential,context,seed):
    """Evaluate(IEnumerable)1C345D0: rule-major order, no deduplication."""
    if type(rules) is not list:raise UnsupportedTargetRule('Actual ordered native target rules are required')
    output=[]
    for rule in rules:output.extend(evaluate_preferred_rule(runtime,rule,potential,context,seed))
    return tuple(output)


def evaluate_survivability_rule(runtime,rule,potential,context,seed):
    """Compatibility entry point restricted to survivability rules."""
    if type(rule) is not dict or rule.get('unitSelect') not in (7,8):
        raise UnsupportedTargetRule('A native lowest/highest survivability rule is required')
    return evaluate_preferred_rule(runtime,rule,potential,context,seed)
