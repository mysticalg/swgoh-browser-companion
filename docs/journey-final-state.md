# Native final-unit and BattleState translation

`helper/journey_final_state.py` implements offline final unit-state arithmetic,
native protocol translation and the source-backed ordinary character
`BuildCurrentBattleState` membership path. It sends no requests and creates no
outcome, reward or quest counters. It consumes actual terminal values and
explicit native lists. Summon/transform/replacement/fleet factory paths and
the finish lifecycle remain separate work.

The source is installed build0.41.1 GameAssembly, SHA-256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
Evidence below is static disassembly and addressed IL2CPP/protocol metadata.
No new original-execution comparison was performed for this helper.

## Percentage snapshots and maxima

`BattleUnitStateDO.Factory.Get(F9AA90)` captures the actual UnitDO identity,
health/protection/turn percentage, ability cooldown dictionary and flags.
Three different maximum values must remain distinct:

- CurrentHPPercent uses battle-controller modified native stat1, truncated to
  int32. It clamps current raw HP with one maximum query, then makes a second
  query for the denominator (**1C3D990–1C3DB5B**).
- CurrentPermanentShieldPercent queries the shield controller's actual owner,
  modified native stat25/protocol28. A nonpositive first maximum returns0;
  otherwise it queries the denominator again. Its math is float32 division
  followed by float32 multiplication100 (**1C3DF80–1C3E020**). It does not
  upper-clamp the raw shield percentage.
- StateDO `GetMaxHealth(F9A430)` and `GetMaxShield(F9A580)` query the underlying
  **UnitDO IStatCalculator**, after clearing cached UnitDO context120/128.
  These are not the current battle effect-modified maxima. The latter
  protection maximum is separately captured as BattleContextMaxShield,
  truncated int32 and sign-extended int64 (**F9AD35–F9AD63**).

HP percentage uses System.Decimal division, multiplication100 and
Decimal.ToSingle, not float32 division. `health_percent` implements these two
decimal96 boundaries and the native double conversion before single:
`(high32*2^64 + unsignedLow64)/DoublePowers10[scale]`
(**3BEFC60–3BEFD76**, called by **3BEBA7A–3BEBA7F**). The helper admits positive
int32 health maxima and finite state only. The decimal model has ordinary
high-precision ratio regressions, but native decimal96 edge-case execution
parity is not established by those tests.

Current speed-fill percentage divides native field208 by the verified
UnitSpeedFillMax1000 and multiplies100, with float32 rounding
(**1C3E150–1C3E1C8**). The overflow getter reads its separate native field20C;
it does not add208+20C (**1C3E0D0–1C3E149**). The converter serializes regular
TurnPercent, not the overflow percentage.

## Numeric unit fields and percentage text

`BattleService.TranslateBattleUnitStateDO(F93460)` obtains current health as:

```
ratio = float32(HealthPercent / 100)
current = float32(UnitDO_maxHealth * max(0, ratio))
CurrentHealth = int64(ceil_single(current))
```

Protection follows the same rule. MaxHealth/MaxShield also pass through
ceil-single. Source **F935E3–F935F2**, **F93861–F93888**,
**F938A6–F938B5** calls **BAADC0** before CVTTSS2SI64. Its SSE fast leaf
**B94D60** is `ROUNDSS xmm0,xmm0,0xA;RET`: round toward positive infinity,
suppress exceptions. The fallback matches ceiling. These numeric fields are
not truncated, nearest-even rounded, or copied directly from current raw HP.

Percent text is separately clamped0..100; numeric current values use only the
lower ratio clamp. This distinction matters if a real captured percentage
temporarily exceeds100. No helper fabricates full health for a win.

The original uses Single.ToString(null, invariant NumberFormatInfo) through
Number.FormatSingle **3B7AE40→3B7B0B0**. Its default precision is7 at
**3B7B160**. The null format parses as `G` at **3B7E8C3–3B7E8CD**. Default
general formatting uses the precision from the number buffer
(**3B7EC07–3B7ECC1**), fixed notation for exponent>=-4 and <7, otherwise
uppercase E with signed minimum-two-digit exponent.

This is legacy seven-significant-digit **half-up** formatting, not Python
`format(.7g)` or a nine-digit roundtrip string. `DoubleToNumber(3B86E90)` calls
ecvt **B7BA20→B7B7E8→B7B96C→B929A0**. The latter passes legacy rounding flag0
to **B928D0**. **B928E4–B928FD** uses discarded-digit>=5, bypassing its
floating-rounding-mode/ties-even branch. Thus exact float32 `1.0078125`
formats as `1.007813`; Python `.7g` produces `1.007812`.

## Actual flags, IDs and cooldowns

Native unit identity comes from UnitDO.Id, not a runtime dictionary alias.
Fled, commander, deployed and unscathed are explicit current native fields;
unscathed cannot be inferred from current full HP after healing. Commander
derives from UnitDefinition.UnitClass byteC4==1 (**F9AD75–F9ADA0**), and
deployed is supplied by the state-list factory. No defaults are provided for
these flags in NativeUnitState.

Factory **F9AEFB–F9B051** iterates native `_limitBreakAbilityContexts`+100
(specials), followed by `_uniqueAbilityContexts`+110 at
**F9B0BD–F9B211**. Each row is an AbilityContext, not a
BattleUnitAbilityController: its CooldownCounter is field14 and its AbilityDO
is field38. The dictionary key is AbilityDO.Definition+70.Id+70. Only the
first entry per identifier is inserted. Basic attackF8, leader108, ultimate118
and granted120 are not included by this factory dictionary. The converter preserves that dictionary order and
copies the signed cooldown into BattleUnitAbilityState (**F9394A–F93A3E**).
The helper requires this actual deduplicated tuple. It does not infer absent
ability cooldowns from a skill tier or invent a zero for missing data.

The original converter leaves progress-item, overkill-item and overkill-damage
at their defaults. It does not serialize ActiveEffects, ActiveShields,
CalculatedStats, ModifiedStats, BlackboardState or DeathRequiredForEncounter
from StateDO. The final-state helper follows those protocol fields only.

## BattleState and encounter indices

`TranslateBattleStateDO(F93AA0)` creates a fresh nested BattleData containing
**only BattleSeed1 and EncounterIndex10** (**F93BFB–F93C0C**); it does not
resend the original encounter/definition/reward catalogue.

The outer EncounterSequenceNumber is derived from actual current encounter
ID with **EncounterIdHelper.GetIndex(F9C350)**, then type-specific subtraction
(**F93B69–F93BB9**): Guild Raid native type3 subtracts won+1; Territory Strike
type4 and Covert type5 subtract1; all other known types subtract won. A
victory can already have advanced the controller encounter ID by one; the
source subtraction handles that. Packet list index0 is not a replacement.

The three actual StateDO lists are translated independently and in order:
opponents28→proto5, players30→proto6, player-squad50→proto7. The same player
may have a distinct squad snapshot; do not collapse these lists by identity
or replace all three with surviving units.

`NativeBattleState` takes the three post-factory lists explicitly and requires
an explicitly empty pending-operation tuple. It does not infer native list
membership, summons/transforms/reserve/deployed flags from current HP or
owner. The helper
serializes a plain offline BattleState, not BattleFinishRequest, statistics,
star override, service diagnostic-record whitelist or transport.

## Ordinary character factory and stat bindings

`build_character_state` implements the understood non-summoned,
non-transformed, non-replaced character path of
**BuildCurrentBattleState(F972A0)**. It takes actual ordered native main player
and opponent controller lists, each side's reinforcement list, and the domain
BattleDataDO's retained OpponentUnitStates. No list is derived by filtering
current HP, current owner or presentation rows.

| Actual source list/metadata | Destination | Deployed | Source |
| --- | --- | --- | --- |
| Main players88, TemporaryOwnership=false | PlayerStates and PlayerSquadUnitStates, same snapshot | true | F975E8–F97652 |
| Main players88, TemporaryOwnership=true | OpponentStates | true | F97657–F97682 |
| Player GetReinforcements(owner0) | PlayerStates only | false | F9783A–F97966 |
| Main opponents90, TemporaryOwnership=false | OpponentStates | true | F97AC8–F97B09 |
| Main opponents90, TemporaryOwnership=true | PlayerStates only | true | F97B0E–F97B39 |
| Opponent GetReinforcements(owner1) | OpponentStates | false | F97C4B–F97D76 |
| Prior BattleDataDO.OpponentUnitStates40 | Append only IDs absent from OpponentStates | preserve snapshot | F97E0C–F97F58 |

The final retained-opponent predicate **F98400–F984D2** compares exact
UnitDO.Id strings; it does not compare unit definitions or runtime dictionary
keys. Current opponent snapshots take precedence, and the prior-list order
is retained for missing IDs. Dead/fled controllers are captured if they are
present in the native list; the factory does not replace them with full HP or
remove them as non-survivors. The original player-squad state shares the same
StateDO snapshot as the corresponding ordinary main player entry.

`FactoryEntry` requires explicit native UnitDO.Id, combat type, unit class,
summoned/transformed/temporary-ownership flags, nullable OriginalUnit ID,
actual shield-controller owner and unscathed lifecycle latch. Summons,
transforms, nonnull OriginalUnit/replacement and non-character combat fail
before any partial factory query. Their additional snapshot/replacement and
swapped/summon lists are not silently omitted as supported operations.

`StateQueries.modified_stat` binds actual battle-controller stat reads;
`StateQueries.unit_do_stat` binds the actual UnitDO IStatCalculator with its
cleared context. Capture queries modified health twice, shield-owner maximum
once/twice according to its native short circuit, then the separate context
maximum. It later reads UnitDO health twice and UnitDO protection twice, the
order used by the final converter, and guards changed calculator values
rather than substitute a single value for differing native reads.

`StateQueries.ability_contexts(entry,kind)` explicitly queries kind='special'
then kind='unique' lists described above. These are native AbilityContext
collections, not a guessed roster skill list or every executable move.

This captures the factory fields actually consumed on the wire. The native
factory also copies active effects/shields, blackboard and calculated/modified
stat snapshots that the converter does not serialize. Their functional combat
work must already have finished. This helper requires explicitly empty
pending operations and stable stat-query callbacks; it is not a shortcut
around unresolved effects, death, stages or condition/statistics callbacks.

## Unscathed lifecycle

`UnscathedLatch` models the actual native boolean independently of current
health/protection:

- `BattleUnitController.Initialize(1C40540)` writes true to unit+1E9 at
  **1C40A47**, after native summoned/transformed/original-unit metadata setup.
- `ApplyAttackDamage(1C49340)` first dispatches its native PRE_DAMAGE condition
  through **1C49486/1C494A0**, then clears1E9 at **1C494B2**, before later
  health/protection validation/application. A genuine zero-damage call still
  clears it. A miss that never enters ApplyAttackDamage does not.
- `get_IsUnscathed(1C3DB90)` copies the byte. Healing/UpdateHealth does not
  restore it, even if HP and protection return to their original maxima.
- Factory.Get captures it at **F9AD67–F9AD6F** after its context shield query,
  before ability-context snapshotting.

Use `UnscathedLatch.initialized()` only at an actual completed native unit
initialization. A continued battle requires `checkpoint(actual_boolean)`.
`attack_damage_started()` must be called at the genuine post-PRE_DAMAGE
checkpoint, not from a desired quest counter or inferred damage amount. The
helper creates no statistics or conditions merely by updating this latch.

## Validation and remaining work

Thirteen ordinary Python final-translation tests cover decimal-versus-float percentage math,
two distinct maximum reads, clamps,1000 deterministic int32 ratio cases,
G7 tie direction and300 independent decimal rounding checks, ceiling,
base/modified maximum distinction, actual flags/cooldowns, all12 native battle
type offsets, signed wire values, ordered lists and pending-work guards.
Protocol fields are checked against original ProtoOutput metadata.

Eleven additional ordinary Python factory tests cover exact list order and
shared squad snapshots, temporary ownership, reserve deployment, dead/fled
retention, exact native ID dedup/prior states, two distinct stat calculators,
shield-owner/zero-maximum reads, special-then-unique context dedup, unscathed
initialization/attack/healing/snapshot timing, unstable calculators and all
unsupported-path preflight guards. These are source-backed model/protocol
regressions, not original executable comparisons or live evidence.

These tests establish implementation behavior and internal protocol
regressions; they do not establish native end-to-end battle replay, original
decimal edge-case parity, live server acceptance or any quest completion.
There was no new executable-memory comparison, process injection, battle
entry, resource use, account RPC or win submission. Root integration still
needs integration of the implemented character factory and its actual
metadata/callbacks, remaining summon/transform/replacement/fleet factories,
lifecycle/counter checkpoints,
authentic whole-battle completion and finish-request construction before any
live result could be considered.
