"""Constructed type-7 identity and a bounded seeded PerformBonusMove bridge.

Build0.41.1: DefinitionDO.Factory10573B0 constructs its Guid once; effect
Factory1056720 reads that cached definition by reference ID (GameData+1F0).
Only equality is used for the per-owner quota key. An injective 16-byte local
key therefore preserves identity without pretending to reproduce random Guid
bytes. MaxBonusMoves instead comes from EACH reference byte1056A84..1056A89.

PerformBonusMove1C470E0 gates HP/paralysis/flee, records the player out-of-turn
move, increments MaxActionsThisRound, then calls the current basic PerformMove.
The caller owns the surrounding runtime transaction, qualified/chance targets,
controller-selected targets, native presentation callback, and finish evaluator.
Current-owner seeded reentry queues the actual basic until its native finish.
Other reentry/additional actions remain guarded. Both supplied selections are
forwarded into the assistant's controller and every ability qualification.
"""
from dataclasses import dataclass, replace
from hashlib import sha256
from types import MappingProxyType

from journey_bonus_moves import EffectInstance
import journey_reactions as reactions
import journey_turns as turns


DATA_VERSION = '0.41.1:e3_sd4ruRxmH3SwIiNsItA'


class UnsupportedBonusRuntime(ValueError):
    pass


_previous_queued = globals().get('QueuedBonusMove')


@dataclass(frozen=True)
class QueuedBonusMove:
    """Native QueuedMove: BASIC0, Index0, IsBonus=true; real controller IDs."""
    enemy: str
    ally: str | None


if _previous_queued is not None:
    QueuedBonusMove = _previous_queued
del _previous_queued


def _queue(runtime, actor):
    queues = getattr(runtime, 'native_bonus_move_queues', None)
    if (type(queues) is not dict or set(queues) != set(runtime.units)
            or type(queues[actor]) is not list
            or any(type(entry) is not QueuedBonusMove for entry in queues[actor])
            or len(queues[actor]) != runtime.action_states[actor].queued):
        raise UnsupportedBonusRuntime('Actual coherent native bonus-move queue is required')
    return queues[actor]


def continue_queued_move(runtime, actor, *, parent_tape, finish_evaluate):
    """PerformNextMoveIfAvailable1C489D8..1C48AE2 dequeues BEFORE extra AI.

    Only the constructed basic/index0/bonus queue is admitted. Selection and
    RNG prepass happen now, as PerformMove1C48ADD executes the dequeued item.
    The surrounding ability transaction owns rollback of pop and every draw.
    """
    from journey_combat import SeededAbilityDecisions
    queue = _queue(runtime, actor)
    action = runtime.action_states[actor]
    unit = runtime.units[actor]
    if (not queue or action.move_state != 2 or action.awaiting_opening
            or action.maximum - action.actions != len(queue)
            or unit.health <= 0 or reactions.stunned(unit) or unit.fled
            or runtime.outcome or actor in runtime.deaths):
        raise UnsupportedBonusRuntime('Native queued bonus continuation is unavailable')
    if (not isinstance(parent_tape, SeededAbilityDecisions)
            or runtime._active_tape is not parent_tape
            or parent_tape.rng is not runtime._native_ability_rng(actor)
            or not callable(finish_evaluate)):
        raise UnsupportedBonusRuntime('Actual active seeded queue continuation is required')
    entry = queue[0]
    if (entry.enemy not in runtime.units or runtime.units[entry.enemy].side == unit.side
            or runtime.units[entry.enemy].health <= 0 or runtime.units[entry.enemy].fled
            or entry.ally is not None and (entry.ally not in runtime.units
                or runtime.units[entry.ally].side != unit.side)):
        raise UnsupportedBonusRuntime('Native invalid-target queued continuation is not implemented')
    basics = [(identity, row) for identity, row in unit.abilities.items() if row.get('kind') == 'basic']
    if len(basics) != 1 or unit.cooldowns.get(basics[0][0], 0) > 0:
        raise UnsupportedBonusRuntime('Current queued native basic is missing or unavailable')
    identity, row = basics[0]
    queue.pop(0)
    runtime.action_states[actor] = replace(action, queued=len(queue))
    runtime.trace.append(dict(action='native queued bonus move dequeued', unit=actor,
                              enemy=entry.enemy, ally=entry.ally, remaining=len(queue)))
    child_tape = SeededAbilityDecisions(parent_tape.rng, runtime.trace)
    runtime._active_tape = child_tape
    try:
        runtime._execute_move(actor, identity, row['tier'], entry.enemy, child_tape,
                              finish_evaluate=finish_evaluate, ally_target=entry.ally)
    finally:
        runtime._active_tape = parent_tape


class DefinitionIdentities:
    """One catalogue's cached DefinitionDO identities, never wire/report data."""

    __slots__ = ('_keys', '_definitions', '_checkpoint', '_sealed')

    def __setattr__(self, name, value):
        if getattr(self, '_sealed', False):
            raise TypeError('Cached native definition identities are immutable')
        object.__setattr__(self, name, value)

    def __delattr__(self, name):
        if getattr(self, '_sealed', False):
            raise TypeError('Cached native definition identities are immutable')
        object.__delattr__(self, name)

    def __init__(self, data):
        if (type(data) is not dict or data.get('version') != DATA_VERSION
                or type(data.get('effect')) is not dict or not data['effect']):
            raise UnsupportedBonusRuntime('Actual version-bound effect definitions are required')
        definitions = data['effect']
        if any(type(key) is not str or not key or type(value) is not dict or value.get('id') != key
               for key, value in definitions.items()):
            raise UnsupportedBonusRuntime('Cached effect definition identities are ambiguous')
        # Assign a bijection, rather than hashing IDs and accepting a theoretical
        # collision. The actual native Guid's random bits have no quota meaning.
        keys = {key: ordinal.to_bytes(16, 'little')
                for ordinal, key in enumerate(sorted(definitions), 1)}
        digest = sha256()
        for key, guid in keys.items():
            encoded = key.encode('utf8')
            digest.update(len(encoded).to_bytes(8, 'little') + encoded + guid)
        self._keys = MappingProxyType(keys)
        self._definitions = definitions
        self._checkpoint = (DATA_VERSION, len(keys), digest.hexdigest())
        self._sealed = True

    def checkpoint_token(self, definitions):
        """Bind the sealed bijection to the already immutable effect domain.

        Unit.bonus_moves_given remains mutable gameplay and is never included
        in this token. No lookup key or domain attribute can be changed after
        construction; strict result/proof seals need not revisit65k constants.
        """
        if (getattr(self, '_sealed', False) is not True or type(self._keys) is not MappingProxyType
                or self._definitions is not definitions or type(self._checkpoint) is not tuple
                or len(self._checkpoint) != 3 or self._checkpoint[0] != DATA_VERSION
                or self._checkpoint[1] != len(self._keys)):
            raise UnsupportedBonusRuntime('Actual sealed native definition identity domain is required')
        return self._checkpoint

    def __deepcopy__(self,memo):
        # This is the same immutable catalogue domain that CombatRuntime._copy
        # already retains by identity. Quota counters live on mutable units,
        # not here. Copying all definition keys per assist adds no state.
        return self

    def instance(self, reference):
        """Resolve THIS constructed BattleEffectDO, retaining reference quota."""
        if type(reference) is not dict or type(reference.get('id')) is not str:
            raise UnsupportedBonusRuntime('Actual effect reference is required')
        identity = reference['id']
        if identity not in self._keys or self._definitions.get(identity, {}).get('type') != 7:
            raise UnsupportedBonusRuntime('Reference does not resolve a cached bonus-move definition')
        maximum = reference.get('maxBonusMove')
        if type(maximum) is not int or not 0 <= maximum <= 255:
            raise UnsupportedBonusRuntime('Actual reference MaxBonusMove byte is required')
        result = EffectInstance(self._keys[identity], maximum)
        result.validate()
        return result


def perform_bonus_move(runtime, actor, enemy_target, ally_target, *, parent_tape, finish_evaluate):
    """Execute a real assistant basic within an existing seeded transaction.

    The child uses a distinct target/evasion/module prepass, sharing the actual
    BattleRandom object. The parent's tape and attacker registrations survive
    the nested ability. _execute_move owns original graph execution, ordinary
    affected-target completion, death requests and onFinish callbacks.
    A False result is the native early HP/paralysis/flee return, not an attack.
    Any later exception must roll back the CALLER'S whole transaction.
    """
    # Local import avoids a module cycle when CombatRuntime installs this bridge.
    from journey_combat import CombatRuntime, SeededDecisions, SeededAbilityDecisions

    if not isinstance(runtime, CombatRuntime) or type(actor) is not str or actor not in runtime.units:
        raise UnsupportedBonusRuntime('Actual runtime bonus-move controller is required')
    unit = runtime.units[actor]
    if unit.health <= 0 or reactions.stunned(unit) or unit.fled:
        return False
    if (not isinstance(parent_tape, SeededDecisions) or runtime._active_tape is not parent_tape
            or parent_tape.rng is not runtime._native_ability_rng(actor)):
        raise UnsupportedBonusRuntime('Actual active parent tape and shared BattleRandom are required')
    if type(enemy_target) is not str or enemy_target not in runtime.units:
        raise UnsupportedBonusRuntime('Actual selected enemy controller is required')
    if runtime.units[enemy_target].health <= 0 or runtime.units[enemy_target].fled:
        raise UnsupportedBonusRuntime('Native invalid-target bonus continuation is not implemented')
    if ally_target is not None and (type(ally_target) is not str or ally_target not in runtime.units
                                   or runtime.units[ally_target].side != unit.side):
        raise UnsupportedBonusRuntime('Actual selected allied controller is required')
    if unit.side == runtime.units[enemy_target].side:
        raise UnsupportedBonusRuntime('Selected bonus enemy is outside the native enemy side')
    if runtime.outcome or not unit.alive or actor in runtime.deaths:
        raise UnsupportedBonusRuntime('Native bonus owner/resolution continuation is unavailable')
    action = runtime.action_states[actor]
    self_reentry = (action.move_state == 1 and isinstance(parent_tape, SeededAbilityDecisions)
                    and getattr(parent_tape, 'module_owner', None) == actor)
    if (action.awaiting_opening or not self_reentry and
            (action.move_state == 1 or action.queued or action.actions != action.maximum)):
        raise UnsupportedBonusRuntime('Native bonus reentry/queued/additional actions are not implemented')
    queue = _queue(runtime, actor) if self_reentry else None
    if self_reentry and (action.maximum - action.actions != len(queue) or len(queue) >= 16):
        raise UnsupportedBonusRuntime('Native self-reentry bonus queue is outside the bounded coherent path')
    basic = [(identity, row) for identity, row in unit.abilities.items() if row.get('kind') == 'basic']
    if len(basic) != 1:
        raise UnsupportedBonusRuntime('Current native bonus basic ability is missing or ambiguous')
    identity, row = basic[0]
    definition = runtime.data['ability'].get(identity)
    if definition is None or definition.get('allyTargetingRuleId') and ally_target is None:
        raise UnsupportedBonusRuntime('Actual selected-ally choice for the native bonus basic is required')
    if unit.cooldowns.get(identity, 0) > 0:
        raise UnsupportedBonusRuntime('Native bonus basic cooldown admission is not implemented')
    if (runtime.native_ability_context is None or runtime.native_move_callbacks is None
            or runtime.native_move_observers is None or not callable(finish_evaluate)):
        raise UnsupportedBonusRuntime('Actual bonus ability and finish configuration is required')
    if runtime.move_statistics is None or actor not in runtime.native_original_basic_ids:
        raise UnsupportedBonusRuntime('Actual native bonus-move statistics configuration is required')

    # Do not merge or clear affected/attacking lists here. Selection appends the
    # assistant, and completion removes only it, retaining the parent's lifetime.
    runtime.move_statistics.admitted_bonus_move(runtime._statistics_unit(actor),
        current_health=unit.health, paralyzed=False, fled=False)
    runtime.action_states[actor] = replace(action, maximum=turns.int32(action.maximum + 1))
    if self_reentry:
        # PerformMove1C482CD branches BEFORE actions++, target writes and
        # ability selection;1C487D7..8832 enqueues the supplied basic request.
        queue.append(QueuedBonusMove(enemy_target, ally_target))
        runtime.action_states[actor] = replace(runtime.action_states[actor], queued=len(queue))
        runtime.trace.append(dict(action='native bonus move queued during current move', unit=actor,
                                  enemy=enemy_target, ally=ally_target, queued=len(queue)))
        return False
    child_tape = SeededAbilityDecisions(parent_tape.rng, runtime.trace)
    runtime.trace.append(dict(action='native bonus move admitted', unit=actor, ability=identity,
                              enemy=enemy_target, ally=ally_target))
    runtime._active_tape = child_tape
    try:
        runtime._execute_move(actor, identity, row['tier'], enemy_target, child_tape,
                              finish_evaluate=finish_evaluate, ally_target=ally_target)
    finally:
        runtime._active_tape = parent_tape
    return True
