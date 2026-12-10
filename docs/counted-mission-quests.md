# Counted mission quests

The mission quest handler now recognizes exact, unqualified Win/Complete/Finish
counts for Light Side, Dark Side, Cantina, Fleet, Mod and Campaign battles,
plus battles on Hard difficulty. It uses only native, already three-starred SIM
nodes and checks the saved quest counter after each SIM. A counter that does
not move pauses the route instead of repeatedly spending energy. Qualified
squad/ability/survival quests continue through their separate guarded handlers.

The compact objective catalogue had omitted root action links. The native
challenge source restored 1,529 links across its 24,224 entries. This lets the
handler preserve campaign, map, node, difficulty and exact mission scope,
including the native Fleet `SHP01` node and `SHIP_PVE` navigation. Rebuild with:

```
python tools/build_objective_links.py ../../work/analysis/challenge.json helper/objective-catalogue.json.gz
```

The builder rejects missing or mismatched native name/description/type metadata
before writing. Source version: `0.41.1:e3_sd4ruRxmH3SwIiNsItA`.

Shared farming now caps SIM batches by owned tickets and does not buy energy
when no tickets remain. It reads explicit native energy-bonus receipts to
reconcile level-up grants, and stops on an unexpected crystal debit. These
checks also protect named-node quests when they raise a low-level account.

The native “Complete 10 Mod battles” entries inspected here require an Episode
Pass. Their wording/scope is recognized, but current entitlement verification
does not admit these paid objectives. They remain skipped; the new recognition
does not establish a live paid-quest completion path.

Validation: 116 relevant checks passed, including native Fleet/Hard addressing,
Light/Dark count repetition, generic campaign scope, unchanged-counter stopping,
partial limits, pass gating, ticket exhaustion, receipted grants and unexpected
debit stopping. These are constructed tests. The retained HandSolo run contains
an unfinished `Win_DS_Battles_2_1` counter at 0/6, which is the next live test
candidate once the user's running multi-account job finishes. No post-patch live
counter or refill claim is made by this document.

The named-node handler additionally recognizes the native plural wording
"Complete Dark Side Battles 3-I" (`Combat_Ewok_Quest_1`) and the explicit Hard
lesson "Win Light Side Battle 1-A Hard"
(`Main_Win_1_Light_Side_Battles_5b_1`). The latter maps to native
`C01L:M01:N01:5:Mi02`, rather than an assumed Mi01. Exact linked mission
labels and difficulty are checked against shipped mission definitions.

Four regression tests cover those actual catalogue records, root/child counter
advancement through official SIM requests, incorrect difficulty/letter rejection,
uncompleted-node exclusion and a stalled counter being tried only once. The
22 named-mission and 12 counted-mission checks pass. These additions remain
offline-tested until the corresponding account counter advances live; a node
without a prior three-star clear is still not eligible for SIM.
