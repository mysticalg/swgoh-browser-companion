# Solo event first clears in Smart Complete

Every standard Smart Complete includes Events for each selected alt, including
older saved settings that omit Events. This also applies to newly added alts.
The activity is shown checked and automatic in the UI. Internal maintenance
calls can explicitly disable the automatic addition with `eventsRoutine:false`;
an explicitly selected Events step still runs.

Smart Complete admits Capital Ship Upgrades
(`SHIP_EVENTS:FLEET`), standard ship events (`EVENTS:SHIP`), and scheduled events
whose repeatability and entry metadata match the pinned event catalogue. This
includes Training Droid Smuggling and the classic Fleet Mastery events.
Catalogued free Legendary, Progression and Hero's Journey tiers also use this
route, with their exact native activation and claimed prerequisite gates.
Standard event squad planning also excludes the active Era roster, as required
for legacy battles. Explicit Era-exclusive events retain their native owned and
loaned unit rules. Shortfall counts use all squad filters together.

Previously these appeared as unlocked encounters but were excluded from the
first-clear family list, leaving the ordinary SIM stage waiting for three stars.
The expanded list uses the existing client-reported PvE result interface. It
does not run the official client or claim full turn-by-turn combat simulation.

An active native event instance, an unlocked saved tier, an eligible native
squad and zero entry cost are required. The first-clear journal is written
before entry. A fresh account read must confirm saved progress on the same
account before another tier can be attempted. An unchanged or uncertain result
pauses the account's first clears across later runs and reloads.

Repeatable tiers require saved rating 7 for three stars. Nonrepeatable events
retain the game's native completion semantics; a saved nonstar completion is
reported without inventing stars. Each saved clear refreshes the event list and
next tier. Native shared attempt limits and roster prerequisites still apply,
so all tiers may require several daily resets.

After the ordinary event stage, later roster changes, level gains and claimed
native prerequisites can open more tiers. Smart performs one final eligibility
check when those inputs changed, using the same saved-state checkpoint and
attempt journal. It claims newly earned rewards after confirmed late clears.
Unchanged eligibility does not trigger an extra repeated event stage.

Epic Confrontations, Galactic Legend and uncatalogued scripted encounters remain
outside this client-reported first-clear route. Preview/disabled guides, missing
claimed prerequisites and missing roster requirements remain blockers.
Bonus-drop campaign events are not standalone solo encounters.

The focused event, journal, decline, Smart frontier, Marquee route and snapshot
checks passed (99 Python tests and the account-scope browser test). Live results are recorded separately in the task
workspace; tests alone do not establish saved account completion.
