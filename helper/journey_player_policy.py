"""Objective-directed player input over genuine native ability graphs.

This is the helper's choice policy, not the game's automatic AI. Planning is
read-only and consumes no random draws. Coverage is a potential, never a quest
increment: execution and native statistics alone determine actual progress.
No battle result or account request is produced here.
"""
from dataclasses import dataclass, fields
from journey_damage import f32
from journey_dispel import select_effects, UnsupportedDispel

from journey_criteria import descriptive, signed32
import journey_npc_adapter as native_contexts
import journey_npc_moves as native_moves


_previous_records = {name: globals().get(name) for name in ('ObjectiveCounter', 'PlayerChoice')}
_previous_error = globals().get('UnsupportedPlayerPolicy')


class UnsupportedPlayerPolicy(ValueError):
    pass


if _previous_error is not None:UnsupportedPlayerPolicy = _previous_error
del _previous_error


@dataclass(frozen=True)
class ObjectiveCounter:
    family: str
    tag: str
    remaining: int

    def validate(self):
        if self.family not in ('effects', 'abilities') or not isinstance(self.tag, str) or not self.tag:
            raise UnsupportedPlayerPolicy('An actual native effect/ability counter tag is required')
        if type(self.remaining) is not int or not 0 <= self.remaining < 1 << 31:
            raise UnsupportedPlayerPolicy('Actual nonnegative remaining objective count is required')


@dataclass(frozen=True)
class PlayerChoice:
    ability: str
    tier: int
    move_type: int
    selected: str
    potential: tuple
    basic_fallback: bool
    skipped: tuple


for _name, _previous in _previous_records.items():
    if _previous is not None:
        _fresh = globals()[_name]
        if [(f.name, f.type, f.default, f.default_factory, f.init, f.kw_only) for f in fields(_previous)] != [
                (f.name, f.type, f.default, f.default_factory, f.init, f.kw_only) for f in fields(_fresh)]:
            raise RuntimeError('Native player input record schema changed; restart the helper')
        if 'validate' in _fresh.__dict__:_previous.validate = _fresh.validate
        globals()[_name] = _previous
del _name, _previous, _previous_records
if '_fresh' in globals():del _fresh


def _contexts(runtime, owner, primary, specials):
    if primary is None and specials is None:
        primary, specials = native_contexts.retained_runtime_contexts(runtime, owner)
    if not isinstance(primary, native_contexts.ContextSnapshot) or type(specials) is not tuple or any(not isinstance(row, native_contexts.ContextSnapshot) for row in specials):
        raise UnsupportedPlayerPolicy('Complete actual primary and ordered special context captures are required')
    rows = (primary,) + specials
    if any(not isinstance(row.context_id, str) or not row.context_id for row in rows) or len({row.context_id for row in rows}) != len(rows):
        raise UnsupportedPlayerPolicy('Native context identities must be distinct and present')
    unit = runtime.units[owner]
    for index, context in enumerate(rows):
        actual = unit.abilities.get(context.definition_id)
        kind = 'basic' if index == 0 else 'special'
        if not actual or actual.get('kind') != kind or actual.get('nativeSkillTier', actual.get('tier')) != context.skill_tier:
            raise UnsupportedPlayerPolicy('Actual player context membership/tier disagrees with runtime')
        definition = runtime.data.get('ability', {}).get(context.definition_id)
        graph_tier = context.skill_tier if definition and definition.get('tier') else -1
        if not definition or type(actual.get('tier')) is not int or actual['tier'] != graph_tier:
            raise UnsupportedPlayerPolicy('Native context rank and selected effect-graph tier disagree')
        if type(context.skill_tier) is not int or context.skill_tier < -1 or type(context.cooldown) is not int or not -(1 << 31) <= context.cooldown < 1 << 31 or type(context.has_been_granted) is not bool:
            raise UnsupportedPlayerPolicy('Actual native tier, signed cooldown and grant flag are required')
        if type(unit.cooldowns.get(context.definition_id)) is not int or unit.cooldowns[context.definition_id] != context.cooldown:
            raise UnsupportedPlayerPolicy('Native player cooldown capture is absent or stale')
        if 'hasBeenGranted' in actual and (type(actual['hasBeenGranted']) is not bool or actual['hasBeenGranted'] != context.has_been_granted):
            raise UnsupportedPlayerPolicy('Native player grant-flag capture is absent or stale')
    if len({row.definition_id for row in rows}) != len(rows) or {row.definition_id for row in rows} != {id for id, row in unit.abilities.items() if row.get('kind') in ('basic', 'special')}:
        raise UnsupportedPlayerPolicy('Native player active-context capture is incomplete')
    return rows


def _root_counter_potential(runtime, owner, selected, config, references):
    """Forecast direct counters and deterministic query/dispel contexts only.

    This never applies a graph or rolls RNG. Unknown results keep their old
    upper-bound potential; they are not converted into known zero/success.
    Virtual dispel lists prevent repeated roots from counting removed stacks
    twice. Added effects/reactions invalidate affected forecasts instead.
    """
    counts = {}; results = []
    available = {id:list(unit.effects) for id,unit in runtime.units.items()}
    unknown_tags = {id:set() for id in runtime.units}
    reachable = {tag for unit in runtime.units.values() for tag in unit.categories}
    reachable.update(tag for unit in runtime.units.values() for effect in unit.effects for tag in effect.tags)
    reachable.update(tag for ref in references for tag in descriptive(runtime.data['effect'][ref['id']].get('descriptiveTag',[])))
    def reacts(definition):
        for row in definition.get('triggerCondition',[]):
            kind = row.get('conditionType'); value = row.get('conditionValue','')
            if kind in (25,32,49):continue # No turn-boundary dispatch in this forecast.
            if kind in (28,29,51,83,84,85,86) and value and not value.lstrip('+-').isdigit() and value not in reachable:continue
            return True
        return False
    reactive = any(effect.kind == 9 and reacts(runtime.data['effect'].get(effect.id,{}))
                   for unit in runtime.units.values() for effect in unit.effects)
    changed = False; uncertain_state = False
    for ref in references:
        id = ref['id']; effect = runtime.data['effect'][id]
        params = set(effect.get('param',[])); kind = effect['type']
        seeded = len(effect['target']) > 1 or any(row.get('unitSelect') in (3,5,7,8,9,10) for row in effect['target'])
        qualified = runtime._native_qualify(id,owner,config['main'],selected,selection_seed=0 if seeded else None)
        indices = ref.get('contextIndex') or effect.get('contextIndex',[])
        if any(type(index) is not int or not 0 <= index < len(results) for index in indices):
            raise UnsupportedPlayerPolicy('Native planning result context index is unavailable: '+id)
        contexts = [results[index] for index in indices] if indices else results[-1:]
        known = all(context is not None for context in contexts)
        values = {}; scalar = 0.0
        if known:
            for context in contexts:
                for target,value in context.items():
                    values[target] = f32(values.get(target,0)+f32(value))
                    scalar = f32(scalar+f32(value))
            if ('CONTEXTUAL_EXECUTE' in params and abs(scalar) < f32(.000001) or
                'CONTEXTUAL_SKIP' in params and scalar > 0):
                results.append({}); continue
            if 'CONTEXTUAL_FILTER' in params:
                qualified = [target for target in qualified if target in values and not abs(values[target]) < f32(.000001)]
        # Direct ability roots have no directed-trigger condition associate.
        if 'CONDITIONAL_FILTER' in params:qualified = []
        for tag in descriptive(effect.get('descriptiveTag',[])):
            counts[tag] = counts.get(tag,0)+len(qualified)
        if not qualified:
            results.append({}); continue
        wanted = set(descriptive(effect.get('effectedTag',[])))
        static_selection = all(row.get('unitSelect',1) in (1,2,4) for row in effect['target'])
        sensitive = any(row.get(key) for row in effect['target'] for key in ('statValue','activeEffectTagCriteria','requiredActiveEffectTagCriteria'))
        context_resolved = known or not params&{'CONTEXTUAL_EXECUTE','CONTEXTUAL_SKIP','CONTEXTUAL_FILTER'}
        stable = (context_resolved and static_selection and not uncertain_state and not (changed and sensitive)
                  and effect.get('chance',100) == 100 and (effect.get('applyType',1) == 1 or 'UNRESISTABLE' in params))
        if kind == 5 and stable and not reactive and not any(unknown_tags[target]&wanted for target in qualified):
            quota = 2147483647 if 'DISPELL_ALL' in params else int(int(effect.get('additiveAmountDecimal') or 0)/10000)
            result = {}
            for target in qualified:
                try:removed = select_effects(available[target],wanted,quota,runtime.data['effect'])
                except UnsupportedDispel as error:raise UnsupportedPlayerPolicy(str(error)) from error
                result[target] = len(removed)
                changed = changed or bool(removed)
                available[target] = [effect for effect in available[target] if not any(effect is old for old in removed)]
            results.append(result)
        elif kind == 11 and stable and not reactive and ('COUNT_ACTIVE_EFFECTS' not in params or not any(unknown_tags[target]&wanted if wanted else unknown_tags[target] for target in qualified)):
            results.append({target:sum(len(effect.tags&wanted) if wanted else len(effect.tags) for effect in available[target])
                            if 'COUNT_ACTIVE_EFFECTS' in params else 1.0 for target in qualified})
        else:
            results.append(None)
            if kind in (3,4,6,8,9,18,20):
                added = set(descriptive(effect.get('descriptiveTag',[])))
                for target in qualified:unknown_tags[target].update(added)
                changed = True
                if kind == 9 and reacts(effect):reactive = True
            elif kind in (1,2):uncertain_state = True
            elif kind == 5:
                for target in qualified:unknown_tags[target].update(wanted)
    return counts


def choose_player_move(runtime, owner, objectives, *, auto_status,
                       allow_basic_fallback, primary=None, specials=None):
    """Select a ready supported graph at the actual opening checkpoint.

    Objective order is the explicit priority order. Direct active effect roots
    qualify through the engine's current target rules/immunity checks. Future
    triggered/passive children are not advertised as immediately executable
    counters. The actual opening target is retained; this policy does not
    bypass taunt or invent player retarget/ally-selection behavior.
    """
    from journey_combat import ability_plan, UnsupportedCombat

    if runtime.data.get('version') != native_moves.DATA_VERSION or type(auto_status) is not int or auto_status not in (0, 1, 2) or type(allow_basic_fallback) is not bool:
        raise UnsupportedPlayerPolicy('Version-matched player input and explicit auto/fallback settings are required')
    if type(objectives) is not tuple or any(not isinstance(row, ObjectiveCounter) for row in objectives):
        raise UnsupportedPlayerPolicy('Ordered native objective counters are required')
    for row in objectives:
        row.validate()
    if len({(row.family, row.tag) for row in objectives}) != len(objectives):
        raise UnsupportedPlayerPolicy('Duplicate objective counters would double-count potential')
    unit = runtime.units.get(owner)
    machine = runtime.turn_machine
    action = runtime.action_states.get(owner)
    if unit is None or unit.side != 'player' or unit.combat_type != 1 or unit.unit_class != 0 or machine is None or machine.current_unit != owner or machine.status != 1 or machine.has_quit or machine.immediate_state is not None or runtime.round_state.turn_owner != owner or not runtime.round_state.move_started or action is None or not action.awaiting_opening:
        raise UnsupportedPlayerPolicy('Actual in-progress player character opening checkpoint is required')
    active = native_contexts._active_effects(unit, runtime.data)
    actor = native_moves.ActorEligibility(unit.health, unit.fled, any(row.kind == 3 for row in active), any(row.kind == 4 for row in active), action.actions, action.maximum)
    if not actor.common():
        raise UnsupportedPlayerPolicy('Current player cannot perform another move')
    if any(row.kind in (19, 30) for row in active):
        raise UnsupportedPlayerPolicy('Current forced/granted ability mutation needs native context handling')
    layout = runtime.native_targeting
    config = runtime.native_ability_context
    targets = getattr(runtime, 'native_opening_targets', None)
    if layout is None or config is None or type(targets) is not dict or owner not in targets or owner not in layout.members.get('player', ()):
        raise UnsupportedPlayerPolicy('Actual main-controller pools and current player target are required')
    selected = targets[owner]
    # This first input policy uses the genuine upstream target acquisition.
    # Null/ally-target opening execution is a separate native continuation.
    if selected not in runtime.units or selected not in config['enemies'][owner] or selected not in layout.members.get('opponent', ()) or runtime.units[selected].health <= 0 or runtime.units[selected].fled:
        raise UnsupportedPlayerPolicy('A living actual current opposing target is required')
    contexts = _contexts(runtime, owner, primary, specials)
    candidates = []; skipped = []
    for index, context in enumerate(contexts):
        id = context.definition_id
        definition = runtime.data['ability'].get(id)
        if not definition:
            raise UnsupportedPlayerPolicy('Actual constructed ability definition is absent')
        reason = None
        if context.cooldown > 0:
            reason = 'cooldown'
        elif index and (not context.has_been_granted or actor.curse_active or auto_status == 2):
            # CanPerformMove1C46E60: regular special readiness/grant, CURSE,
            # and player BASIC_ONLY2. Ultimate execution remains guarded.
            reason = 'special not currently eligible'
        try:
            if reason:
                skipped.append((id, reason)); continue
            graph_tier = unit.abilities[id]['tier']
            plan = ability_plan(id, graph_tier, runtime.data, defer_triggered_effects=runtime.defer_triggered_effects)
            if definition.get('allyTargetingRuleId'):
                raise UnsupportedPlayerPolicy('Selected-ally native input is not implemented')
            ability_tags = descriptive(definition.get('descriptiveTag', []))
            counts = _root_counter_potential(runtime,owner,selected,config,plan['references'])
            potential = tuple(min(row.remaining, counts.get(row.tag, 0) if row.family == 'effects' else int(row.tag in ability_tags)) for row in objectives)
            candidates.append((potential, index, id, graph_tier))
        except (UnsupportedCombat, UnsupportedPlayerPolicy) as error:
            skipped.append((id, str(error)))
    useful = [row for row in candidates if any(row[0])]
    fallback = False
    if useful:
        # Stable ties preserve actual primary/special capture order.
        choice = max(useful, key=lambda row: row[0])
    elif allow_basic_fallback and any(row[1] == 0 for row in candidates):
        choice = next(row for row in candidates if row[1] == 0); fallback = True
    else:
        raise UnsupportedPlayerPolicy('No ready supported player ability covers the remaining objectives' + (': ' + '; '.join(id + ': ' + why for id, why in skipped) if skipped else ''))
    potential, index, id, tier = choice
    return PlayerChoice(id, tier, int(index > 0), selected, potential, fallback, tuple(skipped))


def objective_player_provider(*, objective_provider, evaluation, auto_status,
                              allow_basic_fallback, context_provider=None):
    """Player provider for the transactional shared native combat dispatcher.

    Providers supply fresh remaining counts/context captures for each turn.
    Notification follows genuine graph execution, never substitutes for it.
    The enclosing shared update rolls back late notification/FSM failures.
    """
    if not callable(objective_provider) or not callable(evaluation) or context_provider is not None and not callable(context_provider) or type(allow_basic_fallback) is not bool or type(auto_status) is not int or auto_status not in (0, 1, 2):
        raise UnsupportedPlayerPolicy('Functional objective, evaluator and optional context providers are required')
    def move(runtime, owner, on_move_type):
        if not callable(on_move_type):
            raise UnsupportedPlayerPolicy('Actual native move notification callback is required')
        contexts = {}
        if context_provider is not None:
            captured = context_provider(runtime, owner)
            if type(captured) is not tuple or len(captured) != 2:
                raise UnsupportedPlayerPolicy('Complete player context captures are required')
            contexts = dict(primary=captured[0], specials=captured[1])
        objectives = objective_provider(runtime, owner)
        choice = choose_player_move(runtime, owner, objectives, auto_status=auto_status,
            allow_basic_fallback=allow_basic_fallback, **contexts)
        before = tuple(getattr(runtime.criteria, row.family).get(row.tag, 0) for row in objectives)
        runtime.execute_seeded_native_opening_move(owner, choice.ability, choice.tier, choice.selected, evaluation=evaluation)
        after = tuple(getattr(runtime.criteria, row.family).get(row.tag, 0) for row in objectives)
        runtime.trace.append(dict(action='objective player move executed', unit=owner,
            ability=choice.ability, moveType=choice.move_type, selected=choice.selected,
            potential=list(choice.potential), actualLocalCounterChanges=[signed32(b-a) for a,b in zip(before,after)],
            objectives=[dict(family=row.family,tag=row.tag,remaining=row.remaining) for row in objectives],
            basicFallback=choice.basic_fallback, skipped=list(choice.skipped),
            accountProgressVerified=False, resultSubmitted=False))
        on_move_type(choice.move_type)
        return choice
    return move
