"""Bind actual catalogue/current runtime inputs to native ordinary PvE AI.

No account operations, inferred ability unlocks or invented win conditions.
AbilityContext construction/grant flags are explicit: a missing mapped skill
can fail UnitDO.IsAbilityUnlocked even though constructed contexts default0.
"""
from dataclasses import dataclass, fields
from types import SimpleNamespace
from journey_damage import f32
from journey_final_state import health_percent
from journey_target_selection import valid_targets, calculate_and_set, TargetHooks
from journey_targeting_data import catalogue as targeting_catalogue
import journey_npc_moves as npc


_previous_records = {name: globals().get(name) for name in ('ContextSnapshot', 'AvailabilityQueries')}


@dataclass(frozen=True)
class ContextSnapshot:
    context_id: str
    definition_id: str
    skill_tier: int
    cooldown: int
    has_been_granted: bool
    ultimate_charge: float


@dataclass(frozen=True)
class AvailabilityQueries:
    """Actual current controller queries, not desired decision outcomes.

    Each callback receives (runtime, owner, native_ai_context). Missing queries
    remain unknown; the full native tree must not replace them with false.
    """
    reinforce_available: object = None
    summon_available: object = None


# Native context captures may outlive an idle feature reload. Preserve their
# exact immutable schemas so held/imported instances remain typed inputs.
for _name, _previous in _previous_records.items():
    if _previous is not None:
        _fresh = globals()[_name]
        if [(f.name, f.type, f.default, f.default_factory, f.init, f.kw_only) for f in fields(_previous)] != [
                (f.name, f.type, f.default, f.default_factory, f.init, f.kw_only) for f in fields(_fresh)]:
            raise RuntimeError('Native NPC input record schema changed; restart the helper')
        globals()[_name] = _previous
del _name, _previous, _previous_records
if '_fresh' in globals():del _fresh


def persistent_effect_active(runtime, unit, tag):
    """IsEffectActive's positive live tag count, never category/base tags."""
    if runtime.units.get(unit.id) is not unit or not isinstance(tag,str) or not tag:
        raise npc.UnsupportedNpcMove('Actual native persistent-tag controller/query is required')
    found=False
    for effect in _active_effects(unit,runtime.data):
        rows=runtime.data['effect'][effect.id].get('descriptiveTag',[])
        if any(row.get('exclude') or not isinstance(row.get('tag'),str) or not row['tag'] for row in rows):
            raise npc.UnsupportedNpcMove('Native persistent descriptive-tag metadata is unavailable')
        if effect.tags!={row['tag'] for row in rows}:
            raise npc.UnsupportedNpcMove('Native applied persistent-tag identity is unavailable')
        if tag in effect.tags:found=True
    return found


def retained_summon_available(runtime, owner, context):
    """Native availability's proven all-cached-summon-fields-null branch.

    Native171B485..171B5EE traverses current primary then eligible specials.
    A nonnull cached summon needs its native side/marker query; it is not true
    just because the graph can summon. Unknown or changed contexts stay guarded.
    """
    primary,specials=retained_runtime_contexts(runtime,owner)
    if not isinstance(context,npc.Context) or context.self_unit is not runtime.units.get(owner):
        raise npc.UnsupportedNpcMove('Actual retained native summon AI context is required')
    active=_active_effects(runtime.units[owner],runtime.data)
    original_primary=ability_snapshot(runtime.data,primary,active_effects=active)
    original_specials=tuple(ability_snapshot(runtime.data,row,active_effects=active) for row in specials)
    if context.original_primary!=original_primary or context.original_specials!=original_specials or context.primary not in (None,original_primary) or any(row not in original_specials for row in context.specials):
        raise npc.UnsupportedNpcMove('Current native summon context capture changed')
    rows=(() if context.primary is None else (context.primary,))+context.specials
    for ability in rows:
        row=runtime.units[owner].abilities[ability.definition_id]
        if type(row.get('nativeSummonProofTier')) is not int or row['nativeSummonProofTier']!=row.get('tier'):
            raise npc.UnsupportedNpcMove('Native summon proof does not match the current effect-graph rank')
        proof=row.get('nativeSummonEffectAbsent')
        if proof is not True:
            raise npc.UnsupportedNpcMove('Summon-bearing or unknown native context needs the actual summon-controller query: '+ability.definition_id)
    return False


def retained_reinforce_available(runtime, owner, context):
    """CanReinforce13F3BF0's proven fresh-empty-pool branch.

    Missing/empty native owner lists return false before marker lookup. A
    nonempty pool needs the actual remaining pool/marker controller state;
    neither deployment availability nor successful reinforcement is inferred.
    """
    if runtime.data.get('version')!=npc.DATA_VERSION or getattr(runtime,'native_input_connected',False) is not True or type(getattr(runtime,'native_input_battle_type',None)) is not int or runtime.native_input_battle_type not in (1,11) or not isinstance(context,npc.Context) or context.self_unit is not runtime.units.get(owner):
        raise npc.UnsupportedNpcMove('Actual connected native reinforcement input/context is required')
    membership=getattr(runtime,'native_initial_reinforcement_membership',None)
    pools=getattr(runtime,'native_initial_reinforcements',None)
    encounter=getattr(runtime,'native_reinforcement_input_encounter',None)
    captured=getattr(runtime,'native_input_units',None)
    if type(membership) is not dict or set(membership)!=set(runtime.units) or type(captured) is not dict or set(captured)!=set(runtime.units) or type(pools) is not dict or set(pools)!={'player','opponent'} or not isinstance(encounter,str) or not encounter:
        raise npc.UnsupportedNpcMove('Complete fresh native reinforcement constructor inputs are unavailable')
    if str(getattr(runtime,'native_current_encounter_id',encounter))!=encounter:
        raise npc.UnsupportedNpcMove('Reinforcement availability requires current encounter pool capture')
    for id,unit in runtime.units.items():
        if membership[id]!=(unit.side,unit.squad_role) or type(unit.squad_role) is not int or unit.squad_role not in (1,2,3,4,5) or captured[id].get('resumed') is not False:
            raise npc.UnsupportedNpcMove('Native reinforcement side/role/resume membership changed')
    for side,pool in pools.items():
        expected=tuple(id for id,(unit_side,role) in membership.items() if unit_side==side and role==5)
        if type(pool) is not tuple or pool!=expected:
            raise npc.UnsupportedNpcMove('Native reinforcement constructor pool membership is inconsistent')
    side=runtime.units[owner].side
    if side not in pools:raise npc.UnsupportedNpcMove('Actual reinforcement turn owner is unavailable')
    if pools[side]:
        raise npc.UnsupportedNpcMove('A nonempty native reinforcement pool needs its current deployment-marker query')
    return False


def _bool(value):
    if type(value) is not bool:
        raise npc.UnsupportedNpcMove('Explicit native current ability flag is required')
    return value


def _active_effects(unit, data):
    """Actual installed runtime effects with known definition/type identity."""
    rows = []
    for effect in unit.effects:
        definition = data.get('effect', {}).get(effect.id)
        if not definition or type(effect.kind) is not int or effect.kind != definition.get('type'):
            raise npc.UnsupportedNpcMove('Installed native effect identity/type is not established')
        rows.append(effect)
    return tuple(rows)


def ability_snapshot(data, snapshot, *, active_effects):
    """Actual AbilityDO/AIParams plus explicit current AbilityContext state.

    AIParamsFactory104C690 consumes ONLY modern preferred-rule lists and
    boolean fields, preserving list order/interned string contents; obsolete
    singleton fields are not alternate fallbacks. Blocking ID comes from the
    selected tier when it exists, even when that override is empty.
    """
    if data.get('version') != npc.DATA_VERSION or not isinstance(snapshot, ContextSnapshot):
        raise npc.UnsupportedNpcMove('Version-matched native ability/context metadata is required')
    definition = data.get('ability', {}).get(snapshot.definition_id)
    if not definition or not snapshot.context_id:
        raise npc.UnsupportedNpcMove('Actual constructed AbilityContext identity/definition is absent')
    if type(snapshot.skill_tier) is not int or snapshot.skill_tier < -1:
        raise npc.UnsupportedNpcMove('Actual native context skill tier is required')
    tiers = definition.get('tier', [])
    if tiers and snapshot.skill_tier >= len(tiers):
        raise npc.UnsupportedNpcMove('Native context tier is outside its definition')
    selected = tiers[snapshot.skill_tier] if tiers and snapshot.skill_tier >= 0 else definition
    blocking = selected.get('blockingEffectId')
    if blocking is not None and not isinstance(blocking, str):
        raise npc.UnsupportedNpcMove('Native blocking-effect identifier is invalid')
    ai = definition.get('aiParams')
    if ai is None:
        ally_rules = (); enemy_rules = (); require_ally = False; require_enemy = False
    elif isinstance(ai, dict):
        ally_rows = ai.get('preferredAllyTargetingRuleIdList')
        enemy_rows = ai.get('preferredEnemyTargetingRuleIdList')
        if not isinstance(ally_rows, list) or not isinstance(enemy_rows, list):
            raise npc.UnsupportedNpcMove('Native modern preferred-target rule lists are absent')
        ally_rules = tuple(ally_rows); enemy_rules = tuple(enemy_rows)
        if any(not isinstance(id, str) for id in ally_rules + enemy_rules):
            raise npc.UnsupportedNpcMove('Native preferred-target rule identifier is invalid')
        require_ally = _bool(ai.get('requireAllyTargets'))
        require_enemy = _bool(ai.get('requireEnemyPreferredTargets'))
    else:
        raise npc.UnsupportedNpcMove('Native ability AI parameters are invalid')
    tags = definition.get('descriptiveTag', [])
    if any(not isinstance(row.get('tag'), str) or row.get('exclude') for row in tags):
        raise npc.UnsupportedNpcMove('Unsupported native ability descriptive-tag metadata')
    thresholds = tuple(definition.get('ultimateChargeRequired', []))
    result = npc.Ability(snapshot.context_id, snapshot.definition_id,
        tuple(row['tag'] for row in tags), snapshot.cooldown, snapshot.has_been_granted,
        thresholds, snapshot.ultimate_charge, bool(thresholds),
        bool(blocking) and any(effect.id == blocking for effect in active_effects),
        definition.get('allyTargetingRuleId'), ally_rules, require_ally,
        enemy_rules, require_enemy)
    result.validate()
    return result


def retained_runtime_contexts(runtime, owner):
    """Read actual constructed input contexts in retained native list order.

    Local context identities identify the runtime objects, not native pointers.
    Ultimate charge restoration is not inferred: any ultimate-bearing ability
    requires the explicit capture path until its current charge is available.
    """
    if not getattr(runtime, 'native_input_connected', False) or runtime.data.get('version') != npc.DATA_VERSION:
        raise npc.UnsupportedNpcMove('Actual version-matched native input contexts are required')
    unit = runtime.units.get(owner)
    order = getattr(runtime, 'native_ability_context_order', {}).get(owner)
    if unit is None or type(order) is not dict or set(order) != {'special', 'unique'}:
        raise npc.UnsupportedNpcMove('Verified native constructor context order is unavailable')
    basics = tuple(id for id, row in unit.abilities.items() if row.get('kind') == 'basic')
    if len(basics) != 1:
        raise npc.UnsupportedNpcMove('Exactly one actual constructed primary context is required')
    for kind in ('special', 'unique'):
        ids = order[kind]
        if type(ids) is not tuple or len(ids) != len(set(ids)) or set(ids) != {id for id, row in unit.abilities.items() if row.get('kind') == kind}:
            raise npc.UnsupportedNpcMove('Native constructed context membership changed')
    def snapshot(id, kind, index):
        row = unit.abilities[id]; definition = runtime.data.get('ability', {}).get(id)
        if not definition or definition.get('ultimateChargeRequired'):
            raise npc.UnsupportedNpcMove('Actual current ultimate charge capture is required')
        if row.get('unlockVerified') is not True or row.get('freshContext') is not True:
            raise npc.UnsupportedNpcMove('Native constructed context provenance is unavailable')
        tier = row.get('nativeSkillTier')
        if type(tier) is not int or type(unit.cooldowns.get(id)) is not int or type(row.get('hasBeenGranted')) is not bool:
            raise npc.UnsupportedNpcMove('Actual current context tier, cooldown and grant flag are required')
        return ContextSnapshot(f'{owner}/{kind}/{index}', id, tier, unit.cooldowns[id], row['hasBeenGranted'], 0)
    return snapshot(basics[0], 'primary', 0), tuple(snapshot(id, 'special', index) for index, id in enumerate(order['special']))


def runtime_context(runtime, owner, *, primary, specials, battle_type):
    """Build genuine AI context from current actor/pools and explicit contexts.

    ``specials`` is the actual native ordered special AbilityContext list,
    not dictionary enumeration or all known roster skills. Call only at the
    native opponent-input checkpoint after ready-state/action budget setup.
    An empty FORCE_ABILITY tracker query is genuinely refreshed here; a live
    force tracker requires its separate unimplemented refresh path and guards.
    """
    if type(battle_type) is not int or battle_type not in (1,11):
        raise npc.UnsupportedNpcMove('Only supported native PvE and Coliseum opponent input is admitted')
    chance = npc.pve_opponent_node_chance(npc.DATA_VERSION,reduce_coliseum_random=False,coliseum_module=False)
    if battle_type == 11:
        import coliseum_configuration
        if getattr(runtime,'native_input_connected',False) is not True or getattr(runtime,'native_input_battle_type',None) != 11:
            raise npc.UnsupportedNpcMove('Actual connected Coliseum constructor inputs are required')
        try:
            config=coliseum_configuration.validate_bound(getattr(runtime,'native_coliseum_configuration',None),
                runtime.data.get('version'),battle_type,getattr(runtime,'native_input_mission',None),
                getattr(runtime,'native_current_encounter_id',getattr(runtime,'native_battle_data_encounter_id',None)))
        except coliseum_configuration.UnsupportedConfiguration as error:
            raise npc.UnsupportedNpcMove(str(error)) from error
        chance=config.opponent_node_chance
    if runtime.data.get('version') != npc.DATA_VERSION or runtime.native_targeting is None:
        raise npc.UnsupportedNpcMove('Version-matched native runtime/main pools are required')
    members = runtime.native_targeting.members
    if owner not in members.get('opponent', ()) or owner not in runtime.units:
        raise npc.UnsupportedNpcMove('Actual native opponent main controller is required')
    unit = runtime.units[owner]
    if unit.combat_type != 1 or unit.side != 'opponent':
        raise npc.UnsupportedNpcMove('Only ordinary opponent character input is admitted')
    if not isinstance(primary, ContextSnapshot) or type(specials) is not tuple or any(not isinstance(row, ContextSnapshot) for row in specials):
        raise npc.UnsupportedNpcMove('Actual primary/ordered special context snapshots are required')
    if len({row.context_id for row in (primary,) + specials}) != len(specials) + 1:
        raise npc.UnsupportedNpcMove('Native context identities are ambiguous')
    snapshots = (primary,) + specials
    for snapshot in snapshots:
        row = unit.abilities.get(snapshot.definition_id)
        expected_kind = 'basic' if snapshot is primary else 'special'
        if not row or row.get('kind') != expected_kind or row.get('nativeSkillTier',row.get('tier')) != snapshot.skill_tier:
            raise npc.UnsupportedNpcMove('Constructed runtime ability/context metadata disagrees')
        if snapshot.definition_id in unit.cooldowns and unit.cooldowns[snapshot.definition_id] != snapshot.cooldown:
            raise npc.UnsupportedNpcMove('Native context cooldown snapshot is stale')
    if {id for id, row in unit.abilities.items() if row['kind'] == 'special'} != {row.definition_id for row in specials}:
        raise npc.UnsupportedNpcMove('Native special context membership is incomplete')
    active = _active_effects(unit, runtime.data)
    if any(effect.kind == 30 for effect in active):
        raise npc.UnsupportedNpcMove('Active native FORCE_ABILITY refresh is not implemented')
    if any(effect.kind == 19 for effect in active):
        raise npc.UnsupportedNpcMove('Native granted-ability context mutation requires current identity handling')
    action = runtime.action_states.get(owner)
    if action is None:
        raise npc.UnsupportedNpcMove('Actual native ready/action state is absent')
    actor = npc.ActorEligibility(unit.health, unit.fled,
        any(effect.kind == 3 for effect in active), any(effect.kind == 4 for effect in active),
        action.actions, action.maximum)
    if not actor.common():
        raise npc.UnsupportedNpcMove('Actor cannot perform a native move at this checkpoint')
    main_enemies = tuple(runtime.units[id] for id in members['player'])
    main_allies = tuple(runtime.units[id] for id in members['opponent'])
    tactic = runtime.native_targeting.tactics['opponent']
    options = tuple(valid_targets(main_enemies, tactic=tactic,
        stat=lambda target, stat: target.stat(stat)))
    return npc.build_context(self_unit=unit, actor=actor,
        primary=ability_snapshot(runtime.data, primary, active_effects=active),
        specials=tuple(ability_snapshot(runtime.data, row, active_effects=active) for row in specials),
        enemy_options=options, enemies=main_enemies, allies=main_allies,
        forced_ability_ids=(), forced_refresh_completed=True,
        chance=chance)


def select_runtime_move(runtime, owner, *, primary=None, specials=None, battle_type,
                        target_hooks, tree=None, evaluate_rule=None, other_module=None,
                        weight_set=None, weight_queries=None, provider_constants=None,
                        availability_queries=None):
    """Offline authentic NPC move selection, without executing/submitting it.

    Uses actual runtime.native_random_streams owner ability/target generators.
    The default profile supports the proven no-eligible-special provider path;
    Supplying actual post-override provider_constants constructs the original
    full tree. An explicit tree is the alternative, not an additional override.
    Needed but unsupported targeting/availability queries raise, never return
    invented pools or default availability to false.
    """
    if primary is None and specials is None:
        primary, specials = retained_runtime_contexts(runtime, owner)
    elif primary is None or specials is None:
        raise npc.UnsupportedNpcMove('Supply both explicit primary/special captures or use retained native contexts')
    if provider_constants is not None and tree is not None:
        raise npc.UnsupportedNpcMove('Supply actual default-provider constants or an explicit native tree, not both')
    if availability_queries is not None and not isinstance(availability_queries,AvailabilityQueries):
        raise npc.UnsupportedNpcMove('Actual native reinforcement/summon query bindings are required')
    if availability_queries is not None and any(value is not None and not callable(value) for value in (availability_queries.reinforce_available,availability_queries.summon_available)):
        raise npc.UnsupportedNpcMove('Native availability queries must be functional, not captured desired booleans')
    if provider_constants is not None:
        tree=npc.default_provider_tree(runtime.data['version'],constants=provider_constants)
    context = runtime_context(runtime, owner, primary=primary, specials=specials, battle_type=battle_type)
    streams = getattr(runtime, 'native_random_streams', None)
    if streams is None:
        raise npc.UnsupportedNpcMove('Actual source-initialized native random streams are absent')
    if not isinstance(target_hooks, TargetHooks):
        raise npc.UnsupportedNpcMove('Functional native target-module callbacks are required')
    data = targeting_catalogue()
    if data['version'] != runtime.data['version']:
        raise npc.UnsupportedNpcMove('Runtime and native targeting data versions disagree')
    def rule_executor(id, potential, current, seed):
        if not callable(evaluate_rule):
            from journey_target_rules import evaluate_preferred_rule
            # EvaluateTargetingRule1719960 constructs a NEW targeting context;
            # its selected enemy/ally fields are null, even if the unit has
            # a current attack target elsewhere in the controller.
            native_context=SimpleNamespace(self_unit=current.self_unit,selected_enemy=None,selected_ally=None,previous_targets=None)
            try:return evaluate_preferred_rule(runtime,data['battleTargetingRule'][id],potential,native_context,seed)
            except ValueError as error:raise npc.UnsupportedNpcMove('Native targeting rule '+id+': '+str(error)) from error
        return evaluate_rule(id, data['battleTargetingRule'][id], potential, current, seed)
    def hp_percent(unit):
        raw = unit.health
        return health_percent(raw, unit.stat(1), unit.stat(1))
    def equal(a, b):
        # SINGLE_HEALTH equality uses CB0ED0, the same absolute comparator as
        # controller taunt priority, not relative Mathf.Approximately.
        return abs(f32(f32(a) - f32(b))) < f32(.000001)
    def availability(name):
        callback=None if availability_queries is None else getattr(availability_queries,name)
        if callback is None:
            return (lambda context:retained_summon_available(runtime,owner,context)) if name=='summon_available' else (lambda context:retained_reinforce_available(runtime,owner,context))
        return lambda context:_bool(callback(runtime,owner,context))
    hooks = npc.Hooks(lambda id: id in data['battleTargetingRule'], rule_executor,
        lambda unit: min(max(0, unit.health), int(f32(unit.stat(1)))), hp_percent,
        approximately=equal, other_module=other_module,
        persistent_effect_active=lambda unit,tag:persistent_effect_active(runtime,unit,tag),
        reinforce_available=availability('reinforce_available'),summon_available=availability('summon_available'))
    ai = npc.NativeAI(streams.opponent_ability, hooks)
    choice = ai.evaluate(context, npc.basic_only_provider_tree(runtime.data['version']) if tree is None else tree)
    if choice.ability is None:
        raise npc.UnsupportedNpcMove('Native null-ability input/failure handling is not implemented')
    all_enemies = tuple(runtime.units[id] for id in runtime.native_targeting.members['player'])
    move = ai.select_move_targets(choice, context, select_enemy=lambda targets:
        calculate_and_set(all_enemies, tactic=runtime.native_targeting.tactics['opponent'],
            hooks=target_hooks, targeting_rng=streams.opponent_target,
            targets=targets, weight_set=weight_set, weight_queries=weight_queries))
    return move, tuple(ai.trace)
