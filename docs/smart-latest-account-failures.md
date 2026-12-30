# Smart Complete account failure repairs

The failing live batch contained 22 stage failures across eleven accounts:
seven unqualified Coliseum boss failures, three Overcharge admission failures,
eleven Territory Battle deployment rejections and one Galactic War rejection.
Ten accounts had completed their dailies; Winkle's Galactic War daily remained.

Smart can now use the existing labelled native client-reported participation
route for a boss outside the local proper-combat implementation. A pure current
Era, squad, mission, window and free-cap plan must exist first. The fallback is
allowed only before any entry, upgrade, spending or uncertain result. Proper
combat support is never claimed for that boss.

An accepted participation submission can admit later Overcharge work within the
same snapshot owner when its durable state is `submitted` and its native
leaderboard receipt is positive and verified. Unknown, failed, other-owner or
unfinished entries remain blocked. Final independent account verification still
confirms the battle and all Overcharge assignments.

Galactic War and Territory Battle deployment now use `events.legacy_entry`, the
same current-Era roster exclusion already used by standard campaign activities.
Active Era characters remain in the account and its Era modes. Their presence
in native inventory alone does not admit them into legacy activities. Boosted
legacy units are preserved; unit levels are never reduced or rewritten.

Territory deployment also intersects map and zone alignment restrictions. The
five parent map restrictions are copied from native GameDataResponse field 36,
TerritoryBattleDefinition.force_alignment field 26, by
`tools/build_territory_map_alignments.py`. Mixed maps retain their per-zone
restrictions. Native event unlock state and guild orders are respected. The
requested territory map must occur exactly once in an accepted response before
any local projection is published.

Focused validation: 278 checks passed across these routes, final snapshots,
combat admission, history recovery and duplicate-prevention journals. Live
validation uses zero crystals and independently saved account state.
