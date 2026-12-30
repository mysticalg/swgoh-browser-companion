# Smart Conquest credits, continuation and raid participation

Normal Smart Complete includes supported open raid attempts before claiming
earned raid rewards. The account selector and alt selection determine which
accounts run. Each account uses its own unused owned squads and native entry
requirements. A persisted journal limits Companion to five entries per raid
instance, including confirmed diagnostic entries, and blocks uncertain replay.
The current legacy status can omit its attempt counter; absence is not treated
as evidence of zero previous attempts.

The legacy raid route uses the Companion's existing client-reported outcome
approach, not turn-by-turn combat simulation. It binds BattleStart event_id to
the raid definition and instance_id to the current live instance. A bounded
partial outcome retains actual entered opponent identities and integral health.
Only native progress items with the attached legacy conversion ability can
contribute the current one-to-one damage-to-points score. Protection is depleted
before reported health damage and adds no points. BattleFinish field 12 names
the actual encounter and respects native phase and attempt score limits.

Success requires a fresh saved personal score increase and participation flag,
plus native attempt advancement when that counter is present. The final Smart
account reconciliation confirms the score again. An accepted finish receipt
alone does not establish scoring. Modern raids without an implemented native
score policy remain unsupported. This route records participation, not full
raid completion.

## Blind ability credit recovery

When Apply upgrades is enabled, Smart prepares a supported owned Blind ability
before optional roster spending. Preparation shares the configured ordinary
credit limit, including an explicit zero. If a native ability quote requires
credits, recovery tries actual free rewards, an available Arena credit bundle
using owned Arena currency, then eligible cleared mission SIMs using existing
energy and tickets. Only the bounded native shortfall is targeted. Each farming
batch is limited to twenty SIMs and requires a positive native energy cost.

This adds no mod sales, crystal refills or paid resets. Changed rank quotes,
unconfirmed rewards/purchases/SIMs and insufficient materials stop dependent
spending. Native ability rank and exact credit debit remain checked after each
upgrade. Blind target admission still requires a matching native enemy preview
and validates the actual entered targets; unchanged saved counters pause the
route instead of being retried.

## Free energy continuation

A pending supported Blind feat can register an idle-only continuation after a
successful final native account reconciliation. The private queue persists the
exact event instance, difficulty, feat, expiry, remaining credit allowance and
native energy-regeneration deadline. Companion must remain running for a wake.
The queue survives normal helper reloads.

The wake runs only the focused free-reward/Conquest Smart scope, with zero
crystals and no paid refills. It skips unrelated Era upgrades and rechecks the
original event, owned prerequisites, preview, energy and saved counter. Claimed
feats are complete even when the native counter resets to zero after claiming.
Ended events, no progress and unconfirmed writes do not authorize repeated
battles. A feat without a cleared matching sector route is reported as blocked;
it is not mislabeled as an energy wait.

The queue and raid journals stay under the private runtime data directory,
outside served assets and source control. They contain no sign-in credentials.

## Verification

The December 30 live Smart raid checks confirmed positive saved scores for all
eleven saved alts, with thirty-three verified scoring submissions. Every final
raid check reconciled using two native account snapshots, with no fallbacks,
account/task failures or crystal spending. A focused Blind run advanced its
saved counter from zero to three of seven and persisted a natural-energy wake.
The future wake itself was pending when this note was written.

Focused backend validation passed 204 checks. These cover target admission,
credit caps and uncertain-spend guards, native score serialization, account
snapshot reconciliation, attempt deduplication, exact-event scheduling and
continuation scope. Frontend/UI/reward checks and the production build also
passed. This describes the focused validation, not an assertion that every
repository test passes; broader publication validation is recorded separately.

The catalogue builder extracts the current plain local GameData and preserves
source hashes. Request mapping was checked against the installed plain metadata
and native request builder without executing or modifying the native DLL:

- BattleControllerGuildRaidModule.SendBattleStartRequest: RVA `0x18615A0`.
- BattleDomainController.StartBattle: RVA `0x1D921F0`.
- BattleService.CreateBattleStartRequest: RVA `0xF91360`.
- BattleControllerGuildRaidModule.CalculateEarnedPoints: RVA `0x1861EF0`.
- BattleService.CreateBattleFinishRequest: RVA `0xF91D30`.

These RVAs belong to the audited GameAssembly SHA-256
`be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`;
they are source evidence, not a promise that another installed build has the
same layout. Private account captures and replay journals are not published.
