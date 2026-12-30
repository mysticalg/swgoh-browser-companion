# Fleet campaign three-star progression

Both Campaign three-star clears and Smart Complete now include C01SP Fleet
missions. The old Fleet-energy skip in the shared campaign runner is removed.
The Ships step can also clear Fleet nodes with Campaigns deselected, using held
Fleet energy and zero refill allowance, before its existing blueprint farming.

Squads use the existing native Fleet selector: an owned capital ship, eligible
pilots and starters, and reinforcement slots unlocked by capital-ship rarity.
Saved parent locks, player level 60, entry requirements, attempts, energy and
the shared battle/crystal limits still apply. No game-side lock is overwritten.

Each Fleet clear is followed by a fresh account read. Only saved rating 7 is
reported as three stars; the newly unlocked frontier can then run in the same
pass. Smart Complete has a narrowly checked Fleet checkpoint for this purpose,
identified separately as fleetFrontierSnapshots in its total remoteSnapshots.
Other routines retain their normal initial/final snapshot policy. Final daily,
Coliseum and multi-account checks account for those explicit extra reads.

The existing campaign path submits a client-reported outcome. This update
does not implement or claim native ship combat simulation. Result rows label
that evidence explicitly. Server-saved stars establish account progression.

Unknown entry/finish outcomes and unsaved stars pause Fleet clearing on the
same Session. A later fresh saved three-star result can resolve that pause;
an elapsed timer, new run or refill cannot. Fleet farming is skipped after a
failed Fleet-clear stage. A known rejected entry is not retried in that pass.

Eight dedicated offline tests cover sequential frontiers, capital/starters/
reinforcement payloads, Ships without Campaigns, missing campaign pushes,
rejected finishes, unsaved stars, locked parents, missing pilots, low level,
energy exhaustion, limits and resolution by fresh saved stars. These tests use
independent native-shaped server fixtures and never access a live account.
