# SWGoH browser companion

## Credit defaults

Ordinary credits (`GRIND`, currency 1) and ship building materials (`SHIPGRIND`, currency 19) default to **Full available balance**. The helper resolves this from refreshed server balances for each upgrade/purchase; it is not a saved balance number or giant numeric cap. Covered: Complete Quests prerequisite unlocks/upgrades, Smart Complete upgrades/ships/shop/daily shipments, standalone character upgrades, ship upgrades, Shop credit purchases and daily credit shipments. Standalone unit unlocks already use fresh available credit balances. Selecting a task or enabling upgrades is still required; changing the default does not run it.

Each relevant control has Full available balance / Custom limit modes. Custom limits, including zero, are honoured and saved in this browser. Explicit numeric API payloads retain their meaning. Earlier versions did not persist these budgets, so unsaved choices from an old open page cannot be reconstructed: that page is not forcibly reloaded; review its limits before opening the rebuilt UI. New/default controls use full balance, saved custom controls retain their exact caps, and visibly edited mounted inputs are preserved. Crystal/premium and all other currency limits remain separate and unchanged.

Full mode always uses the current balance after earlier stages, without subtracting earlier spending a second time. Finite shared upgrade/shop caps are reduced by earlier spending. Restart reads the latest mode and settings and refreshes progress/balances; finite caps remain per-run, while full mode uses the remaining current wallet. Mod sales still require the separate review/confirmation flow. No auto-slicing is enabled.

See [combat simulation feasibility](docs/combat-simulation-feasibility.md) for why real-combat blockers cannot be replaced with fabricated simulated counts. The quest view can refresh credited progress after official gameplay.

## Smart mod review (local build)

Account → **Mods** → **Review mod quality** refreshes the inventory without selling. Defaults keep speed secondaries of 10+, offense percentage secondaries of 3%+, and health/protection/defense percentage secondaries of 3%+. The thresholds are editable. Equipped, locked, six-dot, unknown and unfinished mods (level below 15 or fewer than four revealed secondaries) are always protected. Five-dot speed mods with remaining slicing tiers are kept. Damage, survival, potency and tenacity set/stat synergies qualify independently of speed. Specialist arrows, crit triangles, potency/tenacity/offense crosses and coherent low-speed roles are protected by default; specialist protection can be deliberately disabled. These are conservative heuristics, not character-specific best-in-slot advice. Thresholds apply to secondaries, not the primary or mod color alone.

Each mod shows its stats, quoted credits and reasons. Select up to 50 candidates (nothing is selected initially), tick the review acknowledgement, then confirm **Sell selected reviewed mods**. A five-minute, one-use server preview binds candidates to this account and their exact reviewed state. Fresh inventory checks reject newly equipped, locked or changed mods. Sales run one at a time; only an accepted request followed by verified inventory removal is counted. Uncertain responses stop without retries. No sales happen from a scan, refresh, Smart Complete, or Complete Quests. See [protocol evidence](docs/mod-protocol.md). Live selling remains untested until explicitly used by the account owner.

## Cancel and restart quest / smart runs

**Cancel** and **Restart** are available next to Smart Complete and both Complete Quests entry points. Cancellation waits for the in-flight request to settle, then prevents subsequent mutation requests even inside nested routines. Already completed actions, energy and spending are not undone; stopping between battle start and finish can leave a battle for the official game to resolve. A request can take up to the transport timeout before stopping. Progress/account refresh completes before the helper becomes idle.

Restart queues cancellation in the current page, waits for the same run to stop, and invokes the original run handler once with the latest editable settings. Every new run reloads server progress. Budgets remain your configured **per-run** limits, so restarting creates a new allowance at those values; earlier spending is not refunded. Uncertain mutation responses block automatic restart and subsequent mutations in the old run. Review the account before starting manually. Closing/reloading the page cancels a queued restart; cancellation itself remains active in the helper. No overlapping runs are accepted. These controls require the rebuilt local frontend and restarted local helper.

[Open the browser app](https://mysticalg.github.io/swgoh-browser-companion/)

Run `npm ci` and `npm run build`, then double-click **Start Local Companion.cmd** on your Windows PC. Keep the companion running while using the hosted app. Select **Account** on the page and allow local network access if your browser asks. For initial linking or an expired session, sign in to the official game and select **Link running game**. Saved sessions stay in Windows Credential Manager; the game can then close while that session remains valid.

The hosted frontend talks directly to `127.0.0.1:5185` on your PC. GitHub never receives the session credentials. The helper accepts the local frontend and `https://mysticalg.github.io`, requires a per-process nonce for mutations, and binds only to loopback. Account data and public activity logs are visible to the browser frontend; do not host untrusted scripts on that allowed origin.

**Quests** has one Complete all button, optional upgrade/spending limits, and a collapsed searchable list. One timestamped output dock shows RPC activity, current operations, verified progress, claims and failures. Quest counters are server state; unsupported tasks, premium requirements and shard locks remain incomplete. The tool does not guarantee every quest, event, raid, or campaign can be completed. Combat-effect and squad-win objectives require observed gameplay; synthetic reports are disabled.

## Original playtest notes

# SWGoH opening battles — browser reconstruction

An unofficial, offline JavaScript / WebGL playtest using Three.js. The offline playtest uses JavaScript and WebGL. Account automation uses a Windows local companion; GitHub Pages hosts only the frontend.

## Playable scope

Three short **provisional introductory missions** on Geonosis, with Anakin and Ahsoka against B1 battle droids, Droideka and Asajj Ventress. Two waves per mission, speed-based turn order, basic and special abilities, cooldowns, team healing, enemy turns, auto battle, pause, retries, victory/defeat, stars and browser-local unlocks.

This is an early reconstruction, **not a faithful port of the first three campaign nodes**. Mission names, formations, values, AI and battle rules are newly implemented approximations. Native combat logic has not been fully decompiled or reproduced. Original skeletons and animation curves are converted for WebGL; material rendering, movement, weapon attachments, particles and sound still need fidelity work. Sound effects currently use synthesized browser audio.

## Local account roster and balances

Run `npm run build`, then open `Start Local Companion.cmd` on this PC. For first setup, sign in to the official SWGoH client and choose **Link running game** in the companion. The validated game session is saved in the current Windows user's Credential Manager vault. You can then close SWGoH: future helper starts automatically reconnect from that saved session, and **Connect saved account** works without the EXE. **Forget saved session** removes the vault entry and disconnects the helper. If EA expires or revokes the session, link the official game again. Independent browser Google sign-in is not implemented.

The account panel shows credits, crystals, ship building materials, all returned energy balances, other currencies, guild, ally code, player XP and highest galactic power. Values are server snapshots; **Refresh account** reloads them. Energy quantities follow the native full-timestamp/regen/overflow calculation. Highest galactic power is explicitly a high-water mark, not a calculated current GP.

Browse owned characters and ships with portraits, search by name/unit ID/faction, filter by type/alignment/stars/gear, sort by name/level/stars/gear/relic, and inspect unit details. Unit levels, stars, gear and relics come from the account; names and categories use the versioned [swgoh-utils/gamedata catalogue](https://github.com/swgoh-utils/gamedata), with its GPL-3.0 licence preserved in `GAMEDATA_LICENSE.txt`. Portraits are extracted from the locally cached game assets. No account snapshots are bundled or stored on disk by the helper. Session credentials stay server-side and may be stored in Windows Credential Manager; they are never sent to browser JavaScript or written into the project.

The inbox reader shows active messages, senders, expiry times and reward attachments, with a message search. **Claim all rewards** fetches a fresh inbox, accepts ordinary reward-bearing messages one at a time, then reloads the account to verify removal and update balances. No automatic claim occurs when connecting or refreshing. Invitations, coupons and special purchase/entitlement actions stay in the inbox for the official game. An uncertain claim stops the batch without automatic retries. Live battles remain unfinished.

**Claim all free rewards** also plans active unclaimed calendar entries, currently scheduled bonus energy, completed manual objectives with understood requirements, earned episode regular-track rewards, completed quest headlines and current store offers explicitly using the non-spendable `FREE` currency. Paid/premium tracks, currency purchases, dynamic-cost offers, subscription offers and unknown requirements are excluded. Each action is derived again from a fresh server snapshot; one batch is bounded to 100 requests and never retries an ambiguous failure. Results distinguish server rejections, accepted-but-unverified requests and verified claims. Earned raid personal rewards use the server-cached reward thresholds and personal contribution, with the native threshold identifiers. Conquest milestone and web-store-only claims are not implemented yet. Metadata availability is not proof of server eligibility; live claims require an actual button press.

## Daily activities and ally points

**Run dailies** performs credit shipments, available-energy campaign simulations, cleared character and fleet challenge simulations, Fleet Arena entry/retreat, then claims completed rewards. It skips completed counters. The new Coliseum path selects the current era boss and loaned squad; live end-to-end verification remains pending. The result lists any remaining quests or rejected requests.

**Open Bronzium cards** spends the available ally-point budget at the verified 250-point price. Each purchase is checked against the server balance. Live progress and **Stop after current card** are available. A failed or uncertain transaction stops the batch without retrying.

## Event automation

**Scan active events** checks current server windows, unlocked tiers, energy costs, roster tags and entry restrictions. **Run eligible events** simulates eligible cleared tiers. Uncleared tiers require real combat; the event runner does not submit invented win outcomes. It verifies completion or reward credits after each response; a server rejection is never presented as a win. Character squads, supplied squads and fleets are supported. Fleets respect capital-ship rarity limits, crew ownership, starting slots, mandatory units and reinforcements. Locked tiers and requirements not yet implemented remain listed with a reason. No crystal refreshes are used.

**Update helper features** reloads fixed project feature modules while idle, refreshes the account and preserves in-memory reward summaries. It accepts no browser-provided code or paths. The helper still needs a restart for changes to its HTTP server or protocol transport.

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

GitHub Actions builds and deploys `dist/` to GitHub Pages. Runtime assets are bundled; no CDN dependency is required.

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

## Quest planning corrections

### Official-client combat driver

The local Quests panel can prepare a bounded real-client run. `official-client-driver.mjs` connects the active Codex visual driver through the documented Windows `@oai/sky` client. This requires an active visual agent; the companion does not contain a standalone vision engine. Read the official client's ally code before connecting the driver. The helper requires that code to match its current account, an explicit battle/energy confirmation and the exclusive account-action guard. Every battle needs a fresh observed mission/squad and one-use energy permit. The official game resolves combat. Only refreshed server objective counters establish progress; unchanged or ambiguous results stop the run. Stop allows the current battle to finish and prevents the next battle.

Owned ability-tier descriptions provide conditional Offense Up, Target Lock and Armor Shred planning candidates. They are not event telemetry or evidence of quest progress. Objectives absent from current server data cannot be verified or marked complete. Native combat runs are separate from Smart Complete's existing activities.

### Daily energy refill policy

Energy routines default to `daily50`: only a freshly verified price of exactly 50 crystals, sufficient balance and at most three purchases per energy type per server game day. Server purchase counts/reset include refills bought elsewhere; missing records, higher prices and uncertain results block purchases. Custom numeric caps, including zero, remain explicit choices. Policy and uncertainty locks persist locally. Other crystal purchases retain their restrictions.

The native driver also checks mission-entry energy before squad selection. A refill requires observing the official 50-crystal quote and enabling the policy. A helper-purchased refill can leave the official client's displayed balance stale; resynchronize the client before continuing and never purchase twice to correct the display. The protocol lacks an atomic expected-price field, so simultaneous external purchases must be avoided; unexpected debits/counts stop and lock further refills without retrying.

Nested Anniversary task counters are used independently of their parent reward counter. KX droids use the canonical `affiliation_KX_droid` category; Rebel Admiral/trooper squads and Rebel Fighter kills are recognized. Offense Up, Target Lock, Armor Shred and mod slicing are explicitly listed with their real-game requirements. No synthetic ability, effect, damage, kill or win report is submitted by the quest runner. Complete Quests claims eligible objective rewards, performs explicitly configured prerequisite upgrades, and runs eligible cleared Marquee simulations only while needed. It does not route quests through automatic Arena/Coliseum win submissions. Marquee battles count repeat eligible battles, not distinct events: repeats require fresh consumed-attempt or unfinished quest-counter advancement. Named tiers still require an active event and an eligible tier. Every final result refreshes progress and exposes `complete=false` plus remaining objectives when anything is unfinished. Other independently selected Smart Complete activities retain their existing behavior.
