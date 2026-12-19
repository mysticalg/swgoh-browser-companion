# SWGoH browser companion

Source and automated checks for the companion. Production is privately hosted; its address, access credentials, saved game sessions and account logs are kept outside this repository. GitHub Actions runs tests and builds without publishing a Pages deployment.

For a local Windows setup, run `npm ci` and `npm run build`, then double-click **Start Local Companion.cmd**. For initial linking or an expired session, sign into the official game and select **Link running game**. Local saved sessions use Windows Credential Manager.

The private Linux service uses the [isolated service installer](docs/private-service-install.md), an authenticated HTTPS proxy, encrypted server-side sessions and a private data directory outside the served files. The encrypted migration retains confirmed account snapshots, quest/unlock history and browser preferences. Confirmed statistics are persisted in SQLite and per-account append-only JSONL logs; operational output has a separate redacted log. No session credentials are delivered to browser JavaScript. A controlled idle handoff prevents the same accounts running on both companions.

**Quests** has one Complete all button, optional upgrade/spending limits, and a collapsed searchable list. One timestamped output dock shows RPC activity, current operations, verified progress, claims and failures. Quest counters are server state; unsupported tasks, premium requirements and shard locks remain incomplete. The tool does not guarantee every quest, event, raid, or campaign can be completed. Combat-effect and squad-win objectives require observed gameplay; synthetic reports are disabled.

The live output includes elapsed time, current nested stage, planned-run percentage, request count and a rough remaining-time estimate when there is enough measured work. This percentage describes the current run's planned stages, not the fraction of account quests completed. Unknown totals stay indeterminate. Repeated `GetInitialData` entries explain the full account snapshot and identify the calling routine, previous server action and measured request duration; credentials and RPC bodies are excluded. Polling preserves the dock's collapsed state and reading position. Older active runs show observed time until the helper can update while idle.

Buff-gain, unsupported debuff/Expose and combined enemy-faction/squad Journey Quests are now listed as blocked with explicit reasons rather than silently skipped; this does not implement their combat execution. Mod slicing recognizes active nested quest tasks. When quests and a Legend goal are selected together, mod slicing and its material/credit farming remain included under the same existing crystal allowance. Only verified server counter changes are reported as progress.

## Original playtest notes

# SWGoH opening battles — browser reconstruction

An unofficial, offline JavaScript / WebGL playtest using Three.js. The offline playtest uses JavaScript and WebGL. The original account bridge used a Windows local companion. Private production hosting now also supports the Python service described above.

## Playable scope

Three short **provisional introductory missions** on Geonosis, with Anakin and Ahsoka against B1 battle droids, Droideka and Asajj Ventress. Two waves per mission, speed-based turn order, basic and special abilities, cooldowns, team healing, enemy turns, auto battle, pause, retries, victory/defeat, stars and browser-local unlocks.

This is an early reconstruction, **not a faithful port of the first three campaign nodes**. Mission names, formations, values, AI and battle rules are newly implemented approximations. Native combat logic has not been fully decompiled or reproduced. Original skeletons and animation curves are converted for WebGL; material rendering, movement, weapon attachments, particles and sound still need fidelity work. Verified native cues and ambient audio are supported in private/local builds; some provisional playtest effects remain synthesized.

## Local account roster and balances

Run `npm run build`, then open `Start Local Companion.cmd` on this PC. For first setup, sign in to the official SWGoH client and choose **Link running game** in the companion. The validated game session is saved in the current Windows user's Credential Manager vault. You can then close SWGoH: future helper starts automatically reconnect from that saved session, and **Connect saved account** works without the EXE. **Forget saved session** removes the vault entry and disconnects the helper. If EA expires or revokes the session, link the official game again. Independent browser Google sign-in is not implemented.

The account panel shows credits, crystals, ship building materials, all returned energy balances, other currencies, guild, ally code, player XP and highest galactic power. Values are server snapshots; **Refresh account** reloads them. Energy quantities follow the native full-timestamp/regen/overflow calculation. Highest galactic power is explicitly a high-water mark, not a calculated current GP.

Browse owned characters and ships with portraits, search by name/unit ID/faction, filter by type/alignment/stars/gear, sort by name/level/stars/gear/relic, and inspect unit details. Unit levels, stars, gear and relics come from the account; names and categories use the versioned [swgoh-utils/gamedata catalogue](https://github.com/swgoh-utils/gamedata), with its GPL-3.0 licence preserved in `GAMEDATA_LICENSE.txt`. Portraits are extracted from the locally cached game assets. Account snapshots are never bundled with the frontend. Confirmed history is stored in the companion’s private data directory, and server telemetry is also written to per-account JSONL logs. Session credentials stay server-side and may be stored in Windows Credential Manager; they are never sent to browser JavaScript or written into the project.

The inbox reader shows active messages, senders, expiry times and reward attachments, with a message search. **Claim all rewards** fetches a fresh inbox, accepts ordinary reward-bearing messages one at a time, then reloads the account to verify removal and update balances. No automatic claim occurs when connecting or refreshing. Invitations, coupons and special purchase/entitlement actions stay in the inbox for the official game. An uncertain claim stops the batch without automatic retries. Live battles remain unfinished.

**Claim all free rewards** also plans active unclaimed calendar entries, currently scheduled bonus energy, completed manual objectives with understood requirements, earned episode regular-track rewards, completed quest headlines and current store offers explicitly using the non-spendable `FREE` currency. Paid/premium tracks, currency purchases, dynamic-cost offers, subscription offers and unknown requirements are excluded. Each action is derived again from a fresh server snapshot; one batch is bounded to 100 requests and never retries an ambiguous failure. Results distinguish server rejections, accepted-but-unverified requests and verified claims. Earned raid personal rewards use the server-cached reward thresholds and personal contribution, with the native threshold identifiers. Conquest milestone and web-store-only claims are not implemented yet. Metadata availability is not proof of server eligibility; live claims require an actual button press.

## Daily activities and ally points

**Run dailies** performs credit shipments, available-energy campaign simulations, cleared character and fleet challenge simulations, Fleet Arena entry/retreat, then claims completed rewards. It skips completed counters. The new Coliseum path selects the current era boss and loaned squad; live end-to-end verification remains pending. The result lists any remaining quests or rejected requests.

**Open Bronzium cards** spends the available ally-point budget at the verified 250-point price. Each purchase is checked against the server balance. Live progress and **Stop after current card** are available. A failed or uncertain transaction stops the batch without retrying.

## Event automation

**Scan active events** checks current server windows, unlocked tiers, energy costs, roster tags and entry restrictions. **Run eligible events** simulates eligible cleared tiers. Uncleared tiers require real combat; the event runner does not submit invented win outcomes. It verifies completion or reward credits after each response; a server rejection is never presented as a win. Character squads, supplied squads and fleets are supported. Fleets respect capital-ship rarity limits, crew ownership, starting slots, mandatory units and reinforcements. Locked tiers and requirements not yet implemented remain listed with a reason. No crystal refreshes are used.

**Update helper features** reloads fixed project feature modules while idle, refreshes the account and preserves in-memory reward summaries. It accepts no browser-provided code or paths. The helper still needs a restart for changes to its HTTP server or protocol transport.

Event runs target three stars for both character and fleet battles. A result is marked completed only when refreshed server state confirms three stars together with progress or a reward receipt. Lower-star clears retain their rewards but are marked partial and are not automatically repeated against the same tier in that run. Eligible repeatable tiers below three stars take priority over already three-starred tiers. This target does not establish native combat execution or bypass locked and unsupported encounters.

Marquee tiers below three stars remain eligible for replay even when their native catalogue disables grinding. An active “Complete N Marquee battles” quest also permits replay of eligible three-star tiers. Further quest repetitions require a freshly increased server quest counter after each battle; they stop at the target, the shared battle limit, a rejected entry, or no saved progress. Native entry limits, squad locks and the end-of-run reward claim path still apply. Marquee detection uses the native event map rather than the displayed event name.

## Controller controls

In the local offline Three.js battles, left-click drag on the battlefield rotates the camera and the mouse wheel zooms. Small pointer movements remain clicks for unit targeting. The **Reset view** button restores the starting view. Distance is limited to 5–28 scene units and elevation stays above the ground. Account dialogs, HUD controls and scrolling are excluded. These camera controls do not control the official client or render account RPC battles.

Connect a standard-mapping controller, focus the game and press a button. Browsers normally reveal a controller only after a button press.

| Input | Action |
| --- | --- |
| D-pad or left stick | Select mission / enemy target |
| A (bottom face button) | Play / basic attack / continue |
| X (left face button) | Special ability |
| Y (top face button) | Toggle auto battle |
| LB / RB | Previous / next target |
| Start | Pause / resume |
| B while paused | Resume |

Keyboard: arrows select, Enter / Space / 1 confirm or basic, 2 special, Q auto, Escape pause. Mouse and touch controls are also present. Physical controller operation requires a user device check; automated input is not proof of physical compatibility.

## Run locally

Requires Node.js 22.12+.

```sh
npm ci
npm run dev
```

```sh
npm test
npm run build
npm run preview
```

GitHub Actions tests and builds `dist/` without publishing it. Production deployment is managed separately through private server configuration. Runtime assets are bundled; no CDN dependency is required.

## Source investigation

The inspected installation is SWGoH PC 0.41.1, Unity 6000.3.27f2, IL2CPP metadata version 39. Cpp2IL parsed the native binary and metadata, located code/metadata registration and mapped 201,615 method pointers. Signature output is an API inventory, **not recovered C# method implementations**. Local extraction recovered named meshes, textures, skeleton transforms, bind poses and streamed/dense/constant animation curves from `resources.assets`. The game also has downloaded Unity asset bundles in its local Unity cache.

EA configuration, credentials, session tokens, account data, installed binaries and decompiler outputs are excluded from this repository.

### Account login investigation

The recovered client signatures include `AuthGooglePlayService` (`AuthRpc.DoAuthGoogle`) and `AuthEADPService` (`AuthRpc.DoAuthNucleus`). `AuthGoogleRequest` has `oauth_token` and `auth_code` fields; `AuthGoogleResponse` returns a separate game `auth_id` and `auth_token`. This establishes an authentication protocol shape, not a working login implementation or evidence that a newly registered OAuth app can access SWGoH saves.

Google Play Games server authorization uses credentials configured for the game's Play Console project. The browser project does not control EA's game project, registered redirects or backend acceptance rules. No supported integration granting this app access to a SWGoH account has been established. A generic Google login would sign in to this app, not automatically authenticate with SWGoH. The optional local companion reuses the signed-in native session for account RPCs; it does not implement independent Google authentication.

Official references: [Google Play Games server-side access](https://developer.android.com/games/pgs/android/server-access), [Play Games project configuration](https://developer.android.com/games/pgs/console/setup), [EA account linking guidance](https://help.ea.com/en/articles/star-wars/star-wars-galaxy-heroes/manage-a-swgoh-account/).

## Attribution

STAR WARS, characters, game models, textures and animations belong to their respective rights holders, including Lucasfilm / Disney and Electronic Arts / Capital Games. This fan reconstruction is unaffiliated with those companies. No ownership of extracted game material or permission from its owners is claimed. The assets are not offered under an open-source asset licence. Three.js is MIT licensed; its notice is in `THIRD_PARTY_NOTICES.txt`.

## Ships, Marquee and Coliseum

The **Ships** shortcut contains ship management, a separate ship building materials upgrade limit, Marquee completion and Coliseum attempts. Smart complete includes ship blueprints/upgrades and Coliseum before eligible events. Blueprint shipments share the configured Shop currency limits; the later Shop stage subtracts blueprint spending from those same limits. Ship training uses enhancement droids and ship building materials. Star promotion is restricted to recipes whose costs were verified for this client build. Ship skills and pilot upgrades are not yet part of this ship routine.

Fleet challenge clears request three stars; only refreshed server progress of three stars is labelled sim-ready. Sim eligibility, attempts, event schedules and roster requirements still apply. Marquee missions use their exact fixed player squad when supplied by campaign data; other Era missions use released Era characters and unexpired loaned allies. Coliseum includes unfinished Episode objectives even when the daily has already been claimed, and stops if no server quest counter advances. Server rejections stay visible and do not count as completions.

## Automatic objective resources and shipment watcher

Smart Complete now defaults to using available non-crystal balances for the selected Legend or unfinished quest prerequisites. Credits and ship building materials no longer need individual Smart Complete allocations. Manual Shop/Fleet actions retain their explicit settings. Crystals retain one shared per-run limit, including refills, farming, Conquest and objective shipment purchases; a zero crystal limit cannot buy a refill or crystal shipment.

The dependency plan reserves gear for the objective, its future gear tiers, crafting components, promotions and required relic levels. Supported deterministic shipment purchases are filtered to those dependencies. Eligible owned scrap is converted using game-provided point values. Locked scavenger gear and reserved dependency gear are excluded. Efficient complete pieces can be crafted before conversion when the current recipe improves conversion yield and its costs and consumption can be verified. Farming replans in small batches from actually cleared nodes across available regular, Fleet, Cantina and Mod energy. Drops are random; no guaranteed drop rate or equal currency exchange rate is assumed.

The local companion runs a serialized shipment watcher **once every 24 hours per account**, while idle and connected. Its last attempt, successful check, offer-rotation receipts and enable/disable setting survive restarts in local app data, outside this repository. Local timer wake-ups make no game calls before the daily deadline. Failed checks also wait until the next daily deadline; **Check shipments now** explicitly runs a check sooner, including when automatic checks are disabled, and starts a new 24-hour deadline. The interface shows the next check and identifies older helpers that need a feature update. The stable watcher facade disables an already-running legacy minute worker and starts one daily worker through the existing idle-only **Update helper features** operation; subsequent feature updates stop/reload that worker without duplicating it.

The watcher buys admitted non-crystal relic-input bargains proactively for later use. It compares actual pack cost/yield against a direct material offer in the same currency, or the documented low-price Guild Store Chromium input benchmark. It does not buy arbitrary gear merely because it is available. It reuses the fresh offer-check snapshot for buying and still refreshes after each purchase to verify the debit and received items. With no admitted offers, a daily check makes one account request; there is no minute-by-minute account polling or duplicate pre-purchase refresh. The watcher never spends crystals. Manual checks and objective-directed Smart Complete resource purchases are separate, requested operations and can fetch data when needed.

The 24-hour interval is the user's background-check preference, not an assertion that all stores refresh daily: some [shipment sources refresh every six hours](https://swgoh.gg/units/slave-i/), and Weekly/Episode/Era stores have other schedules. The helper uses actual live availability and end times when checking. It does not run while closed or disconnected and does not assume a fixed weekday schedule.

Daily watcher validation on2026-12-07:347 backend and14 frontend tests passed. Scheduler tests simulate1,440 local minute wake-ups with one account request, restart/failure persistence, separate accounts, manual overrides, non-crystal limits and post-purchase verification. A separate-process legacy upgrade test preserves the old worker's disabled flag and leaves one daily worker after repeated feature updates. The live connected companion preserved its prior deadline and showed zero watcher checks/account requests across119 seconds; this is a minute-boundary observation, not a24-hour live run. No live purchases were made solely to test scheduling.

### Economic evidence and limits

- [Kidori's relic spreadsheet](https://docs.google.com/spreadsheets/d/1XEyP8REs38jUX9ibW00LhL0Je3kTJoNJs65ZuFuyc0w/edit) supplies material-specific gear preferences. Its Best to use sheet was readable; the main Wiki pages did not consistently load during research.
- [Kidori's Scavenger Guide](https://swgoh.wiki/wiki/Scavenger_Guide) identifies routes such as Light Side 7-B for Bronzium Wiring input gear and Light Side 1-C for Carbonite Circuit Board inputs. The user's wiring example is treated as Bronzium Wiring, not a nonexistent copper currency.
- [Current published game conversion data](https://github.com/swgoh-utils/gamedata/blob/main/scavengerConversionSet.json) supplies all conversion point values. Twenty-six admitted preference rows differ from the older sheet's point values; code uses the game values. No old spreadsheet point values authorize a transaction.
- [The anniversary economy announcement](https://forums.ea.com/blog/swgoh-game-info-hub-en/title-update-and-10-year-anniversary-announcement-post/12879024) and newer fan discussions indicate raid-store currency changes, so old currency recommendations are not hardcoded across different currencies.
- [Weekly Shipments](https://swgoh.wiki/wiki/Weekly_Shipment) and [Episode/Era information](https://swgoh.wiki/wiki/Era) document different refresh patterns. The watcher instead uses actual live offer availability and end times, accounting for random rotations and account-specific timing.

No global best exchange rate between currencies is claimed. Unranked inputs require comparable current replacement-price evidence before automatic scavenging. Missing economic evidence, locked nodes, conditional offers and unsupported conversion sources remain visible as blocked; random packs and real-money purchases are not used by the dependency buyer. Live checks verified Carbonite Circuit Board, Bronzium Wiring, Chromium Transistor, Aurodium Heatsink and Impulse Detector conversions, including cost/consumption verification. A zero-crystal farm-to-convert check ran five simulations on Light Side 7-B, received four Mk 5 Fabritech Data Pads and produced one Bronzium Wiring. This small sample is not a drop-rate estimate. Electrium Conductor, Zinbiddle Card, Aeromagnifier, Gyrda Keypad, Droid Brain and Corrupted Signal Data had no currently eligible economically admitted surplus inputs in this account and remained blocked. No conversion recipe exists here for Coaxial Servomotors or for producing the three lower signal-data types. All supported energy routing, goal reserves, fresh offer prices and shared crystal-budget behavior have automated tests; not every conversion type, watcher purchase, complete-piece crafting recipe or full long-running goal has been exercised live.

Browse Quests now has separate tabs for Daily, Episode, Character, Journey, Journey Guide, Galactic Legends and Achievements, plus ordinary quests and feats. Categories use the game's challenge type and native Journey name keys; Journey Guide prerequisites and Galactic Legend quest definitions remain separate.

## Era Arena

Era Arena is included in Smart Complete and has a direct shortcut. The helper uses a saved full Era squad or builds one from released Era units and active loaned allies. Matchmaking requests normal difficulty without rerolling. The game-provided daily cap is checked before entry, and fresh attempt consumption is required before repeating. No reset or reroll is purchased. Earned daily rewards are claimed only when the account overview reports them ready.

A live test returned a server-confirmed victory and 2,300 banners; the rank stayed the same. Attempt points alone are not treated as a victory. Saved squad restrictions, eligibility, cooldowns and remaining attempts still apply.

## Smart Complete live verification and follow-up fixes

A 300-crystal live run spent 287: 187 on two required shipments and 100 on two energy refills. The account crystal balance fell by exactly 287. Thirty-three shipment purchases passed cost and inventory checks. Farming included five Fleet simulations; a zero-crystal follow-up continued past a rejected hard node, verified two further Fleet simulations and one Cantina simulation, and retained the actual reward receipts. Quest counters advanced, including Moroff squad wins, but no newly claimed quest reward was observed in that run. Moroff rewards remained gated by required collected shard totals. Event server code 9 remains a rejection, not a completion.

Hard-node daily limits now match individual mission scopes as well as node scopes. Explicitly rejected farming nodes are excluded from the current pass so other useful energy routes can continue; uncertain costs or results still stop the pass. Farming results include node identifiers, energy types, drop receipts and explanations for unused energy. Passive energy regeneration no longer counts as quest progress, and nested activity-only runs do not repeat unrelated free-store claims. Shipment and upgrade receipt checks use compact account snapshots, enriching the dashboard once at completion.

Recognized same-rarity mod tier-slicing quests use native recipes and eligible unlocked level-15 owned mods. Their material dependencies enter the shipment/farming planner. When slicing credits are missing, cleared Mod-energy nodes with explicit credit rewards can fund the shortfall; simulation counts are bounded to that shortfall and received credits are verified. The slicing credit cost is reserved from other prerequisite upgrades. Existing sufficient slicing materials are not farmed again. Rarity promotion, mod levelling, rerolls and general mod optimization are not implemented by this quest routine. Mod definitions come from [published game data](https://github.com/swgoh-utils/gamedata/blob/main/statMod.json); recipes and regular credit previews come from the matching inspected game catalogue.

The live Mod follow-up used four simulations and 40 Mod energy to obtain 30,000 credits, then verified the 36,000-credit tier-D-to-C slice, exact material consumption and quest progress from 0 to 1. The follow-up crystal balance remained unchanged. This confirms that credit funding can be necessary even when slicing materials are already plentiful.

## Journey encounter coverage

Character stat baselines and starting health/protection now connect to inspected native battle inputs. The native float32 path matches 992 original-client stat-query values across ten owned characters and six event enemies, including relic 5/6 units. It fixes growth/compounding differences missed by the separate 3,091-value reference-calculator comparison. Free entry/retreat checks spent no resources. Native mitigation/critical scalars have offline tests; full Journey ability/turn execution remains incomplete. See [stat implementation and evidence](docs/journey-stats.md).

An offline ability component connects those inputs to restricted damage, protection, recovery, immunity, stun, taunt and health-limit processing. It now supports counted persistent triggers, independent DOT durations, linked daze cleanup, strongest-per-line numeric effects and atomic opening uniques for supported graphs. Native Zaalbar/Rancor/Mission components use explicit decisions; native RNG arithmetic and speed-clock components are separate. These components do not enable first clears: complete passives, RNG draw order, reactions and turn/stage execution remain incomplete. No account resources were spent for this step. See [ability evidence](docs/journey-abilities.md) and [full engine status](docs/journey-engine-status.md).

Quests → Journey encounter coverage scans all 53 native Guide entries and 287 tiers, keeps Galactic Legends, fleet Journeys and other Journeys distinct, and exports account-specific requirements and server tier state. The [coverage matrix](docs/journey-coverage.md) records the native tier and special-rule catalogue; account data is not committed. Referenced resolution, health-limit, buff-predicate and move-trigger metadata are mapped for inspection. An offline event/query/resolution component supports 28 of the 625 tier-handler occurrences; this is not a complete encounter engine. Native Ahsoka survivor-rule regression traces check end-of-round defeat, required-unit categories, indexed query results and living/deployed state. Ability-name and buff filtering also have constructed offline tests, not live Journey evidence. See [native rule implementation](docs/journey-native-rules.md).

Fixed and owned squad members are now merged for partial presets. Inherited-source definitions, exact forced slots and supplied capital ships are preserved. Crew, reinforcement, rarity and inherited-source eligibility are checked before entry. Current-frontier unit requirements feed Smart Complete's star, gear, relic and level planning; named and Rebel-group Gear XII achievement requirements are also supported. Dependency reservations include required units that are not unlocked yet, and repeated gear demands consume available stock only once.

**Full native Journey turn/effect execution remains incomplete.** Journey runners now avoid generic client-reported first-clear wins by default. Already-cleared native simulations are supported when the server permits them. Reported wins, past server-cleared flags, scanned scripts and mocked tests do not establish authentic encounter mechanics. GL ticket/conditional-cost entry, full native ability/buff/debuff resolution, stage survival rules, and unsupported power/mod eligibility still need implementation and live validation. No new Journey tier clear or reward is claimed by this release.

The live account scan found no new free tier with verified prerequisites, and no currently eligible Journey simulation. Falcon Tier I needs four eligible owned ships including its reinforcement, with two available. Mandalorian Tier IV requires five-star Mandalorian and Cara Dune; the inspected account had four and three stars. Starkiller and GL paths remain subject to their native prerequisite challenges and unit requirements. This work spent no additional crystals; it does not reset the previously approved run allowance.

A bounded live prerequisite-preparation test stopped on a promotion preview mismatch with no crystal balance change. EA’s [instant-promotion update](https://www.ea.com/games/starwars/galaxy-of-heroes/news/community-update-overcharged-era-arena-and-more) explains the two-to-four-star result: Promote now consumes the shards for every affordable tier in one request. Character and ship quotes now calculate the full native recipe chain and require the exact resulting rarity and cumulative material debit. The catalogue contains 2,512 promotion steps for 420 unit bases, cross-checked against captured native unit costs with no conflicting quantities. Six focused quote tests and upgrade receipt checks cover multi-tier promotion, insufficient shards, ships, overshooting a minimum quest target, unknown costs and mismatches. No further live upgrade was performed; the original receipt was not retained, so its exact historic debit remains unverified.

A previous zero-cost cleared Jedi Knight Revan Tier I probe was accepted and retreated, with no observed currency, energy, material or gear debits. Its adapter decoded two player slots, one Rancor and nine explicit enemy stat entries. Those inputs now connect to the restricted initial-stat and pool derivation above; this remains input/component evidence, not a combat clear.
