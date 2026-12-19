# Native turn and critical tracking

`helper/journey_turn_statistics.py` implements build0.41.1 event reducers from
read-only static inspection of the installed assembly. It runs ordinary Python;
no copied machine code or live account calls are involved. These checks do not
establish a complete battle or server quest advancement.

| Native checkpoint | Implemented behavior |
| --- | --- |
| Tracking `TurnStarted` `0x1C31400` | Finalize/reset previous enemy-death batch first; for a player remove current category streaks absent on this actor, increment present categories and update maxima; on the first enemy turn copy the best dictionary once, then clear current streaks on every enemy turn |
| `FinalizeStats` / `RecordEnemyDeathsFromPreviousTurn` `0x1C31B80` | Update maximum enemy deaths and reset the current batch; does not alter critical/category streaks |
| `PlayerDealtCriticalHits` `0x1C31BA0` | Add actual critical count, update best, then reset current streak if the actual target list has more enemy entries than the critical count; allied targets are excluded and duplicate enemy list entries count. Damage-module caller `0x13DAA37` admits this only when both CurrentUnit and actual damage attacker are player-owned |
| `PlayerEvasionSuccessful` `0x1C30C60` | Unconditional signed32 increment at the genuine callback |
| `PlayerMovedOutOfTurn` `0x1C30C70` | Unconditional signed32 increment at the genuine callback |
| `PlayerRemovedTurnMeterFromEnemy` `0x1C30C80` | Promote the single argument to double then add; no leaf clamp |
| `PlayerPerformedSpecialAbility` `0x1C30CA0` | Unconditional signed32 increment at the genuine callback |

The runtime must pass current `StatisticsUnit` identities/categories and the
actual affected target sequence. It must call move counters at their execution
checkpoints; selection alone does not count a special. Basic ability tags are
handled by the separate native ability-tag tracker. The module does not guess
missing subscriptions or derive statistics from a requested outcome.

`MoveStatistics.admitted_move` implements the actual player-special test at
`PerformMove 0x1C48456..0x1C485A3`: compare the selected definition identifier
against `UnitDO.Definition.AttackAbility.Definition.Id`, before pre-ability
conditions. The test is not simply move type1. `admitted_bonus_move` implements
the health/paralysis/flee/owner gate at `PerformBonusMove 0x1C470E0..0x1C47185`,
before that method calls PerformMove. Later move rejection does not retroactively
remove its out-of-turn count.

The critical batch callback follows the damage module's result callback
`0x13DAA0C` and precedes its module-finish callback. The count accumulates only
critical enemy hits (`0x13DA463`) in this actual batch. A player's counter during
an enemy turn still has per-unit damage critical statistics, but does not enter
this particular streak.

Regression cases cover shared and interrupted category streaks, the immutable
first-enemy-turn snapshot, partial critical AoE, mixed allied/enemy targets,
finalization boundaries, dictionary order and integer/single/double arithmetic.
