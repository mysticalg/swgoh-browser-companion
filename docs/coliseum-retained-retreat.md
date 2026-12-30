# Explicit retained-entry retreat

`coliseum.recover-retreat` is a hidden manual activity for one exact `attemptId`.
Normal Smart Complete never invokes this recovery automatically.

It admits a single journal entry in `finishing`, without a finish acknowledgement,
only when the other pending entries belong to the same current account, boss
window and run and already have accepted finish acknowledgements. Native tier
caps must explicitly cover the entire batch. Two unchanged preflight account
reads are required.

The private archived BattleData digest, reconstructed original BattleStart
request digest and proper-combat fingerprint must match the durable journal.
Recovery sends only the existing score-free native retreat payload for that
entry. It never starts a battle or resubmits the original outcome, score or quest
criteria. A durable `recoveryAttempted` flag is saved before dispatch; uncertain
and rejected responses are never retried.

After an accepted retreat, two independent native reads must agree with the
preflight boss, tier, score, attempt counters and crystal balance. Only then are
the acknowledged prefix and cancelled entry released. The original outcome is
reported as unknown. Existing quest counters are not inferred or manufactured.
A verified recovered retreat permits a new battle under the normal free caps;
its original result is never replayed.

Doughpot's recovery succeeded on 20 December 2026: one retained retreat was
accepted, two acknowledged prefix results were reconciled, and no new entry or
crystal spending occurred. A subsequent normal proper-combat attempt saved a
verified 82,230-point result and delivered 225 Mk II Forn Ability Modules.
