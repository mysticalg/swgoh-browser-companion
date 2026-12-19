# Event entry rejection handling

Smart Complete and quest passes share a rejection cache within each account's
current job. An explicit code 9 rejection from BattleStart sends no finish
submission and does not trigger an immediate full account refresh. Later event
passes skip that unchanged entry. A changed roster, level, event instance,
mission rating or attempt counter permits a new attempt; a new job also resets
the cache. Authentication failures and uncertain finish outcomes keep their
existing handling.

An event scan with no confirmed completion or partial progress no longer invokes
the separate free-rewards sweep. Smart Complete's own reward stages continue
to claim available gifts and quest rewards. This prevents repeated rejected
challenges from triggering unrelated Bronzium/free-shop work on every quest pass.

Constructed tests exercise an actual BattleStart exception through the battle
helper, prove no BattleFinish or post-rejection snapshot is sent, verify later
passes skip the unchanged entry, and permit changed-level/new-job retries.
Marquee repeat and event reward pickup checks remain covered separately.
