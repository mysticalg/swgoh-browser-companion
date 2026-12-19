# Account portraits

The native InitialDataResponse's field 58 is `selected_player_portrait`.
Its PlayerPortrait field 1 is the portrait definition ID. This is included in
the normal account response: portrait display adds no game request.

`assets/player-portraits/catalogue.json` records the public definition source,
its version and SHA-256. `tools/build_player_portraits.py` maps each exact icon
name to the original texture in the local Unity cache, without modifying the
installed game or using network downloads for the textures. All 299 current
definitions had a matching cached texture. This cosmetic definition snapshot
is independently versioned; unknown future IDs retain the existing safe UI
fallback rather than guessing an ID-to-icon mapping.

Profiles and compact alt balance snapshots carry `portraitId`. Multi-account
progress/results carry the same field. The browser uses the selected account
portrait before its previously cached roster fallback, and does not downgrade
a cached selected portrait when a waiting worker has not returned its profile.
An account with no selected portrait retains its initials fallback. Avatars use
square dimensions and circular clipping in headers, summaries and log rows.

Read-only live inspection confirmed Shahnit Sleemo's `PLAYERPORTRAIT_VISAS`;
the account header and log use its `tex.vanity_visas` texture. The local
desktop/mobile browser flow also checked all-alt balance rendering, successful
image loads, square dimensions, no page exceptions and no failed requests.
Mobile shortcuts no longer remain pinned over the account content.
