# Local Cantina manual-battle entry

`cantina-manual-entry.js` mounts **Manual battles** in the existing left Cantina
controls. It uses the committed isolated manual package at
`754cc6c5c761be1951bbca9ad974858bc7a3c1e5`, transferred as an immutable 44-file
archive with SHA-256
`fa19c59d464e4b36b3c4a0c03ff687278faf35d19f3efb599d575b9cacf028a6`.
No old root, scene, account, helper or engine file was copied from that checkout.

The full-app boundary supplies a modal, explicit account selector, cached owned
preview, Return to Cantina, Escape, generation-safe loading and teardown. The
Cantina renderer, its gamepad/keyboard actions and ambient audio pause while this
view is open. Automatic account jobs and the original status feed continue.
Closing restores the view and focus without starting, cancelling or submitting
an account action. The manual renderer and resources are disposed on return.

There are 27 real native mission metadata choices across first-map Light Side,
Dark Side and Cantina. Their enemy previews are not invented wave assignments.
Native campaign execution is visibly unavailable until mission-bound BattleData
and engine input/action execution are implemented. The three opening practice
presets remain separately labelled, playable reconstructed local battles. A
native mission selection never silently starts practice or awards account XP,
currency, stars or quest progress. This integration does not complete native
campaign play.

`cantina-manual-accounts.js` consumes the existing status event and selects one
account from confirmed cached snapshots. The current package's owned preview
contract accepts up to five exact instance/base IDs, not account shards, inferred
unlocks or synthetic IDs. Its practice team remains fixed. Missing exact instance
IDs display an explicit notice and keep practice available. `roster_identity.py`
projects real instance IDs from the same already-held native inventory, without
another account request; normal native account reads also publish the field.
Older retained alt caches gain it at their next ordinary confirmed update.

The imported asset audit's `openingConsumer` hash is its historical main.js source
at export time. The integration test preserves that provenance but pins only the
actual unchanged meshes/textures, rather than freezing the evolving full app.

Validation: 18 focused JavaScript tests, 26 native-encounter/observer Python tests,
and three identity projection tests. `tools/check_cantina_manual_board.mjs` checks
the full built entry, metadata filters, disabled native execution, visible 3D
practice, attack/retreat, return/Escape and paused Cantina movement. All browser
game actions are prohibited; real cached account data and simulated runner phases
are delivered locally. Private reports/screenshots stay under ignored `work/`.

The new holoboard coordinator uses the exact `holotable_base_low_mesh` /
`holotable_surface_low_mesh` pair, existing native floor and obstacles, verified
walks and full actor radii. It reserves distinct ring positions, staggers at most
two movers, turns gathered representatives inward and applies a small geometric
head pitch only on an existing head joint in idle. Native standing fidgets remain
rig-bound; no facial animation is invented. Attention/completion release or hold
the correct account actor. Unsupported walks and unavailable safe slots remain
explicit, stationary fallbacks. Model gaps are not filled by another character.

Startup tests found intermittent static connection refusal on the live helper's
default short HTTP accept queue under simultaneous native jobs and asset bursts.
`local_http.py` enlarges that queue to 128 without closing accepted sockets and
suppresses only normal cancelled-browser copy errors. It activates through the
ordinary feature-enrichment boundary after the idle-only helper update; no live
job is interrupted to load it. Two focused tests cover idempotent configuration
and exception specificity. Isolated-static browser results must be distinguished
from checks through the running helper's socket; the QA report records delivery.
