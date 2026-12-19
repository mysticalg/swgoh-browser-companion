"""Source-backed ordinary PvE character AI envelope and supported decisions.

Build0.41.1. No account/transport operations. Actual default tree/constants,
ability metadata and functional native targeting-rule evaluation are required;
missing modules never fall back to an invented first-enemy/basic policy.
"""
from dataclasses import dataclass
import math
from journey_damage import f32
from journey_rng import JavaRandom


class UnsupportedNpcMove(ValueError):
    pass


DATA_VERSION = '0.41.1:e3_sd4ruRxmH3SwIiNsItA'


def pve_opponent_node_chance(version, *, reduce_coliseum_random, coliseum_module):
    """Original GameConstants ctor125DA7D/87 and opponent getter1D7A9D0."""
    if version != DATA_VERSION:
        raise UnsupportedNpcMove('Native PvE opponent chance profile is not verified for this data version')
    return 100 if _bool(reduce_coliseum_random) and _bool(coliseum_module) else 70


def _bool(value):
    if type(value) is not bool:
        raise UnsupportedNpcMove('Explicit native boolean state is required')
    return value


def _int(value):
    if type(value) is not int or not -(1 << 31) <= value < 1 << 31:
        raise UnsupportedNpcMove('Native signed int32 state is required')
    return value


def _rows(value):
    if type(value) is not tuple:
        raise UnsupportedNpcMove('Actual native ordered collection is required')
    return value


@dataclass(frozen=True)
class Ability:
    context_id: str
    definition_id: str
    tags: tuple
    cooldown: int
    has_been_granted: bool
    ultimate_thresholds: tuple
    ultimate_charge: float
    is_ultimate: bool
    blocking_effect_active: bool
    ally_rule: str | None
    preferred_ally_rules: tuple
    require_ally_targets: bool
    preferred_enemy_rules: tuple
    require_enemy_preferred_targets: bool

    def validate(self):
        if not self.context_id or not self.definition_id:
            raise UnsupportedNpcMove('Actual AbilityContext and definition IDs are required')
        for rows in (self.tags, self.ultimate_thresholds, self.preferred_ally_rules, self.preferred_enemy_rules):
            _rows(rows)
        _int(self.cooldown)
        for value in (self.has_been_granted, self.is_ultimate, self.blocking_effect_active,
                      self.require_ally_targets, self.require_enemy_preferred_targets):
            _bool(value)
        for threshold in self.ultimate_thresholds:
            _int(threshold)

    def ready(self):
        # AbilityContext.get_IsAbilityReady1717130. The ultimate-charge list
        # branch checks its FIRST threshold and ignores cooldown counter.
        self.validate()
        if self.ultimate_thresholds:
            charge = f32(self.ultimate_charge)
            if not math.isfinite(charge):
                raise UnsupportedNpcMove('Finite native ultimate charge is required')
            return charge >= f32(self.ultimate_thresholds[0])
        return self.cooldown <= 0


@dataclass(frozen=True)
class ActorEligibility:
    health: int
    fled: bool
    paralysis_active: bool
    curse_active: bool
    actions_performed: int
    maximum_actions: int

    def common(self):
        for value in (self.health, self.actions_performed, self.maximum_actions):
            _int(value)
        for value in (self.fled, self.paralysis_active, self.curse_active):
            _bool(value)
        return (self.health > 0 and not self.fled and not self.paralysis_active
                and self.actions_performed < self.maximum_actions)


def can_perform(actor, ability=None, *, move_type):
    """CanPerformMove1C46E60 for actual opponent owner1, basic0/special1.

    Paralysis native0 is checked for both; special also requires readiness,
    HasBeenGranted, no blocking effect and no curse native1 unless ultimate.
    The player-only auto BASIC_ONLY setting does not apply to owner1.
    """
    if not isinstance(actor, ActorEligibility) or move_type not in (0, 1):
        raise UnsupportedNpcMove('Native PvE opponent eligibility inputs are required')
    if not actor.common():
        return False
    if move_type == 0:
        return True
    if ability is None:
        return False
    if not isinstance(ability, Ability):
        raise UnsupportedNpcMove('Actual special AbilityContext is required')
    return (ability.ready() and ability.has_been_granted
            and (ability.is_ultimate or not actor.curse_active)
            and not ability.blocking_effect_active)


@dataclass(frozen=True)
class Context:
    self_unit: object
    primary: Ability | None
    original_primary: Ability
    specials: tuple
    original_specials: tuple
    enemy_options: tuple
    enemies: tuple
    allies: tuple
    chance: int


def build_context(*, self_unit, actor, primary, specials, enemy_options, enemies,
                  allies, forced_ability_ids, forced_refresh_completed, chance):
    """PerformAISuggestedMove's genuine eligibility/force filter, before RNG.

    Caller must actually run RefreshForcedAbilities1C53210 before supplying its
    current list. An unimplemented force tracker cannot be declared empty.
    """
    if _bool(forced_refresh_completed) is not True:
        raise UnsupportedNpcMove('Native forced-ability refresh has not completed')
    if not isinstance(primary, Ability):
        raise UnsupportedNpcMove('Original native primary AbilityContext is required')
    primary.validate(); _int(chance)
    for value in (specials, enemy_options, enemies, allies, forced_ability_ids):
        _rows(value)
    selected = []
    for ability in specials:
        if can_perform(actor, ability, move_type=1) and (not forced_ability_ids or ability.definition_id in forced_ability_ids):
            selected.append(ability)
    basic = primary if not forced_ability_ids or primary.definition_id in forced_ability_ids else None
    return Context(self_unit, basic, primary, tuple(selected), specials, enemy_options,
                   enemies, allies, 100 if forced_ability_ids else chance)


@dataclass(frozen=True)
class Result:
    select_basic: bool
    next_node: object | None
    ability_tag: str | None
    result_target: int


@dataclass(frozen=True)
class Node:
    type: int
    target: int
    exclude_self: bool
    chance: float
    negate: bool
    modifier: int
    param: float | int | str
    success: Result | None
    failure: Result | None


@dataclass(frozen=True)
class Tree:
    root: Node | None
    should_evaluate_basic: bool


def basic_only_provider_tree(version):
    """Verified default-provider flag, without inventing its missing graph.

    AbilityDecisionTreeProvider.Get104E2C0 sets ShouldEvaluateBasicAbility=false
    at104FA1F. This profile permits the authentic no-eligible-special fast path.
    Any eligible special reaches _node(None) and is deliberately rejected until
    the actual provider's full graph/constants have been supplied.
    """
    if version != DATA_VERSION:
        raise UnsupportedNpcMove('Native default-provider basic-only profile is not verified for this data version')
    return Tree(None, False)


# Ordered source nodes of AbilityDecisionTreeProvider.Get104E2C0. Last field
# is each original node-allocation call RVA, for static source review.
DEFAULT_PROVIDER_ROWS = (
    ('ultimate_priority', 2, 0, 0, 0, False, 0, 0x104F963),
    ('priority', 2, 0, 0, 0, False, 0, 0x104F890),
    ('reinforce', 5, 0, '', 1, False, 0, 0x104F7BA),
    ('revive', 2, 3, 0, 0, False, 0, 0x104F6E4),
    ('summon', 8, 0, '', 1, False, 0, 0x104F60E),
    ('team_heal', 0, 1, 'ally_health', 2, False, 0, 0x104F53C),
    ('team_heal', 1, 1, 'median_health', 2, False, 0, 0x104F44F),
    ('team_heal_excluding_self', 0, 1, 'ally_health', 2, True, 0, 0x104F330),
    ('team_heal_excluding_self', 1, 1, 'median_health', 2, True, 0, 0x104F1AC),
    ('self_heal', 0, 0, 'self_health', 2, False, 0, 0x104F032),
    ('kill', 0, 2, 'kill_health', 2, False, 1, 0x104EEAE),
    ('target_lock', 3, 2, 'target_lock_tag', 1, False, 1, 0x104ED27),
    ('ally_dispel', 3, 1, 'ally_dispel_tag', 0, False, 0, 0x104EC20),
    ('self_dispel', 3, 0, 'self_dispel_tag', 0, False, 0, 0x104EB22),
    ('aoe', 4, 2, 'aoe_enemies', 0, False, 0, 0x104EA1E),
    ('enemy_dispel', 3, 2, 'enemy_dispel_tag', 0, False, 0, 0x104E8A0),
    ('kill', 0, 2, 'ignore_kill_health', 0, False, 1, 0x104E79F),
    ('damage', 2, 2, 0, 0, False, 0, 0x104E617),
    ('taunt', 2, 1, 'taunt_allies', 0, False, 0, 0x104E513),
    ('default_special', 2, 0, 0, 0, False, 0, 0x104E386),
)


def default_provider_constants(version):
    """Original ctor constants125B499..125B50F; apply real overrides separately."""
    if version != DATA_VERSION:
        raise UnsupportedNpcMove('Native default-provider constants are not verified for this version')
    return dict(ally_health=30, median_health=70, self_health=50, kill_health=10,
        target_lock_tag='target_lock', ally_dispel_tag='clearable_debuff',
        self_dispel_tag='clearable_debuff', enemy_dispel_tag='clearable_buff',
        aoe_enemies=1, ignore_kill_health=50, taunt_allies=1)


def default_provider_tree(version, *, constants):
    """Exact20-node default provider structure with actual current constants.

    ``constants`` must be the real values after any game configuration
    overrides, or verified original-constructor values. The final fallback is
    an actual select-basic result. Unsupported gameplay modules remain guarded
    by NativeAI instead of being silently removed from the graph.
    """
    expected = default_provider_constants(version)
    if type(constants) is not dict or set(constants) != set(expected):
        raise UnsupportedNpcMove('All actual default-provider constant values are required')
    for key, sample in expected.items():
        if isinstance(sample, int):
            _int(constants[key])
        elif not isinstance(constants[key], str) or not constants[key]:
            raise UnsupportedNpcMove('Actual native AI effect tag is required')
    failure = Result(True, None, None, 0)
    root = None
    for tag, kind, target, parameter, modifier, exclude, result_target, rva in reversed(DEFAULT_PROVIDER_ROWS):
        value = constants[parameter] if isinstance(parameter, str) and parameter else parameter
        root = Node(kind, target, exclude, 0.0, False, modifier, value,
                    Result(False, None, tag, result_target), failure)
        failure = Result(False, root, None, 0)
    return Tree(root, False)


@dataclass(frozen=True)
class Choice:
    ability: Ability | None
    enemy_targets: tuple
    ally_targets: tuple


@dataclass(frozen=True)
class Hooks:
    """Functional queries, never external desired decision booleans.

    rule_exists(id) performs actual game-data lookup. evaluate_rule receives
    an authentic next32 seed and must execute the native targeting rule against
    supplied pools/context. current_health returns native clamped integer HP;
    health_percent returns the native decimal percentage snapshot. Optional
    other_module handles only independently validated node implementations.
    """
    rule_exists: object
    evaluate_rule: object
    current_health: object
    health_percent: object
    approximately: object = None
    other_module: object = None
    persistent_effect_active: object = None
    reinforce_available: object = None
    summon_available: object = None


class NativeAI:
    def __init__(self, owner_ability_random, hooks):
        if not isinstance(owner_ability_random, JavaRandom) or not isinstance(hooks, Hooks):
            raise UnsupportedNpcMove('Actual owner ability-selection RNG and native queries are required')
        if any(not callable(x) for x in (hooks.rule_exists, hooks.evaluate_rule, hooks.current_health, hooks.health_percent)):
            raise UnsupportedNpcMove('Native targeting/stat query is missing')
        self.random = owner_ability_random
        self.hooks = hooks
        self.trace = []
        self.depth = 0

    def _draw(self, bound, label):
        value = self.random.next_int(bound)
        self.trace.append(dict(operation=label, bound=bound, value=value))
        return value

    def _rule(self, id, potential, context):
        if not id or not self.hooks.rule_exists(id):
            return ()
        seed = self.random.next(32)
        self.trace.append(dict(operation='AI targeting rule seed', rule=id, value=seed))
        return _rows(self.hooks.evaluate_rule(id, potential, context, seed))

    def enemy_targets(self, ability, context, target_type, potential):
        # GetEnemyTargets1719B20. The lowest-health branch retains the first
        # on equal current HP; preference rules use context.enemy_options.
        if not potential:
            return ()
        if target_type == 0:
            selected = potential
        elif target_type == 1:
            lowest = potential[0]
            for candidate in potential[1:]:
                if self.hooks.current_health(candidate) < self.hooks.current_health(lowest):
                    lowest = candidate
            selected = (lowest,)
        else:
            raise UnsupportedNpcMove('Unknown native result-target mode')
        for rule in ability.preferred_enemy_rules:
            preferred = self._rule(rule, context.enemy_options, context)
            if preferred:
                return preferred
        return () if ability.require_enemy_preferred_targets else selected

    def ally_targets(self, ability, context):
        # GetAllyTargets1719300: explicit base rule, optional require gate,
        # whole-ally fallback ONLY when base rule absent, then preferences.
        selected = self._rule(ability.ally_rule, context.allies, context)
        if not selected:
            if ability.require_ally_targets:
                return ()
            if not ability.ally_rule:
                selected = context.allies
        for rule in ability.preferred_ally_rules:
            preferred = self._rule(rule, selected, context)
            if preferred:
                return preferred
        return selected

    def default(self, context):
        if context.primary is None:
            return Choice(None, (), ())
        return Choice(context.primary,
            self.enemy_targets(context.primary, context, 0, context.enemy_options),
            self.ally_targets(context.primary, context))

    def _pool(self, node, context):
        if node.target == 0:
            targets = (context.self_unit,)
        elif node.target == 1:
            targets = tuple(u for u in context.allies if not u.fled and u.health > 0)
        elif node.target == 2:
            targets = context.enemy_options
        elif node.target == 3:
            # GetTargets171A92D..171AADE collects every nontransformed summon
            # cell index, without filtering health/fled, then filters rawHP<=0
            # allies whose cell index is absent (predicate171ACF0).
            dead = tuple(u for u in context.allies if u.health <= 0)
            # No dead candidate means the pure predicate is false regardless
            # of immutable summon-cell metadata. No query/RNG/event is elided.
            if not dead:
                targets = ()
            else:
                occupied = set()
                for unit in context.allies:
                    summoned = _bool(getattr(unit, 'summoned', None))
                    if summoned and not _bool(getattr(unit, 'transformed', None)):
                        occupied.add(_int(getattr(unit, 'cell_index', None)))
                targets = tuple(u for u in dead
                                if _int(getattr(u, 'cell_index', None)) not in occupied)
        else:
            raise UnsupportedNpcMove('Unknown native AI target selector')
        if node.exclude_self and context.self_unit in targets:
            result = list(targets); result.remove(context.self_unit); targets = tuple(result)
        return targets

    def _condition(self, node, context, passed):
        # Base EvaluateCondition171A630: failed chance skips ALL evaluation,
        # including Negate. False after evaluation clears resulting targets.
        if not passed:
            return False, ()
        targets = self._pool(node, context)
        if node.type == 0:
            def match(unit):
                value = f32(self.hooks.health_percent(unit)); threshold = f32(node.param)
                if node.modifier == 0:
                    return value > threshold
                if node.modifier == 2:
                    return value < threshold
                if node.modifier != 1 or not callable(self.hooks.approximately):
                    raise UnsupportedNpcMove('Native threshold equality requires its actual approximate comparator')
                return _bool(self.hooks.approximately(value, threshold))
            result_targets = tuple(u for u in targets if match(u)); outcome = bool(result_targets)
        elif node.type == 1:
            if len(targets) > 16:
                raise UnsupportedNpcMove('Native median-health introsort beyond16 targets is unverified')
            # Same List.Sort small-list path as journey_effect_order; the
            # three-element network is deliberately not stable for equal HP.
            rows = list(targets)
            def hp(unit):
                value = f32(self.hooks.health_percent(unit))
                if not math.isfinite(value):
                    raise UnsupportedNpcMove('Nonfinite native median HP is unverified')
                return value
            def swap(a, b):
                if hp(rows[a]) > hp(rows[b]):
                    rows[a], rows[b] = rows[b], rows[a]
            if len(rows) == 2:
                swap(0, 1)
            elif len(rows) == 3:
                swap(0, 1); swap(0, 2); swap(1, 2)
            else:
                for index in range(1, len(rows)):
                    value = rows[index]; previous = index - 1
                    while previous >= 0 and hp(value) < hp(rows[previous]):
                        rows[previous + 1] = rows[previous]; previous -= 1
                    rows[previous + 1] = value
            result_targets = tuple(rows)
            if not rows:
                outcome = False
            else:
                middle = (len(rows) + 1) // 2
                median = hp(rows[middle - 1])
                if len(rows) % 2 == 0:
                    median = f32(f32(median + hp(rows[middle])) * .5)
                threshold = f32(node.param)
                if node.modifier == 0:
                    outcome = median > threshold
                elif node.modifier == 2:
                    outcome = median < threshold
                elif node.modifier == 1 and callable(self.hooks.approximately):
                    outcome = _bool(self.hooks.approximately(median, threshold))
                else:
                    raise UnsupportedNpcMove('Native median equality comparator is absent')
        elif node.type == 2:
            _int(node.param)
            if node.modifier not in (0, 1, 2):
                raise UnsupportedNpcMove('Unknown native target-count comparator')
            count = len(targets)
            outcome = count > node.param if node.modifier == 0 else count == node.param if node.modifier == 1 else count < node.param
            result_targets = targets
        elif node.type == 3:
            if not isinstance(node.param, str) or not callable(self.hooks.persistent_effect_active):
                raise UnsupportedNpcMove('Native active persistent-effect tag query is absent')
            # PersistentEffectModule ignores ParamModifier; IsEffectActive
            # checks positive live tag count, not base affiliation/category.
            result_targets = tuple(u for u in targets
                if _bool(self.hooks.persistent_effect_active(u, node.param)))
            outcome = bool(result_targets)
        elif node.type == 4:
            count = 0
            for unit in context.enemies:
                if unit.health > 0 and not unit.fled:
                    if type(unit.unit_class) is not int:
                        raise UnsupportedNpcMove('Native enemy unit-class metadata is absent')
                    count += unit.unit_class != 1
            _int(node.param)
            if node.modifier not in (0, 1, 2):
                raise UnsupportedNpcMove('Unknown native integer threshold comparator')
            outcome = count > node.param if node.modifier == 0 else count == node.param if node.modifier == 1 else count < node.param
            result_targets = targets
        elif node.type in (5, 8):
            callback = self.hooks.reinforce_available if node.type == 5 else self.hooks.summon_available
            if not callable(callback):
                raise UnsupportedNpcMove('Native reinforcement/summon availability query is absent')
            outcome = _bool(callback(context)); result_targets = targets
        elif callable(self.hooks.other_module):
            outcome, result_targets = self.hooks.other_module(node, targets, context)
            _bool(outcome); _rows(result_targets)
        else:
            raise UnsupportedNpcMove('Native AI decision module is not implemented: ' + str(node.type))
        if _bool(node.negate):
            outcome = not outcome
        return outcome, result_targets if outcome else ()

    def _process(self, result, targets, context):
        if result is None:
            return None
        if not isinstance(result, Result):
            raise UnsupportedNpcMove('Actual native decision result is required')
        if _bool(result.select_basic):
            return self.default(context)
        if result.next_node is not None:
            return self._node(result.next_node, context)
        candidates = [ability for ability in context.specials if result.ability_tag in ability.tags]
        if context.primary is not None and result.ability_tag in context.primary.tags:
            candidates.append(context.primary)
        # This is native ProcessResult's ordered tagged-candidate policy, not
        # an invented first-special fallback. Candidates without targets fail.
        for ability in candidates:
            enemies = self.enemy_targets(ability, context, result.result_target, targets)
            if enemies:
                return Choice(ability, enemies, self.ally_targets(ability, context))
        return None

    def _node(self, node, context):
        if not isinstance(node, Node) or self.depth >= 128:
            raise UnsupportedNpcMove('Missing/cyclic native AI decision graph')
        self.depth += 1
        try:
            roll = self._draw(100, 'AI context chance')
            passed = False
            if context.chance > roll:
                node_roll = self._draw(100, 'AI node chance')
                passed = f32(node_roll) >= f32(node.chance)
            outcome, targets = self._condition(node, context, passed)
            chosen = node.success if outcome else node.failure
            fallback = node.failure if outcome else None
            result = self._process(chosen, targets, context)
            return result if result is not None else self._process(fallback, targets, context)
        finally:
            self.depth -= 1

    def evaluate(self, context, tree):
        if not isinstance(context, Context) or not isinstance(tree, Tree):
            raise UnsupportedNpcMove('Native context/default GameData decision tree is required')
        if context.specials or _bool(tree.should_evaluate_basic):
            result = self._node(tree.root, context)
            if result is not None:
                return result
        return self.default(context)

    def select_move_targets(self, choice, context, *, select_enemy):
        """Post-AI PerformAISuggestedMove order, before actual PerformMove.

        select_enemy must call the genuine controller CalculateAndSetCurrentTarget
        using its separate owner target RNG. Afterwards nonempty ally list ALWAYS
        consumes owner-ability nextInt(count), including count1.
        """
        if not isinstance(choice, Choice) or not callable(select_enemy):
            raise UnsupportedNpcMove('Actual AI result/target-controller callback is required')
        enemy = select_enemy(choice.enemy_targets)
        ally = choice.ally_targets[self._draw(len(choice.ally_targets), 'AI ally choice')] if choice.ally_targets else None
        special = choice.ability is not None and choice.ability.context_id != context.original_primary.context_id
        if special and not any(a.context_id == choice.ability.context_id for a in context.specials):
            raise UnsupportedNpcMove('Selected ability is not in native eligible special contexts')
        indices = [i for i, a in enumerate(context.original_specials)
                   if choice.ability is not None and a.context_id == choice.ability.context_id]
        if special and not indices:
            raise UnsupportedNpcMove('Selected special has no native original-list index')
        return dict(move_type=1 if special else 0,
            special_index=indices[0] if special and indices else 0,
            ability=choice.ability, enemy=enemy, ally=ally)
