# Fresh battle random streams

Build0.41.1's `SendBattleStartRequest` response closure (`1ADB9D0`)
constructs five distinct JavaRandom objects for BattleContext fields160,168,
170,178 and180. The initialization interval `1ADBD10..1ADBEBD` re-reads
BattleDataDO.BattleSeed at18 and sign-extends that int32 for every object.
All five start from the same seed; they do not share subsequent state.
The protocol TargetingSeed is not substituted for BattleSeed in this path.

`BattleRandomStreams.fresh` reproduces this construction. The native-input
adapter connects it only for fresh first-encounter input. Later encounters
need the streams continued from actual execution, rather than seed resets.
Copies of battle transactions retain the BattleRandom alias while isolating
the transaction's mutations. Four regression tests cover independence,
signed protocol seeds, transaction identity and unsupported inputs.

This source inspection was read-only. No native machine code was executed.
Fresh stream construction does not establish complete combat draw order or
live quest progress.
