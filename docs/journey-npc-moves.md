# Native ordinary PvE opponent move policy

`helper/journey_npc_moves.py` implements the statically verified ordinary
character AI envelope and the actual twenty-node default provider graph. It
does not execute abilities or submit results. Integration needs actual current
constants, functional availability queries and native targeting-rule execution
for every path that uses them; unsupported inputs remain guarded.

Original build0.41.1, public data version
`0.41.1:e3_sd4ruRxmH3SwIiNsItA`. Evidence is static original GameAssembly
disassembly and addressed C#/protocol metadata. No executable-memory/native
code execution, process access, account calls or resource use occurred.

## Authentic basic-only path usable first

`AbilityDecisionTreeProvider.Get(104E2C0)` constructs the game's default tree.
It explicitly writes ShouldEvaluateBasicAbility=false at **104FA1F**, using
R14=0 established at **104E3CA**. Public AI entry **17184A0–171854D** checks
eligible special count first. If no eligible special exists and that flag is
false, it goes directly to GetDefaultAIResult without visiting a decision node.

`basic_only_provider_tree(version)` exposes exactly this verified flag, with
root=None. With no eligible specials the engine uses its real primary context,
actual enemy options and genuine base/preferred target rules, consuming no
node-chance draws. Any eligible special enters root evaluation and guards the
missing graph; no dummy graph or substituted basic policy is supplied.

If a force-ability list has excluded the primary context, PrimaryAbility may
be null. Native GetDefaultAIResult returns an actual null-ability/empty-target
result in that case. The helper preserves it. A caller still needs genuine
PerformMove eligibility/failure handling rather than declare success.

## Eligibility and native context construction

`CanPerformMove(1C46E60)` and `CanPerformAdditionalActions(1C46D50)` first
require raw HP>0, no active native PARALYSIS type0, not fled and current
actionsPerformed<maxActions. Basic move0 returns that result. Special move1
also requires:

- A real special AbilityContext from the original ordered limit-break list.
- AbilityContext.IsAbilityReady, HasBeenGranted=true.
- No native CURSE type1, unless AbilityDO.IsUltimateAbility is true.
- No active persistent effect with AbilityContext.GetBlockingEffectID.

The source's player-only BASIC_ONLY auto-mode gate is bypassed for native
opponent owner1. This helper's eligibility is scoped to that opponent path.
Paralysis, curse, granted and blocking-effect inputs must be actual runtime
queries/state, not absence guesses for unknown effects.

`AbilityContext.IsAbilityReady(1717130)` checks the **first**
AbilityDefinition.UltimateChargeRequired entry against owner's float32 charge
when that list is nonempty, ignoring cooldown in that branch. Otherwise its
decimal comparison is cooldown<=0. A negative native cooldown is ready.

`PerformAISuggestedMove(1C471D0)` runs forced-ability refresh **1C53210** first,
then traverses original special contexts and keeps CanPerformMove-eligible
entries whose definition IDs are included when the refreshed force list is
nonempty (**1C47380–1C47459**). PrimaryAbility is null when a nonempty force
list excludes its definition ID (**1C4745E–1C47588**). A nonempty force list
also overrides context.Chance to100 (**1C47590–1C475CF**).

`build_context` requires explicit completed refresh and actual force IDs. It
retains both eligible and original special lists. Move index is found in the
**original** special list, not the compact eligible subset
(**1C47753–1C47797**). It never invents cooldown0 or eligibility for a missing
ability.

## Exact owner selection RNG order

The AI uses owner-specific **PlayerAbilitySelectionRandom context168** or
**OpponentAbilitySelectionRandom context170**. These are separate from battle
RNG160 and target-controller RNG178/180. The helper accepts an already-correct
JavaRandom stream/checkpoint and does not reinitialize it from a guessed seed.

For each visited node, **17188C4–17189A7**:

1. Always consume `nextInt(100)` for context.Chance.
2. Only if context.Chance>roll consume another `nextInt(100)`.
3. The native passedChance flag is float32(secondRoll)>=node.Chance.
   This direction is deliberate; node.Chance0 permits evaluation, while100
   prevents it for a0..99 draw. It is not an intuitive chance-to-succeed
   interpretation.
4. Base decision module **171A630** skips all evaluation and Negate when that
   flag is false. With true it obtains native target candidates, evaluates the
   module, applies Negate, and clears resulting targets on final false.

Each actual nonempty, found targeting-rule evaluation consumes another
**owner-ability `next(32)`** as its BattleTargetingContext seed
(**1719A93–1719ABE**) before the native evaluator1C34150. Empty rule ID or an
unknown rule lookup returns without this draw (**17199AB–17199EB**).
`Hooks.rule_exists` performs actual data lookup; `Hooks.evaluate_rule` receives
that authentic signed seed and must execute a supported native rule. Missing
rule implementations must raise; this is not an external desired-target tape.

After AI returns, PerformAISuggestedMove calls the target controller's
CalculateAndSetCurrentTarget (**1C4761D–1C4763C**), with its separate target
stream. Then, if AllyTargets is nonempty, it consumes owner-ability
`nextInt(allyCount)` (**1C476E9–1C47727**) even when count1, and only afterwards
calls PerformMove. `select_move_targets` preserves this order through a
required genuine target-controller callback. Its output is an offline move
plan, not execution or quest progress.

## Decision processing implemented

The engine traverses actual `Node`/`Result` metadata. On successful condition,
it processes SuccessResult and tries FailureResult only if that produced no
usable result; on failure it processes FailureResult with no fallback
(**1718A1A–1718AB2**). A Result can select real primary, recurse to NextNode or
filter candidate contexts by actual ability descriptive tag.

`ProcessResult(1718B20)` considers matching eligible specials in native order,
then appends matching primary. Each tagged candidate must produce nonempty
enemy targets; otherwise the source tries the next matching context. This
ordered source policy is implemented; it is not an arbitrary first-special
fallback. Only after finding such a candidate does it resolve ally targets.

Supported built-in condition modules:

- SINGLE_HEALTH type0: native current HP percentage query1C3D990, threshold
  GREATER0/LESS2. EQUAL1 requires the actual approximate comparator callback
  (source171BC20→CB0ED0), otherwise guarded.
- NUMBER_OF_ENEMIES_ALIVE type4: counts context.Enemies with raw HP>0,
  HasFled=false and UnitDefinition.UnitClass!=1 (commander), then applies
  native integer GREATER0/EQUAL1/LESS2 (**171AD70**).

Native candidate selectors implemented are SELF0, living non-fled ALLY1
(predicate171ACC0), context.EnemyTargetOptions for ENEMY2, and DEAD_ALLY3,
including the native remove-self behavior. DEAD_ALLY collects the cell index
of every summoned, nontransformed ally, including dead/fled summons, then
returns raw-HP<=0 allies whose cell index is absent (171A92D–171AADE,
predicate171ACF0). No fled filter applies to the dead candidates. If every
ally has positive raw HP, the result is provably empty without requiring
unused immutable summon-cell metadata. Otherwise that metadata is mandatory.

Supported modules are health threshold0, median health1, number of targets2,
persistent-effect tag3, enemy alive count4, reinforcement availability5 and
summon availability8. Median health171A290 sorts the actual targets by native
HP percentage; the supported <=16-target source sort and float32 even median
are preserved. Persistent module171B190 ignores ParamModifier and queries
positive **live** tag counts through Unit.IsEffectActive1C4EC00. A category
name or an ability's descriptive tag is not evidence that a live effect is
active. Reinforce171B2E0 and summon171B3F0 require functional availability
hooks, so missing support never silently becomes false. Other modules guard.
Failed operations require caller rollback of the stream/state.

## Base and preferred targets

`GetEnemyTargets(1719B20)` uses all passed decision targets or the first with
the lowest native **absolute clamped HP**; equal HP retains first. Preferred
enemy rules evaluate against the full context.EnemyTargetOptions, which can
differ from the decision module's filtered target list. First preferred rule
with nonempty output wins; no match with RequireEnemyPreferredTargets=true
rejects that candidate, otherwise the normal targets remain.

`GetAllyTargets(1719300)` evaluates the actual base ally rule first. Empty
output with RequireAllyTargets=true stays empty. The whole-ally-list fallback
occurs only when the base rule ID itself is empty, not for an unknown/nonempty
failed rule. Preferred ally rules then evaluate in source order against that
base result; first nonempty output wins, otherwise base targets remain. The
actual context ally list may include dead/fled units here; effect targeting is
a separate stage and must apply its genuine predicates.

## Data retrieval and remaining scope

The normal PvE opponent node chance no longer requires live capture:
GameConstants constructor **125DA7D** writes OpponentPveAbilityAINodeChance
15AC=0x46 (**70**); **125DA87** writes Coliseum15B0=100. Opponent getter
**1D7A9D0** chooses100 only for ReduceColiseumRandom with the actual Coliseum
module, otherwise70. The version-bound helper exposes this exact mapping.

Public GetAbilityAIResult reads GameDataDomainController.AbilityDecisionTreeDO
218 directly. Although per-owner BattleData tree-ID methods exist at1718590,
that public path does not use them. `SetAbilityDecisionTrees(1CC5E60)` populates
the separate map1F8. `default_provider_tree` reconstructs the actual
**AbilityDecisionTreeProvider.Get104E2C0** graph in this source order:

| Order | Ability tag | Native condition |
|---|---|---|
| 1–2 | ultimate_priority, priority | SELF count>0 |
| 3 | reinforce | actual reinforcement availability |
| 4 | revive | DEAD_ALLY count>0 |
| 5 | summon | actual summon availability |
| 6–7 | team_heal | ALLY HP<30; ALLY median HP<70 |
| 8–9 | team_heal_excluding_self | same, excluding SELF |
| 10 | self_heal | SELF HP<50 |
| 11 | kill | ENEMY HP<10, lowest absolute HP result |
| 12 | target_lock | active target_lock, lowest absolute HP result |
| 13–14 | ally_dispel, self_dispel | active clearable_debuff |
| 15 | aoe | living, nonfled, noncommander enemy count>1 |
| 16 | enemy_dispel | active clearable_buff |
| 17 | kill | ENEMY HP>50, lowest absolute HP result |
| 18 | damage | ENEMY count>0 |
| 19 | taunt | ALLY count>1 |
| 20 | default_special | SELF count>0 |

Every node has Chance0 and Negate=false. Failure continues to the next node;
the final failure selects the real primary ability. The code preserves each
node allocation RVA in DEFAULT_PROVIDER_ROWS. Values above are the original
constructor defaults, statically assigned at125B499–125B50F; callers must
provide actual post-override constants or independently establish that those
defaults apply. In particular, no unverified ReinforceChance or Coliseum
branch is invented in this provider graph. Actual preferred target rules
may replace condition targets; a SELF count result is not rewritten to an
arbitrary enemy pool by the helper.

Existing `work/analysis/stat-reference/gameData.json` contains only
modSetData/crTables/gpTables/gearData/relicData/unitData, so it cannot supply
the default AI graph. `helper/ability-catalogue.json.gz` already has the
matching6922 ability definitions, including598 AI-param rows, descriptive tags
and base ally rules. The default-tree structure and original constants are
now source-backed. Runtime availability queries, post-override constants and
targeting-rule catalogue/execution remain required. No user sign-in or
account spending is needed for that static source/data work.

Nineteen ordinary Python regressions pass, covering eligibility, charge versus
cooldown, force filters, authentic basic-only fast path and its special guard,
chance/seed draw order, tagged candidate filtering, source target rules,
original special index, ally draw count1, health/enemy-count conditions and
unsupported-path refusal, the exact twenty-node graph/fallback, forty chance
draws for a full chance100 traversal, median health and dead-summon exclusion.
They establish model behavior, not original native
execution parity, end-to-end whole-battle replay or live quest advancement.


## Retained native inputs to opponent selection

select_runtime_move can now read its primary/special snapshots from the actual
from_native_inputs runtime when no explicit pair is supplied. It requires the
verified constructor order for that controller, exactly one constructed primary,
matching current special/unique membership, original unlock/context provenance,
explicit grant flags and actual integer cooldown counters. It never uses ability
dictionary enumeration as the special move order. Snapshot identities identify
local constructed contexts; they are not reported as captured native pointers.

Ultimate-bearing abilities still require explicit current-charge capture. The
retained path cannot invent charge zero for them. Missing/changed order, missing
cooldowns or unknown grant flags fail before any selection RNG draw. Explicit
primary/special captures remain available together; mixed partial inputs fail.
The caller still supplies the real ready/action checkpoint and target callbacks.
The default adapter continues to use the verified basic-only provider path;
eligible specials need the actual full tree and post-override constants.

An integrated decoded-input fixture (owned Zam, native Revan Rancor definition)
now initializes integer controller pools, applies the native ready-state action
budget, selects Rancor's actual primary and the actual player target, and leaves
the battle RNG untouched while consuming opponent selection streams. Previously
integer-valued float pools failed native int32 eligibility despite having the
right numeric value. The input boundary now accepts only exact finite signed
int32 values, converts their representation to int, and rejects fractional or
out-of-range pools rather than silently truncating them.

Validation: 104 focused input, NPC, grant, final-state/retreat and reload checks
passed. This is an offline input-to-move-selection integration, not full combat,
a live native-client execution comparison or a saved quest-counter advance.
No account entry, finish or spending was sent for this increment.


## Selected opponent move execution

CombatRuntime.execute_seeded_native_opponent_move now connects the existing
native AI/target selector to execute_seeded_native_opening_move. It requires the
actual opponent current actor, turn owner and opening latch; an explicit current
enemy-target checkpoint; and all existing source-backed opening/effect/finish
configuration. It accepts either the retained constructed input contexts or a
complete explicit primary/special capture. It never synthesizes a battle result.

Selection and execution run on one copied runtime. Current-target writes, all
five RNG stream states/call counts, ability effects, counters, statistics and
finish callbacks commit only if the whole opening succeeds. The trace records
the selected ability, move type/original special index, enemy/ally and AI trace.
The last target observation is diagnostic, not a substitute for the required
fresh current-target checkpoint on a later move. Distinct ally-target execution
remains guarded. Unsupported AI/target paths propagate as UnsupportedCombat.

The existing ordinary PvE Zaalbar basic graph was selected for an opponent,
actually reduced player HP, and left native State35 pending. A second test
queued a genuine player counter without applying it early; executing State35
then damaged the opponent and advanced to State38. A late finish failure
preserved the original unit state, target observation, trace, action counters,
criteria and RNG states/call counts. Wrong owner/checkpoint/target and absent
constructed-context provenance cannot start a move.

Validation: 76 focused NPC/input/opening/finish/retreat/reload checks passed;
the four new execution checks passed again after final target-observation cleanup.
These are source-backed offline component integrations using real ability graphs,
not a complete captured-account encounter, native-client comparison, live quest
counter increase or account result submission. No account resources were spent.
Full encounter readiness remains false pending opening passives, unsupported AI
rules/configuration, remaining FSM/lifecycle stages and the live transport adapter.

## Full provider connected to special execution

The runtime adapter accepts `provider_constants` containing the actual complete
post-override default-provider configuration. It builds the original twenty-node
tree using those values. An explicitly supplied tree is an alternative; combining
both is rejected. Omitted constants/tree retain the original basic-only guard,
not invented constructor settings for a live account.

The full tree now queries applied persistent descriptive tags through the actual
runtime controller/effect list. Base affiliation/category tags and bare base_tags
do not count as active effects. Changed controller identities, unknown definitions
or mismatched applied tags remain guarded. This follows the native persistent
node's positive live-tag-count query, independently of its modifier field.

`AvailabilityQueries` binds functional reinforcement and summon controller queries
through selection, opening execution and the shared dispatcher. Each receives the
same copied runtime, actual owner and current native AI context. These are local
controller queries, not account calls. Missing callbacks and unknown/non-boolean
results are not treated as false. A node queries them only when its genuine chance
and traversal reach it; an earlier priority result does not invent later queries.

Eight focused offline checks cover a real Luminara special chosen by the full
tree, actual damage and cooldown start, a real Zam priority special, shared-update
execution, current applied-tag query calls, missing/unknown availability, invalid
configuration and late-failure rollback of effects, callbacks and RNG. Opponent
effects do not increment player quest counters. Controlled availability hooks in
these fixtures explicitly return false; they are not proof that live native
reinforcement/summon capture is connected or that every availability path is
implemented. Native preferred-target execution and unknown profiles remain guarded.

This is another connected engine component, not a completed captured-account
encounter. Full encounter readiness and transport remain disabled; no live quest
counter increase or account resource spending is established by these checks.

## Retained null-summon availability

Fresh input construction now records whether each actual selected-rank context
has a proven null cached summon effect, along with the graph tier that was
checked. The proof is computed once at construction, not by rescanning the
whole catalogue or refreshing the account on every AI node.

Original AbilityContext constructor17179DC..1717A10 selects the current-rank
references, calls HasSummonEffect1717AF0 and stores its result at48 and owner
side at50. The finder tests the definition's nonempty SummonId atA8, not its
effect type or its inline summon-effect list. It then recursively traverses
child references atE0. The ordinary proof follows this finite reference graph;
missing definitions/fields, cycles, inline/replacement data and search bounds
leave the result unknown. A nonempty SummonId is never interpreted as an
available free slot or automatic success.

Native GetSummonEffect1717AE0 merely returns those cached fields. The original
summon-availability node171B485..171B5EE visits current primary and eligible
special contexts. If all their cached summon fields are null, it returns false
without a summon-marker query. The adapter can now derive exactly that branch
from retained validated constructor/order/unlock data. Changed graph rank,
unknown provenance and summon-bearing contexts still require the actual
summon-controller query. Explicit functional queries remain available.

Five focused checks cover real decoded Zam input metadata, all RNG streams
remaining unchanged by the null query, actual Brood Alpha summon presence,
missing/cyclic/inline guards, stale rank/provenance and a full opponent special
selected/executed without an external summon hook. The last fixture supplies a
controlled reinforcement query; reinforcement availability has not been inferred
from character ownership or empty Python lists. Other live configuration,
mechanics, records and transport requirements remain. Full encounter readiness
is false, no account resources were spent and no new live counter is proven.

## Retained empty reinforcement pools

The actual CanReinforce methods are13F3BF0 (headless) and13F04F0 (rendered),
lengthF2 in original build0.41.1. The headless method reads its owner dictionary
at30, returns false for a missing/null/empty owner list at13F3C92..13F3C9B, and
only then calls GetMarkerToReinforce13F52B0. A nonempty list is not itself proof
of an available deployment marker.

AssignSquad's role4 internal branch (protocol reinforcement5) separates reserves
from main controllers. At1D7F1DE it calls IBattleReinforcementController interface
slot11 SetReinforcements with the complete owner list. The addressed metadata
confirms slot8 CanReinforce and slot11 SetReinforcements; display order in the
flattened C# property declarations is not interface slot order.

from_native_inputs now retains those complete initial per-side reserve lists,
unit side/role membership and fresh encounter identity. The NPC adapter derives
false only for a proven empty owner pool with unchanged complete membership,
first-encounter provenance and no resumed units. Missing/changed pools, new
units, changed roles, resumed inputs and later encounter identity do not default
to empty. A nonempty pool still requires the current native marker/controller
query. The other side's reserves do not make this side's pool nonempty.

Four focused checks cover decoded empty inputs with unchanged RNG/state, actual
protocol role5 reserve exclusion from main targeting, nonempty-pool refusal,
stale/resumed/wave guards and a full original opponent special selected and
executed using both retained absence proofs with no external availability hooks.
The execution fixture is controlled offline; actual post-override AI constants,
remaining native mechanics, record capture and transport still need their real
inputs. No live quest completion or account spending is established.

Static source observations are retained locally in reinforcement-can-headless,
reinforcement-can-live and reinforcement-availability-addresses analysis files.
These are disassembly/metadata checks, not an original native full-encounter
execution comparison. Full encounter readiness remains false.

The [preferred target-rule adapter](journey-target-rules.md) now handles the
shipped lowest/highest survivability selectors from actual current pools,
including shields, ties, exclusions and the genuine rule-seed boundary. Other
selectors and missing metadata remain guarded; no new live clear is claimed.
