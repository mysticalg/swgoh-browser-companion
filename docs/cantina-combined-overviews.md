# Combined Cantina account and guild overviews

Every native Cantina station keeps its original prop, pick root and title
anchor. The dialog combines all saved alts with native guild members, merging
matching player IDs instead of duplicating saved members.

## Current data and history

`GET /api/cantina-dashboard` is a read-only projection of confirmed account
snapshots and previously observed native replies. Opening a dialog does not
start battles or download accounts. The explicit **Refresh overview** control
queues the read-only `activities.inspect-current` action through the existing
multi-account owner. The local display cache contains neither aliases nor
sessions. The bounded activity history remains available in player details.

The refresh reads native events, Grand Arena GameEventType 10, current Era and
Coliseum leaderboards, and the hydrated guild roster. Native profile names,
levels and portraits are preferred; a saved alt without a selected portrait
can use a clearly labelled portrait from its owned roster. Unavailable guild
member event/quest progress is shown as **Not shared**.

## Field boundaries

| Surface | Displayed evidence |
| --- | --- |
| Era Arena | Current native shard self-status score and rank; the high watermark is a different field. Guild scores use the matching Era and day board. |
| Fleet Arena | Native free-attempt cap, rank and cooldown deadline. |
| Grand Arena | Current native round, phase, deadline and both zone-score totals. Unassigned round zero is not rendered as Round 0/3. |
| Coliseum | Verified current-day self standing; matching guild-day scores for other players. |
| Events | Actual active GameEvent image/title, tier ratings, availability and separately verified reward status. Native mission ratings 5, 6 and 7 represent one, two and three stars. |
| Era units | Dedicated upgrade-currency balance, exact next-level recipe shortfalls and applied Overcharge for owned and loaned units. Overcharge is a per-unit allowance. |

An event's remaining locked tiers can be incomplete while today's available
rewards are complete. The view preserves that distinction. Missing native
scores are not zero, and an older board is not substituted for today's score.
Solo events, challenges and journeys have separate category controls.

Aliases appear beside player names in the all-alts summary. Name pickers,
activity tables, logs and the transfer checklist use player names. Alias
settings still preserve saved values and in-progress edits.

## Artwork and layout

`tools/build_cantina_event_art.py` extracts exact named textures from the
installed Unity cache, selecting the revision in the local game manifest.
`assets/cantina-event-art/catalogue.json` records source and output hashes.
Missing artwork uses an existing genuine game icon or character portrait.
No runtime asset download or generated replacement is needed.

Event cards keep a bounded width of 340px and a 180px media area, including
categories with only one or two events. Native artwork retains its intrinsic
width/height and complete aspect ratio within that area; square and portrait
textures are not stretched into a shared square or cropped. A separate native
event emblem and mode label make portrait artwork's unused space intentional.
Image decoding has a stable intrinsic box, loads eagerly inside the modal, and
falls back to the event's genuine icon/portrait if the image fails to load.

The asset builder supports `--add-missing`, preserving existing verified art.
Unique case-insensitive native-name matching resolves the mixed-case
`events_rey_Legend` / `events_kylo_Legend` GameEvent keys to their lowercase
manifest/cache entries. The new exported Rey, Kylo and Profundity textures keep
source bundle paths, source texture names, dimensions and output/source hashes.

Status completion checks use the existing `checkmark_complete` sprite from
`assets/quest-toast-native/manifest.json`; filled/empty tier stars use the
`unit_atlas` crops in `assets/roster-frames/manifest.json`. Reward chests, mode
icons, currencies and event emblems use the existing native icon catalogue.
These decorate current counts and states without changing event progress.

The dialog isolates its header/navigation from global game-layout rules.
Scores use a combined table with portraits, badges and bars. Narrow viewports
scroll the table horizontally while keeping the heading and buttons in flow.
Player, event, tier and history navigation is reversible without changing
game state.
