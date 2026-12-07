# Ability post-effects and move-finished order

Build0.41.1 original GameAssembly SHA256:
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.
This is source call-chain evidence for the immediate ability path, not a live
battle run or proof that every callback's functional body is implemented.

The confirmed order for PerformMove using ApplyAbilityImmediately is:

1. For every actor.CurrentTargets268 entry in native list order, emit target
   RECEIVE_POST_EFFECT_EVAL(protocol41/native42), remove this actor from the
   target's attacker list, and invoke PlayDeath if target HP<=0 and that
   attacker list is now empty.
2. Emit actor POST_EFFECT_EVAL(protocol40/native41).
3. Dispose the ApplyEffects module enumerator and invoke its supplied
   completion delegate.
4. The immediate-path completion closure performs its pool operation, then
   invokes onEffectsApplied. PerformMove supplied its b__2 closure here,
   which immediately calls AttackFinished.
5. AttackFinished emits ATTACK(protocol11/native9) for
   moveType0, or LIMITBREAK(protocol12/native10) for moveType1,
   followed by PERFORMMOVE(protocol10/native8). These are the actual enum names;
   the callback position supplies their move-finished meaning here.
6. AttackFinished clears WillApplyEffects and invokes the unit's
   OnAbilityFinished48 subscribers.
7. The immediate-path closure then invokes its separate onFinish delegate:
   PerformMove.b__0 sets moveState250=2, calls module.OnLimitBreakFinished
   for a special move, and continues ProcessCurrentMove1C48840.

Target post-effect/death work and actor POST_EFFECT therefore precede the
basic/special and generic ability-finished conditions. This order follows
actual supplied delegates; it is not inferred from event names.

## Original call sites and bindings

| Boundary | Original evidence |
|---|---|
| PerformMove registers onFinish | 1C486CE references MethodDef60002787, b__0 at1D7A260. |
| PerformMove registers onVFXSetup | 1C48725 references60002789, b__1 at1D7A2F0. |
| PerformMove registers onEffectsApplied | 1C48749 references6000278B, b__2 at1D7A3F0. |
| ActivateAbility invocation | 1C487A5 passes RDX=b__0, R8=b__1, R9=b__2. |
| Immediate branch | ActivateAbility18D1A93..18D1AB7 forwards all three callbacks to ApplyAbilityImmediately18D1AD0. |
| Immediate completion delegate | 18D1B6C references6000D1AB, closure18D4BA0; ApplyEffects called at18D1BD6. |
| ApplyEffects completion delegate | 18D2043/18D255B reference6000D1B3, closure18D4D00. |
| Each target post-effect | 18D4EB2/18D4EED, plain or descriptive-tag-directed dispatch. |
| Attacker removal/death | 18D4F4F removes actor; 18D4F54..18D4FC7 checks HP/list then calls target FSM PlayDeath slot7. |
| Actor post-effect | 18D509F/18D50CC, native event41. |
| Module enumerator/completion | 18D50E3 disposes; 18D50F9 invokes completion delegate. |
| Immediate closure ordering | 18D4BEF pool operation; onEffectsApplied18D4C05; onFinish tailcall18D4C1E. |
| AttackFinished invocation | PerformMove.b__2 at1D7A40E tailcalls1C491E0 with captured moveType/index. |
| Finish event ordering | 1C49281..1C492B9 basic/special; 1C492BE..1C492DD generic. |
| Unit finished subscribers | 1C492E2..1C49306 clears WillApplyEffects; 1C49320 invokes OnAbilityFinished. |

The source tags on the post-effect and finish conditions come from the
ability's definition DescriptiveTags; target dispatch associates the actor.
Target PlayDeath can synchronously run source-supported callbacks before
actor POST_EFFECT, or queue an actual animation path. Its invocation does not
mean every death has already finished. Preserve that distinction and the
actual callback/queue behavior.

Private disassembly evidence is retained in work/analysis under
ability-order-activate, ability-order-immediate, ability-order-immediate-finish,
ability-order-effects-finish, ability-order-PerformMove and
ability-order-performmove-finish0/1/2. No account actions were used.
