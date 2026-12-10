# All-alts and individual account views

All alts renders an aggregate profile, without the foreground account's wallet,
roster, quest list or results. The player dropdown is hidden and disabled in
this mode. The dashboard has one balance/status card per saved account and
shared Smart Complete/quest settings. Native group-run history is explicitly
labelled as the last group run after it finishes.

The same selected job/options are sent to `/api/accounts/run`, with no selected
Ally Code dependency. Existing server-side budget division and per-account
identity checks remain authoritative. The total crystal limit covers the whole
group. Individual-account jobs use the original single-account routes.

Inspect opens the normal individual screen. During a running job it uses
`GET /api/accounts/inspect?allyCode=...`, which only reads the account's cached
native snapshot. It neither reconnects the account nor calls the game server.
The public response includes roster, quests and inventory; authentication
records remain excluded. Normal enrichment is reused, and current resources,
objectives and inventory are derived from the latest cached native snapshot.

If a full snapshot has not been cached yet, the page shows that alt's known
balances/roster and explains that limitation. When the job finishes, the viewed
account is selected before its action buttons can become enabled. View controls
also live inside the account dialog, because the modal makes the controls behind
it inaccessible. Shared form values survive view changes.

Validation: browser checks used the actual production build with isolated API
fixtures at 1440×1000 and 430×960. They exercised aggregate-only rendering,
inspection during a group job, returning to All alts, shared Smart/Quest payloads,
single-account activation and job routing, persisted settings and zero mobile
overflow. No console errors, broken assets or native game calls occurred in
those browser checks. Backend checks cover public-field filtering, saved-account
validation, trusted host/origin, no-query side effects and enrichment caching.

Separately, the running companion returned the real level-8 test account's
96 inventory entries and 418 objective records in 386 ms. Inspection left the
retained native request count unchanged (3 before and after). This proves the
live read path, not a new all-account spending run.
