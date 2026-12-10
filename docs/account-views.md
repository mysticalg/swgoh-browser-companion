# All-alts and individual account views

All alts renders an aggregate profile, without the foreground account's wallet,
roster, quest list or results. The player dropdown is hidden and disabled in
this mode. The dashboard has one balance/status card per saved account and
shared Smart Complete/quest settings. Native group-run history is explicitly
labelled as the last group run after it finishes.

The same selected job/options are sent to `/api/accounts/run`, with no selected
Ally Code dependency. Existing server-side budget division and per-account
identity checks remain authoritative. The total crystal limit covers the whole
group. Individual-account jobs use `/api/accounts/action`, with an explicit
saved Ally Code, fixed activity path and options. The server runs that account
in its own authenticated session, verifies its identity, and preserves the
foreground profile and group-run history. The existing budget/cancellation
checks still apply. Two browser windows can inspect different accounts without
switching a shared foreground account or automatically retrying selections.

Inspect opens the normal individual screen. During a running job it uses
`GET /api/accounts/inspect?allyCode=...`, which only reads the account's cached
native snapshot. It neither reconnects the account nor calls the game server.
The public response includes roster, quests and inventory; authentication
records remain excluded. Normal enrichment is reused, and current resources,
objectives and inventory are derived from the latest cached native snapshot.

If a full snapshot has not been cached yet, the page shows that alt's known
balances/roster and explains that Refresh account loads the missing details.
Inspection never sends an account-switch request, including when idle.
Single-account results are retained separately for the inspected account and
its cached details reload once after that job finishes. View controls
also live inside the account dialog, because the modal makes the controls behind
it inaccessible. Shared form values survive view changes.

Validation: browser checks used the actual production build with isolated API
fixtures at 1440Ã—1000 and 430Ã—960. They exercised aggregate-only rendering,
inspection during a group job, returning to All alts, shared Smart/Quest payloads,
single-account activation and job routing, persisted settings and zero mobile
overflow. No console errors, broken assets or native game calls occurred in
those browser checks. Backend checks cover public-field filtering, saved-account
validation, trusted host/origin, no-query side effects and enrichment caching.

Separately, the running companion returned the real level-8 test account's
96 inventory entries and 418 objective records in 386 ms. Inspection left the
retained native request count unchanged (3 before and after). This proves the
live read path, not a new all-account spending run.

Link running game stays directly visible beside the account-view controls in
All alts mode, including when the foreground session is disconnected. It is
disabled only while a job is running. It still uses the official running game
link flow to save the account; inspecting an alt does not link it.

Alt cards use game icons and quantities for credits, crystals and ship materials.
Hover text and accessible labels identify each currency. Other available
energy/currency icons are used in the expanded balances too. The Inspect button
and card remain mounted during polling, and expanded balances stay expanded.

Validation for this update uses an account-only production bundle (the same
UI modules and styles, without initializing the 3D scene) at 1440×1000 and
430×960. It covers two independent browser windows, explicit
per-account request targets, shared All alts settings, linking from All mode,
currency icons and stable controls. Browser checks use mocked APIs with zero
game calls. Backend tests cover target validation, host/origin/nonce, unsupported
activities, budget forwarding, cancellation and preservation of foreground and
group state. No resource-spending action was used to test this UI update.

The 3D render loop also skips skinning, label updates and drawing while the
account dialog is open or the page is hidden. It resumes after returning to
the scene. A lightweight execution check confirms both early exits and resume.
The shortcut bar reports its current wrapped height to the dialog's scroll
padding, keeping Complete all visible instead of underneath the sticky bar.
