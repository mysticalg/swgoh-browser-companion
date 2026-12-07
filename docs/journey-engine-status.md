# Full Journey engine status

Goal: **Full Journey completion: passives, reactions, buffs/debuffs/aoe, abilities, and automatic turn/stage handling and combat rules/conditions automatically done so we can complete each objective/quest automatically. Whole battle death, turn and stage handling. A stripped down version of combat sufficient to complete each quest correctly on the live server.** The goal is active and is not complete. Coverage includes all53 native Journey Guide entries and287 tiers, including Galactic Legends, Starkiller, fleet and other Journeys. Passing a representative fixture does not establish that broader coverage.

The immediate priority is the first working Thermal Detonator quest, followed
by a few straightforward buff/debuff quests. [Split attack phases](journey-split-attack-phases.md)
now retain actual counters and scheduled deaths through the native evaluator;
[opening states31–34](journey-opening-runtime.md) connect real RNG, statistics,
target selection and move execution. [Fresh random streams](journey-random-streams.md),
[healing](journey-healing.md), [turn statistics](journey-turn-statistics.md)
and [final unit state](journey-final-state.md) have additional source-backed
implementations. None establishes a new live quest increment. Thermal's
remaining admission includes Zam's complete active opening set and the
authenticated battle/result path. A legitimate ability-then-retreat route is
being investigated because this quest requires attempts, not victories.

Latest combat continuation: [seeded character abilities](journey-seeded-abilities.md)
now execute Zam's original special and basic without supplied success outcomes
from actual configured character pools and a known internal random state,
including potency, resistance, Speed Up, critical/mitigated detonations,
early detonation, turn-meter recovery and local attempt metrics. Critical,
resistance/chance and recovery leaves have original-code comparison evidence.
Triggered child selection/source routing, critical/received-critical reactions
and recent-damage context are connected for admitted paths. This does not
complete general seeded battle decisions, all passives, counter/death/stage
scheduling, battle serialization or live quest validation; automatic first
clears and the Thermal Detonator quest remain guarded.

Whole-battle lifecycle continuation now executes [death-turn state37](journey-death-turn-continuation.md)
through the real turn evaluator, rather than stopping at its state request.
[Stage routing and carryover](journey-stages.md) implement native42→44,
encounter-end decisions and guarded asynchronous operation sequencing.
The [ordinary headless death callback adapter](journey-death-callbacks.md) is
now connected to actual combat state: statistics precede grouped reactions,
own DEATH precedes finished/idle evaluation, and completed death latches remain
while cooldown/round state38/39 advances. Explicit cinematic/layout profiles
also execute synchronous40/41 and preserve the headless skip-frame flag.
[Encounter recovery](journey-encounter-recovery.md) is connected transactionally
to health/protection, regeneration and actual heal reactions under its explicit
profile, including source-verified noncontext health-limit trackers when the
native Mathf.Epsilon profile is explicit. [The death wait scheduler](journey-death-scheduler.md)
is connected to inline lethal damage and real death callbacks, using actual
per-unit timing and admitted zero-tween-job inputs; it preserves native frame
transition order. Automatic attacking-unit registration, remaining turn/AI/counter decisions, next-stage loading/opening
rules and battle result records still need completion before a whole battle
or live quest completion is claimed. The Thermal Detonator planner reports this
specific distinction and still does not submit invented progress.

Further integration now owns [attacker registration](journey-attack-registrations.md),
pre-effect38/39 and post-effect40/41 callbacks, cached dodge notifications and
seeded normal/deferred-counter execution for admitted nonlethal phases. Native
enum translation was independently checked for all102 protocol entries after a
test caught an incorrect post-effect mapping. Genuine damage, kill, death and
turn statistics now update at their source checkpoints from explicit native
unit identities/category order; healing/stat-tracking and complete result state
still have additional integration work. A lethal early-detonation fixture
preserves the first killer latch while emitting the outer basic's native kill
callback and ignoring repeated death requests. None of these offline cases
establishes a server quest-counter change.

| Requirement | Current authoritative implementation | Still required for completion |
| --- | --- | --- |
| Native battle inputs and initialized stats | Owned character inputs, restricted NPC replacement stats, explicit resume guards;992 original-client pre-effect query comparisons from the previous stat work | Scaled/progression overrides, loaned units, complete resume state, fleet crew derivation and comparisons for all used input shapes |
| Passives | Atomic unique initialization; all four Mission/Zaalbar unique graphs at tested tiers initialize together in offline tests; explicit squad-role targeting; unsupported graphs/tier gaps block initialization | Remaining native graph operations, leader ability activation/order, grouped dispatch, complete opening sets for every supported encounter |
| Persistent conditions | Counts; reset/latch; typed tag/category and health crossings; priorities; DOT/daze; numeric potency/counter/taunt/offense/defense/critical avoidance; single-tag dispel and instance/final-tag notification order | Broader numeric stats, classification of remaining kinds, leader/configuration variants, multitag/resistible/cross-type dispel, copy/replace and grouped lifecycle operations |
| Reactions | Directed effect routing plus atomic normal-move/deferred-counter phase replay; strict native chance comparison, stun/flee/stealth gates, taunt priorities; derived main-squad order and current counter target pools for verified PvE inputs; no counter chains | Weighted/AI target choice, overkill view-state validity, seeded RNG/draw order, assist/other bonus queues, death/revive/flee ordering, complete damage/critical/recovery callbacks and native full-phase trace comparisons |
| Blackboard counters | Zaalbar's whole first unique: incoming-hit counts, contextual defense replacement, reset/full-turn expiry and resulting damage changes under controlled inputs | Condition callbacks, contextual blackboard arithmetic, comparisons/limits, squad counters and resumed state; native combat trace comparisons |
| Automatic turns | Native clock math and explicit tie input; action-state records, fixed-one-action end-of-turn/cooldown tail connected after replayed counters; native descriptive-tag callbacks, special cooldown-start timing, guarded round counters/notifications, connected ready/start conditions, actor meter reset and stun skip; normal speed-owner selection with explicit ties plus all-controller speed cooldown/fill advance | Complete status/view checks, multi-action and other bonus/assist handling, verified battle RNG initialization/draw order, priority/bonus owner selection, AI/actions, speed-cooldown activation/modifier graphs and remaining context rules, remaining StartUnitTurn tracking/selection callbacks, EndRound cleanup/timers and full speed-stage status/configuration/view handling |
| Stages | Native encounter cells and required-for-progress flags decoded; ordinary owned-character request flags corrected; native progress, module-status and explicit observed-view readiness components connected to committed combat state | Complete death/encounter transition FSM, timers/configuration, recovery/carryover, stage-specific initialization and scripts; timeout unit-class/summon inputs are not broadly adapted yet |
| Special combat rules | Native target predicates, restricted event/query/resolution graphs, damage/recovery/HP limits and source-backed component cases | Per-tier forced moves, buffs/debuffs, survival/kill/ability-use rules and other remaining mechanics; full native trace comparisons |
| Automatic account clears and quests | Native first-clear guards remain; eligible official simulations are separate | Only execute a tier when its complete mechanics are validated; verify genuine server tier/quest advancement and rewards, never report a fabricated win |
| Ability/buff/debuff/kill feats and quests | Basic/special ability-tag and qualified effect-attempt counts connected to committed offline execution, with player attribution and transactional rollback; legacy client-reported quest criteria are separate and do not prove authentic execution | Complete gain/application/kill and other stat tracking, opening ability-use counts, objective-directed squads/abilities and enemy routes, complete death callbacks, all required ability/effect graphs and saved server-counter/reward verification for each supported condition |

The current phase makes no account purchases, upgrades, resource debits or battle entries. It does not reset or enlarge the earlier crystal allowance. Tests and local native leaf comparisons are separate from live completion evidence.

## Immediate source-backed work remaining

- Numeric effects use `BattlePersistentEffectsController.GetAffectedAmount` (`0x1AEBD30`), callback `0x1AF1D90` and taunt's reducer (`0x1AEC1C0`) for six supported stats. Offense/defense and critical-avoidance modifiers feed their physical/special aliases; native rounding/floors are preserved. Critical-hit decisions are still explicit inputs. Core/mastery dependencies, maximum-pool preservation and other stat paths remain blocked.
- `GetStackingLine` (`0x1AEF760`) uses explicit overrides, leader source identity, or the unique-line mode controlled by `GameConstants.UseUniqueAbilityStackingLine` (`0x25D9`). The0.41.1 client snapshot read false. Metadata strings and the distinct GUID sentinel are resolved and implemented for this snapshot; other flag modes and leaders still need input/configuration handling.
- `BattleEffectDO.Factory.Get` (`0x1056D60`) sets persistent-buff/debuff flags. Classification (`0x1057150`) now handles accepted numeric coefficients, including contextual coefficients and forced flag precedence;120,000 native component comparisons passed. Remaining effect kinds/override paths still need expansion.
- Battle `IStatSource.GetCompoundableStatContribution` (`0x1C52F10`) delegates to persistent contributions; the noncompoundable contribution (`0xFE78A0`) is zero. `StatCalculator.GetCalculatedStatValue` (`0x103D310`) receives the cached initial query plus those contributions, aliases/core dependencies and percent modifiers. Reproduce its float32 order rather than reverse-engineering already-rounded UI values.
- Mission's raw-tier3 and Zaalbar's raw-tier4 unique sets now initialize together and combine with an unmodified native basic/counter graph under explicit phase inputs. Zaalbar's second unique contributes22% critical-avoidance state, ally-health-triggered taunt/retribution and two-full-turn expiry. Automatic death/revive sequencing, complete critical-roll calculation, later Omicron variants, Rancor scripts, other opening sets and native trace comparisons remain. Revan is not yet ready for automatic clears.
- `replay_native_attack_phase` now derives current counter target pools and native enemy order from sorted squad cells and known tactic configuration. `from_native_inputs` configures this for newly captured PvE inputs at the verified data version; older snapshots missing targeting metadata remain guarded. `replay_attack_phase` also retains explicit observed pools/order for comparison fixtures. Both consume supplied counter rolls/target indices and execute queued basic graphs after the root move, without counter chains. Automatic action/weighted target choice, seeded decision generation, overkill view state, death/stage transitions and account completion remain guarded. See [targeting evidence](journey-targeting.md).

See [ability evidence](journey-abilities.md) for implemented paths and precise validation limits. Current full encounter readiness remains false.

The [encounter continuation](journey-encounters.md) fixes missing required-for-progress flags in generated owned-character squads and implements native status/readiness leaves.20,020 original predicate and20,001 original TrueForAll comparisons matched. The runtime checkpoint uses committed damage and native main lists, remains read-only and does not finish death callbacks or advance a stage. No new server quest counter, tier clear or reward is claimed.

The [turn evaluator continuation](journey-turn-evaluation.md) now connects non-quit status/override resolution, readiness, pending actions/queues, counters, transformed END_OF_TURN recipients and deferred/immediate state requests to committed combat state. Tagged unique turn cooldowns are corrected in the existing normal tail as well.439 regressions and4,000 original evaluator control-flow comparisons passed with controlled callee hooks. Immediate encounter-end handlers remain pending, death/FSM scheduling is not complete, and no additional live clear is verified.

The death callback subscription audit corrected an earlier ordering error: native grouped ally/enemy-death conditions run at death start; the victim's own DEATH runs at death finish. Separate transactional phase APIs now preserve that split, including known native main-list membership for reserve grouping. Seventeen death regressions and eight original native tail-dispatch cases cover this correction. Automatic CharacterFsm execution and complete callback/state handling remain unfinished; no new live completion is claimed.

The [turn-tail implementation](journey-turns.md) now replays END_OF_TURN and current-owner turn-based special cooldown processing after supported normal/deferred-counter components. Its action metadata and pending-move guards do not establish automatic turn/stage execution. The native cooldown harness passed70,224 isolated setter/decrement comparisons; guarded EndRound counters and separate round notifications are connected offline. The [turn-start continuation](journey-turn-start.md) now connects ready/action state, explicit action draws, start conditions, opening meter reset and a native stun skip. The [speed continuation](journey-speed.md) now connects normal owner selection and all-controller fill/speed-cooldown advancement to successive turns. Priority/bonus turns, speed-cooldown activation/modifiers, cleanup, timers, seeded decisions and death/stage orchestration are still required. These engine regressions have not established another live quest completion.

The [local criteria tracker](journey-criteria.md) records execution rather than filling counters from quest targets. Its effect counts are attempts, including chance failures/resists after native qualification; they are not successful buff gains. Damage-path per-unit kill counts now come from the native inline kill callback, with original on-kill effects and explicit death-condition checkpoint replay. Automatic death completion, other kill paths and full category aggregation remain unsupported; see [death ordering and limits](journey-deaths.md). This is not connected to a battle-result serializer or account claim path.
