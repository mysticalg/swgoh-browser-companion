# SWGoH browser companion

[Open the browser app](https://mysticalg.github.io/swgoh-browser-companion/)

Run `npm ci` and `npm run build`, then double-click **Start Local Companion.cmd** on your Windows PC. Keep the companion running while using the hosted app. Select **Account** on the page and allow local network access if your browser asks. For initial linking or an expired session, sign in to the official game and select **Link running game**. Saved sessions stay in Windows Credential Manager; the game can then close while that session remains valid.

The hosted frontend talks directly to `127.0.0.1:5185` on your PC. GitHub never receives the session credentials. The helper accepts the local frontend and `https://mysticalg.github.io`, requires a per-process nonce for mutations, and binds only to loopback. Account data and public activity logs are visible to the browser frontend; do not host untrusted scripts on that allowed origin.

**Quests** has one Complete all button, optional upgrade/spending limits, and a collapsed searchable list. One timestamped output dock shows RPC activity, current operations, verified progress, claims and failures. Quest counters are server state; unsupported tasks, premium requirements and shard locks remain incomplete. The tool does not guarantee every quest, event, raid, or campaign can be completed. Special combat uses client-reported criteria and checks refreshed counters.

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

**Scan active events** checks current server windows, unlocked tiers, energy costs, roster tags and entry restrictions. **Run eligible events** simulates cleared tiers or enters eligible event battles and submits the user-requested client win outcome. It verifies completion or reward credits after each response; a server rejection is never presented as a win. Character squads, supplied squads and fleets are supported. Fleets respect capital-ship rarity limits, crew ownership, starting slots, mandatory units and reinforcements. Locked tiers and requirements not yet implemented remain listed with a reason. No crystal refreshes are used.

**Update helper features** reloads fixed project feature modules while idle, refreshes the account and preserves in-memory reward summaries. It accepts no browser-provided code or paths. The helper still needs a restart for changes to its HTTP server or protocol transport.

## Controller controls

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
