# Nested PRE_RECEIVE_DAMAGE death attribution

Original ApplyAttackDamage1C49340, build0.41.1 image SHA256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

Native PRE_RECEIVE_DAMAGE53 translates to protocol PRERECEIVEDAMAGE48. Its
directed condition executes at1C49486 when effect tags exist, otherwise1C494A0.
Only afterward does1C494A5 read target.CurrentHP and1C494AB save that value at
stackE0. This is the value later used at1C499DD for the old-positive-HP test.

Consequences for reentrant damage, including early Thermal Detonator triggers:

- Nested pre-receive reactions execute before this outer previous-HP snapshot.
- The outer hit does not return merely because a nested hit left current HP0.
- Only saved previousHP>0 and final currentHP<=0 rewrites killedByC8,
  effectKilledByD0 and DEAD1 at1C499F1..1C499FF.
- There is no additional killedBy or DEAD guard on that original latch branch.
- The following source KILL17 / OnUnitKilled path runs whenever currentHP<=0,
  including when saved previousHP is0 after a nested kill. Thus a nested hit can
  retain death-latch attribution while the outer source still emits its own KILL
  and receives the native corresponding kill bookkeeping.
- PlayDeath requests may repeat; the original unit-FSM IsPlayingDeath guard
  prevents a second start while dying or dead-idle. An engine must preserve that
  request/guard distinction rather than suppressing the KILL event itself.

This is inspection of the actual original branch and callback timing, not a
claim that a particular account's quest has progressed. It does not authorize
synthetic counter values. Native damage calculation, reentry and callback
implementation must supply the actual HP values at these checkpoints.
