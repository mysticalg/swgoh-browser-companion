# Native unit targets for quest upgrades

Named training, star and gear lessons now prefer their exact native
`UNIT_DETAILS` base-ID link. This handles renamed units, duplicate display names
and wording such as "Train the Dark Trooper to Level 28". A malformed,
conflicting, external or instance-ID reference is rejected instead of falling
back to a different unit. Without a native link, only an unambiguous catalogue
name is used; an optional leading "the" is ignored after an exact-name match.

Verified against the shipped challenge metadata:

| Quest | Task | Native unit | Requested level |
| --- | --- | --- | --- |
| Combat_Snowtrooper | Combat_Snowtrooper_1 | DARKTROOPER | 28 |
| Combat_Talia | Combat_Talia_1 | MOFFGIDEONS1 | 20 |
| Combat_Jedi_Healing | Combat_Jedi_Healing_1 | AHSOKATANO | 7 |

The existing upgrade planner remains responsible for owned training materials,
credits, player-level caps and cost/inventory verification. This does not enable
farming or purchases when those settings are disabled. An unowned target still
needs its real shards, unlock recipe and affordable costs.

Twelve focused upgrade-condition checks pass, including those actual native
records, duplicate names, conflicting links and the article fallback. Upgrade
priority and ship-training checks remain green. These establish planning and
regression behavior, not a new live training-counter increase.
