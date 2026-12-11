"""Native QueryUnitValue health/shield/meter branches; no transport."""
import math
from journey_damage import f32
from journey_encounter_recovery import cvttss2si
from journey_shields import UnitShieldPool,validate_generated_pools,integer,i32

class UnsupportedUnitValue(ValueError):pass

POOLS={'HEALTH','SHIELD','SPEED_FILL'}
MODES=('CURRENT_NUMERICAL','CURRENT_PERCENTAGE','MISSING_NUMERICAL','MISSING_PERCENTAGE')

def query(unit,params):
    pools=set(params)&POOLS;modes=set(params)&set(MODES)
    if len(pools)!=1 or len(modes)!=1:raise UnsupportedUnitValue('Exactly one native pool and unit-value query mode is required')
    pool=next(iter(pools));mode=next(iter(modes))
    if pool=='SPEED_FILL':
        current=f32(unit.speed_fill);maximum=1000.0
    else:
        stat=1 if pool=='HEALTH' else 28
        if str(stat) not in unit.stats:raise UnsupportedUnitValue('Native query maximum-stat input is absent')
        maximum_stat=f32(unit.stat(stat))
        if not math.isfinite(maximum_stat):raise UnsupportedUnitValue('Finite native query maximum-stat input is required')
        maximum=cvttss2si(maximum_stat)
        if pool=='HEALTH':current=min(max(0,integer(unit.health)),maximum)
        else:
            validate_generated_pools(unit);shields=UnitShieldPool(unit)
            maximum=i32(maximum+shields.maximum_bonus)
            current=min(max(0,i32(max(0,integer(unit.protection))+shields.bonus)),max(0,maximum))
    current=f32(current);maximum=f32(maximum)
    if not math.isfinite(current):raise UnsupportedUnitValue('Finite native current-pool input is required')
    if mode=='CURRENT_NUMERICAL':return current
    if mode=='MISSING_NUMERICAL':return f32(maximum-current)
    if maximum==0:raise UnsupportedUnitValue('Zero native percentage denominator is not admitted')
    ratio=f32(current/maximum)
    return ratio if mode=='CURRENT_PERCENTAGE' else f32(1.0-ratio)
