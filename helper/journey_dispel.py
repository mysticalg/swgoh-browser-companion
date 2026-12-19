"""Native persistent-group dispel selection, build0.41.1; no transport."""
from journey_native_stats import PROTOCOL_TO_INTERNAL


class UnsupportedDispel(ValueError):pass


NATIVE_TYPES={3:0,4:1,9:2,8:4,6:6,18:17,20:19}


def stat_order(value):
    # BattleEffectTypeDO.CompareTo105C77B..105C7C1 sorts NONE0 last.
    if type(value) is not int or not 0<=value<=255:raise UnsupportedDispel('Actual native stat byte is required')
    return 256 if value==0 else value


def group_key(effect,definitions):
    if type(effect.kind) is not int or effect.kind not in NATIVE_TYPES:
        raise UnsupportedDispel('Native dispel removal for this persistent effect type is not implemented')
    if effect.kind==8:
        if type(effect.stat) is not int or effect.stat not in PROTOCOL_TO_INTERNAL:raise UnsupportedDispel('Actual numeric-effect protocol stat is required')
        stat=PROTOCOL_TO_INTERNAL[effect.stat]
    elif effect.kind==18:
        definition=definitions.get(effect.id)
        if not definition or definition.get('type')!=18:raise UnsupportedDispel('Actual bonus-protection effect grouping definition is required')
        flags=set(definition.get('param',[]));chosen=flags&{'MAX_HEALTH','MAX_SHIELD'}
        if len(chosen)!=1:raise UnsupportedDispel('Native bonus-protection grouping stat is ambiguous')
        stat=1 if 'MAX_HEALTH' in chosen else 25
    elif effect.kind==20:stat=1 # The admitted health-limit definition requires MAX_HEALTH.
    else:stat=0
    return NATIVE_TYPES[effect.kind],stat_order(stat)


def select_effects(effects,wanted,limit,definitions):
    if type(limit) is not int or not 0<=limit<1<<31:raise UnsupportedDispel('Native nonnegative int32 dispel quota is required')
    if not limit:return []
    # ClearEffects1AEA22F..1AEA423 snapshots matching instances by sorted
    # BattleEffectTypeDO group and stored within-group order before removing
    # any. Recovery is not consulted by that key's CompareTo implementation.
    candidates=[effect for effect in effects if effect.tags&wanted]
    return sorted(candidates,key=lambda effect:group_key(effect,definitions))[:limit]
