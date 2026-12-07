# Native stat-modifier pool changes

Build0.41.1, static original GameAssembly inspection plus ordinary Python
tests. No native-code execution, account action or live counter evidence.

`journey_pool_modifiers.py` implements the ordinary health/permanent-shield
requested-delta path. The real runtime ApplyHeal/UpdateHealth callbacks must
perform actual clamps, conditions, blackboard changes and state updates. A
zero requested heal still crosses ApplyHeal; it is not an elided no-op.

`AddPersistentEffect1AE8BF0` snapshots owner.GetCurrentHealthPercent at1AE8DD9
before tracker mutation. It snapshots native MAX_SHIELD25 at1AE8E10 and
MaxBonusShield1D7BF40 at1AE8E27, then stores their integer total at1AE9084–908C.
It modifies tracker membership, processes all instance-tag/first-tag callbacks
at1AE9C53/1AE9C85, then calls ResolveModifiedHealth1AEF380 at1AE9D11 followed
by ResolveModifiedShield1AEF600 at1AE9D24. Removal uses the same two handlers
at1AEEEC7/1AEEEDD. This is not an extra initialization FSM health refill.

ResolveModifiedHealth admits MODIFY_STAT native4 with stat MAX_HEALTH1 or
MASTERY61 whose actual HP contribution is nonzero. It reads new current HP
percentage at1AEF46B, then a genuine upper HP effect limit using truncated
new max health. If a limit exists, it divides that limit by a separately
queried/truncated max health; otherwise the ratio is constant1. It computes
float32((oldPercent-currentPercent)/100), clamps to [0,limitRatio], multiplies
by another separately queried/truncated max health and rounds DOUBLE(float32)
with C9A0 (`System.Math.Round`, nearest/even). This is not Floor. It calls
ApplyHeal1C4A300 at1AEF5D0 with actual effect-source owner/effect/move type and
requested health; shield0, UI/VFX/trackHealingStat/resolveHealTriggers false.
The ordinary generic ApplyHeal implementation retains its own raw-HP/dead
target checks and zero-amount bookkeeping. Decreasing max HP requests zero
healing; the subsequent real update still clamps current HP to the new pool.

ResolveModifiedShield admits native MODIFY_STAT4 with MAX_SHIELD25 (protocol
stat28) or nonzero shield contribution from MASTERY61. Its requested shield
delta is `(trunc(newMaxPermanent)+newMaxBonus)-oldTotalMax` at1AEF730–733,
then UpdateHealth(hpDelta0,shieldDelta) at1AEF736. The 1D7BF40 getter is
**MaxBonusShield**, not CurrentPermanentShield; current protection is not
added to this delta. Bonus-shield routing and optional visual loss messaging
belong to the actual UpdateHealth callback.

The helper explicitly guards mastery until the real contribution/override
queries are connected. Its query callbacks preserve source ordering and read
current values after tag reactions. Health/protection snapshots do not clear
native death latches or invent missing encounter mechanics. Six focused tests
cover actual percentage preservation, nearest/even ties, upper limits, max
decrease, post-tag reaction reads, zero-heal dispatch, shield-total arithmetic
and unsupported mastery.
