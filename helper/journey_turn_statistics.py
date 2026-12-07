"""Source-backed native turn/category/critical tracking for build0.41.1.

These are local event reducers. Callers must invoke them at actual combat
checkpoints with current native identities, categories and affected targets;
no outcome or desired quest total creates statistics. No native code runs.
"""
from dataclasses import dataclass, field

from journey_damage import f32
from journey_results import StatisticsUnit, UnsupportedResult, _integer, signed


def _unit(value):
    if not isinstance(value, StatisticsUnit):
        raise UnsupportedResult('Actual current native statistics unit is required')
    value.validate()
    return value


@dataclass
class TrackingState:
    """BattleStatTrackingController's fresh fields, not inferred results.

    Category dictionaries retain actual first-insertion order. Categories
    supplied to turn_started must be the CURRENT UnitCategories enumeration,
    rather than an initial definition's categories after a transformation.
    """

    most_enemy_deaths_per_turn: int = 0
    longest_player_crit_streak: int = 0
    best_category_turn_streaks: dict = field(default_factory=dict)
    current_enemy_deaths_per_turn: int = 0
    current_player_crit_streak: int = 0
    current_category_turn_streaks: dict = field(default_factory=dict)
    best_category_streaks_before_enemy_turn: dict = field(default_factory=dict)
    enemy_has_played_a_turn: bool = False

    def validate(self):
        for value in (self.most_enemy_deaths_per_turn, self.longest_player_crit_streak,
                      self.current_enemy_deaths_per_turn, self.current_player_crit_streak):
            _integer(value)
        if type(self.enemy_has_played_a_turn) is not bool:
            raise UnsupportedResult('Native first-enemy-turn latch is absent')
        for rows in (self.best_category_turn_streaks, self.current_category_turn_streaks,
                     self.best_category_streaks_before_enemy_turn):
            if type(rows) is not dict or any(type(key) is not str or not key for key in rows):
                raise UnsupportedResult('Actual ordered category counter dictionary is required')
            for value in rows.values():
                _integer(value)

    def finalize_stats(self):
        """FinalizeStats/RecordEnemyDeathsFromPreviousTurn1C31B80.

        Native finalization does not reset/finalize critical or category
        streaks; those maxima update at their own event checkpoints.
        """
        self.validate()
        self.most_enemy_deaths_per_turn = max(self.most_enemy_deaths_per_turn,
                                             self.current_enemy_deaths_per_turn)
        self.current_enemy_deaths_per_turn = 0

    def opponent_unit_died(self):
        """Tracking callback only; native StatController tests victim owner."""
        self.validate()
        self.current_enemy_deaths_per_turn = signed(self.current_enemy_deaths_per_turn + 1, 32)

    def turn_started(self, actor):
        """Native TurnStarted1C31400, called after StatController turn count.

        A new player category streak excludes intervening OTHER player
        categories as well as enemy turns. The first enemy turn snapshots
        the best dictionary once, before clearing the current dictionary.
        No critical-streak field is touched here.
        """
        actor = _unit(actor)
        self.finalize_stats()
        if actor.owner == 1:
            if not self.enemy_has_played_a_turn:
                self.best_category_streaks_before_enemy_turn = dict(self.best_category_turn_streaks)
                self.enemy_has_played_a_turn = True
            self.current_category_turn_streaks.clear()
            return
        categories = actor.categories
        for category in tuple(self.current_category_turn_streaks):
            if category not in categories:
                del self.current_category_turn_streaks[category]
        for category in categories:
            self.current_category_turn_streaks[category] = signed(
                self.current_category_turn_streaks.get(category, 0) + 1, 32)
        for category, count in self.current_category_turn_streaks.items():
            if category not in self.best_category_turn_streaks or self.best_category_turn_streaks[category] < count:
                self.best_category_turn_streaks[category] = count

    def player_dealt_critical_hits(self, crits_applied, targets):
        """PlayerDealtCriticalHits1C31BA0 with the actual affected target list.

        Crit count is the native call's count, NOT inferred from damage or
        number of enemy targets. Targets are enumerated as a list: duplicate
        controller references still count. Best updates before an incomplete
        critical application resets the current streak.
        """
        self.validate(); _integer(crits_applied)
        if type(targets) is not tuple:
            raise UnsupportedResult('Actual ordered affected-target list is required')
        enemy_count = sum(_unit(target).owner == 1 for target in targets)
        self.current_player_crit_streak = signed(self.current_player_crit_streak + crits_applied, 32)
        self.longest_player_crit_streak = max(self.longest_player_crit_streak,
                                             self.current_player_crit_streak)
        if enemy_count > crits_applied:
            self.current_player_crit_streak = 0

    def damage_effect_completed(self, current_actor, attacker, crits_applied, targets):
        """ApplyToTargets13DA0E5..194/13DAA11..37 native tracking gate.

        Both the current turn actor AND the actual damage attacker must be
        player-owned. A player's counter on an enemy turn does not enter this
        streak. The damage module invokes this after its result callback, not
        once per target, and before its module completion callback.
        """
        if current_actor is None or _unit(current_actor).owner != 0:
            return False
        if _unit(attacker).owner != 0:
            return False
        self.player_dealt_critical_hits(crits_applied, targets)
        return True


@dataclass
class MoveStatistics:
    """Unconditional StatController event leaves; checkpoint caller owns gates.

    A special ability is not counted merely because it is selected. Invoke
    the native PlayerPerformedSpecialAbility checkpoint only when reached by
    actual execution. Basic ability tags use the separate ability tracker.
    """

    successful_evasions: int = 0
    out_of_turn_moves: int = 0
    special_abilities: int = 0
    turn_meter_removed: float = 0.0

    def evasion_successful(self):
        _integer(self.successful_evasions)
        self.successful_evasions = signed(self.successful_evasions + 1, 32)

    def moved_out_of_turn(self):
        _integer(self.out_of_turn_moves)
        self.out_of_turn_moves = signed(self.out_of_turn_moves + 1, 32)

    def performed_special_ability(self):
        _integer(self.special_abilities)
        self.special_abilities = signed(self.special_abilities + 1, 32)

    def admitted_move(self, actor, selected_definition_id, original_basic_definition_id):
        """PerformMove1C48456..1C485A3 after its initial actual admission.

        The native test compares definition identifiers with the original
        UnitDO.Definition.AttackAbility identifier. It does not test move_type.
        This callback precedes pre-ability conditions and actual effects.
        """
        actor = _unit(actor)
        if any(type(value) is not str or not value for value in
               (selected_definition_id, original_basic_definition_id)):
            raise UnsupportedResult('Actual selected/original basic definition IDs are required')
        if actor.owner == 0 and selected_definition_id != original_basic_definition_id:
            self.performed_special_ability()

    def admitted_bonus_move(self, actor, *, current_health, paralyzed, fled):
        """PerformBonusMove1C470E0 through its call to PerformMove.

        This initial gate occurs before PerformMove's separate admission; the
        out-of-turn statistic can therefore increment even if that later
        admission rejects the move. Do not defer it until successful damage.
        """
        actor = _unit(actor); _integer(current_health)
        if type(paralyzed) is not bool or type(fled) is not bool:
            raise UnsupportedResult('Actual native paralysis/flee state is required')
        if current_health <= 0 or paralyzed or fled:
            return False
        if actor.owner == 0:
            self.moved_out_of_turn()
        return True

    def removed_turn_meter_from_enemy(self, amount):
        #1C30C80 promotes its SINGLE argument to DOUBLE before accumulating.
        # The native leaf does not clamp a negative input.
        self.turn_meter_removed += float(f32(amount))
