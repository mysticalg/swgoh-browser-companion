# Encounter progress and readiness components

This update fixes ordinary owned-character squad serialization and connects
source-backed encounter-status predicates to committed offline combat state.
It does not establish a new automatic Journey clear. Death callbacks, FSM
scheduling, stage transitions, complete combat decisions and result reporting
remain guarded; `full_encounter_ready` and quest-criteria readiness remain false.

## Native inputs and request correction

Source: installed build0.41.1 `GameAssembly.dll`, SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
Addresses below are RVAs.

- `SquadCellDO(UnitDO)` `1066500` sets `DeathRequiredForEncounter` at offset13
  to true. `SquadDO.Factory.GetProto` `106A9D3` copies that byte into
  `Protos.SquadCell.ProgressItem` at offset38, protocol tag11.
- Both inbound squad-factory overloads (`106AB00`, `106B3A0`) copy ProgressItem
  back to DeathRequiredForEncounter. `BattleUnitController.Initialize`
  `1C4249C` transfers it to the controller's offset94 flag.
- Generated ordinary owned-character cells now include tag11=true, including
  owned partners added to an event preset. Preset cells retain their exact
  supplied true/false flags. Fleet and Era/loaned serialization is unchanged:
  their additional rules have not been validated by this constructor finding.
- The battle-input adapter retains the protocol's absent-tag default false.
  Older already-decoded snapshots that lack this metadata stay unknown in
  combat state. Overkill tag17 is retained separately; it is not treated as a
  substitute for required-for-progress or proof of view-state validity.

## Status rules connected to combat state

`CombatRuntime.encounter_checkpoint` uses its native main-squad lists and
committed health/flee/required flags. Reserves are not silently included. It
returns a diagnostic status and optional observed-view readiness without
changing units, outcome, death latches, traces or criteria, advancing a stage,
or submitting an account result.

| Source | Implemented rule |
| --- | --- |
| `UpdateEncounterStatus` `19B8B80` | Leave a current non-IN_PROGRESS status alone. Otherwise consult the module. Module VICTORY/DEFEAT wins immediately. Evaluate player TrueForAll first, then opponent TrueForAll. Opponent complete takes precedence over player complete, including simultaneous deaths/empty lists. Preserve module DRAW only if neither side completed; other module values become IN_PROGRESS. |
| Shared predicate `1AD8CA0` | A unit is complete when it fled, has HP at most zero, or is not required for encounter progress. No deployed/selectable/visibility predicate is added. |
| PvE `1991ED0`, Conquest `185A570` timeout modules | Before expiry retain the supplied status. After expiry, any living opposing main unit defeats the player unless it is an untransformed summon or has native UnitClass COMMANDER. A transformed summon counts. Fled/not-required flags are not timer exemptions. Missing summon/class data blocks only branches that need it. This is not assumed to describe other battle modes. |
| `AllUnitsIdleOrDestroyed` `1D80750` | Player main list then opponent main list: an absent underlying FSM passes; otherwise IsIdle or IsDestroyed must pass. HP zero alone does not pass. |
| `EncounterMayProceed` `19B82A0` | Reject shutdown, NOT_STARTED status, any busy undestroyed main unit, a null current unit, or a portrait animation. Actual observed FSM flags are required; death completion is not invented from HP. |

Native UnitClass, summoned/transformed flags and observed view state have
explicit inputs; broad account/native-adapter coverage for them remains
unfinished. The read-only live process audit found no active battle controllers
to compare. It did not enter a battle, change process memory or spend resources.

## Validation and remaining work

`tools/verify_journey_encounter_native.py` checks the source hash and exact
constructor/serialization instructions, then executes the original non-null
predicate and List.TrueForAll in isolated dummy buffers.20,020 predicate and
20,001 list cases matched, with no game process access. These are leaf-function
comparisons, not a complete native status/module/scheduler trace.

Offline regressions cover packet defaults, generated/preset flags, adapter
propagation, status precedence, short circuits, timers, explicit view gates,
main-list membership and committed lethal damage without mutation or false
stage readiness. The existing lethal-phase guard remains.

The next execution work is the complete death-started/finished subscriber
order and EvaluateTurnConditions, then stage FSM/carryover. ApplyAttackDamage
calls the FSM's PlayDeath inline (`1C49B3E`) after kill credit and before
received-damage/health-steal processing. Suppressed death animation can affect
callback timing; replaying every death only after an entire ability is not an
established native ordering. Original CharacterFsm timing/configuration must
be connected before allowing automatic lethal phases.
