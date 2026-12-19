# Seeded character ability and trigger continuation

The runtime now connects the previously separate native character phases in
`execute_seeded_character_ability`: start conditions and special cooldown,
one next(32) selection draw per top-level effect, native ally/enemy target
construction, ordered evasion callbacks and cached decisions, then chance,
post-chance priority sort, resistance, damage/variance and end conditions.
Zam's original special and basic execute without supplied success outcomes
in controlled tests. This is not a complete battle or a server quest clear.

The configuration requires actual native module-side pools and main-controller
order, verified character combat types, matching constants, the battle-mode
chance setting and an explicitly closed counter window. It starts from a
known internal48-bit RNG state at the admitted move boundary; it does not
pretend a battle-start seed is already that state. Open counter phases,
reinforcements, selected-ally/dual targets, immunity, fleeing/removal states
and unsupported graph operations remain guarded. Turn/AI selection is separate.

Two source orders are deliberately different: evasion walks the enemy-first
typed recombination, while effect execution starts from the ally-first affected
union and re-evaluates current predicates after excluding that apply type's
cached evaders. See [target construction](journey-ability-targets.md).

## Connected ability and counter phases

`execute_seeded_native_attack_phase` now connects the native move prepass to
the deferred counter phase with real RNG draws. Rating0 consumes nextInt100;
a successful one-target counter consumes nextInt1. Counter basics use their
own selection/evasion/effect prepasses and cannot create counter chains after
the window closes. This is admitted nonlethal phase execution with explicit
move/target choices; deferred lethal phase scheduling and the full automatic
controller remain separate.

Native attacker registration is owned by the runtime: allied-result targets
precede enemy targets, and only enemy-result targets register an attacker.
Registration precedes evasion. Pre-effect38/39 follows ability statistics and
cached evasion rolls, with untagged actor38 and tagged, actor-associated target39.
Cached DODGED30/WASDODGED31 notifications then use the existing per-type evading
sets without rolling again; repeated targets in distinct apply types remain
separate notifications. The evading player's successful-evasion counter updates
after each pair.

After root effects, target41 precedes attacker removal/death requests, actor40
and AttackFinished11/12/10. These are protocol identifiers; native enums have
different values. All102 protocol enum entries were checked against the actual
native translation routine; no universal offset is assumed. See
[pre-effects](journey-pre-effect-order.md), [finish order](journey-ability-finish-order.md)
and [attacker lifetime](journey-attack-registrations.md).

The current integration does not manufacture an account outcome or fill a
quest target. Full battle readiness and full battle draw-order verification
remain false.

## Triggered effects

`replay_seeded_lifecycle_checkpoint` can execute an explicit admitted boundary
such as STARTOFTURN against the same committed RNG stream. Each triggered
persistent record gets a fresh result context; its child references share that
context. Each child creates a new TRIGGERED_EFFECT module and consumes next(32),
even when its eventual target list is empty. It then enters normal filtering,
chance and application directly, with no ability evasion pass. Character child
candidates follow player-main then opponent-main order. Explicit child stacking
lines win; otherwise the parent's line propagates.

The affected holder is the child owner. Original applier/Creator is separate
and does not automatically replace damage source or stat attacker. The previous
blanket source=persistent.source behavior was incorrect and is removed. Explicit
source/stat override flags remain unsupported, rather than being guessed.
Zam's unflagged detonator therefore uses the holder for source/stat routing.
See [trigger evidence](journey-triggered-effects.md).

Multiple shared trigger-group completion, triggered selected-target state and
lethal death continuation remain guarded. Unsupported operations roll back RNG,
unit/cooldown/action/counter state and trace together. No win is submitted.

## Damage reactions and context

Damage captures source/percentage arithmetic after PRE_DAMAGE and before the
critical roll. CRIT8 then fires before critical-damage multiplier queries.
After HP application, source RECENT_DAMAGE_VALUE is set before DEAL_DAMAGE58.
RECEIVE_CRIT9 follows the damage/death callback branch, then the victim's recent
damage value is set before RECEIVE_DAMAGE13. The value is requested integer
HP plus protection damage, not clamped actual HP loss. The key is proven from
the original constructor/metadata; see [literal evidence](journey-blackboard-literals.md).

Variance follows the original approximately-zero/positive-damage gates and
consumes nextInt(1) even when a nonzero variance coefficient produces integer
spread0. The damage result context contains final floating damage, including
protection absorption, rather than only actual HP loss.

## Evidence and outstanding scope

Integrated fixtures cover Zam special selection/evasion/effect draw order,
missed application, second-turn child detonation, original basic early
detonation plus turn-meter recovery, multiple targets, disabled chance,
variance bound1, rollback and guarded lethal/counter/removal paths.
Original RollTargetEvasion phase/cache execution matched20,000 controlled
cases and51,428 ordered draws; scalar evasion previously matched6,000 cases.
Other leaf/native sort verifiers retain their own stated scopes.

These comparisons do not execute the complete original ability/battle against
the account. Full opening sets, automatic turn/AI/counter/death/stage execution,
remaining graph operations, battle-record serialization and live quest-counter
advancement are still required. `full_encounter_ready` and complete battle draw
order verification remain false; Thermal Detonator quest automation stays blocked.
No battle entry, upgrade, purchase, resource spending or synthetic result was
performed for this continuation.
