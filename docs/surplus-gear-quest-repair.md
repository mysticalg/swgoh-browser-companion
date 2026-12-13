# Surplus-gear live-command failure investigation

## Evidence and attribution

The exact text `Live command could not be confirmed; refresh before continuing` originated in `live_controls.boundary`, which handles only explicitly queued `refresh` and `energy.refill` commands. It is not evidence that a `GuildRpc.DonateToExchangeDonationRequest` was sent. The enclosing complete-quests stage label identifies where the failure surfaced, not its native endpoint. The card alone cannot identify its account, command UUID/kind, timestamp or native cause. The later retained status evidence below establishes the account and queued command, while its inner failure cause remains unavailable. No live command or donation was replayed by this repair.

The source before this change discarded the underlying exception in the boundary catch. It also discarded a returned ambiguous manual-refill result when raising `costUnconfirmed`. The donation runner performed its first account snapshot outside its mutation catch, so a queued-command exception there could be displayed under the donation stage despite no donation request having been invoked.

A second concrete loading dependency exists: committed base `0f6230b1ec5cd2b30cf830855604af03cc9ffdcf` has no `energy_refills.manual_refill`, while `live_controls` imports that symbol. The primary owner's pending `helper/energy_refills.py` supplies it. This is a demonstrable base-version dependency, not proof that the retained historical failure was an ImportError. The boundary unit tests use an explicit mock implementation (`create=True`) and separately exercise the missing-import case.

## Retained account and command correlation

Primary supplied the redacted local diagnostic `quest-repair-context-redacted.json`, captured at **2026-12-13 14:00:51.601963 UTC**, from existing retained status without a game refresh. Only the following selected facts were transcribed; the private status, roster and balances were not copied into the repository.

| Fact | Retained value |
| --- | --- |
| Affected account | Doughpot Slimo, ally code `411234815` |
| Failed command ID | `3b4aa368d2094a398bdc6b144698c800` |
| Client request ID | `d8dee101-7fe5-4bfa-b568-8d12fcb330a1` |
| Kind and user-confirmed options | `energy.refill`, energy type `7` (Conquest), expected price `50` |
| Queued | 2026-12-13 13:48:49.131267 UTC |
| Worker started command | 2026-12-13 13:48:53.531959 UTC |
| Worker recorded failure | 2026-12-13 13:50:06.419038 UTC |
| Saved queue error | `Live command could not be confirmed; not retried` |
| Account snapshot time | 2026-12-13 13:48:56 UTC, before the command failure |

Doughpot's outer error is the reported `Pass 1: surplus-gear donation quests: Live command could not be confirmed...` text. Its retained `Surplus-gear donation quests` detail and nested `Pass 1` donation detail both report `donated=0`, `requests=0`, `error=null`, and a blocker: no active other-member request fits the remaining quest count, native donation cap and surplus owned gear after reservations. These are retained stage details, not a timestamped RPC trace. They support separating the queue failure from a donation mutation; they do not prove that a new donation inspection occurred at the command failure time.

The failed queue record has no `result`, inner request phase, native response code, transport classification or exception type. The retained `operationLog` is empty. Therefore the source of this error is now correlated to a **queued Conquest refill for Doughpot**, rather than a queued refresh or Shahnit's separate GAC error, but the evidence still does not establish whether the refill failed in import/planning, submission, response handling or post-write account verification. The elapsed duration is not evidence of a particular transport cause. Neither the stale account snapshot nor `crystalsSpent=0` in the enclosing run establishes that the queued refill spent nothing: the prior boundary dropped its unconfirmed result, and that snapshot predates failure.

No mutation retry follows from this correlation. An owner-controlled read must reconcile Doughpot's Conquest energy, crystal balance, current refill purchase count/price, saved donation quest counter/inventory and command outcome before any new explicitly authorized refill or donation. It cannot infer an exact historical debit from a current balance alone without a trustworthy before/after baseline.

## Repair behavior

- Failed queued commands retain command ID, account, kind, job ID, phase and observation timestamp, plus the safe native request name/code or transport classification when the underlying exception carries them. Exception messages, URLs, request bodies, auth values and arbitrary exception attributes are excluded.
- `refill-import` means no refill was invoked. `manual-refill` conservatively marks a mutation as possible; its swallowed inner phase is not guessed. `refill-reconciliation` retains bounded numeric result facts and requires reconciliation.
- An ambiguous refill is never replayed. Further queued refills for that account become blocked, and new refill commands require an explicit successful same-account refresh. Reusing the original request ID still returns the original command. Other accounts are independent. Queue records and uncertainty survive idle module reloads.
- Donation planning failures carry `planning-account-refresh` with `donationRequestSubmitted=false` and a safe nested live-command diagnostic, if present. They raise a bounded `DonationQuestError` carrying the diagnostic and also retain it on `session._last_quest_donation_failure` because a fresh profile may not exist to return safely.
- Request-list inspection failures return structured rows with no donation submission. Failures during submission or subsequent account verification retain the exact phase, whether a receipt returned, and the chosen gear/request/quantity, pre-donation gear quantity, wallet and saved quest counter. Existing paused-counter and request-identity guards continue to prevent replay.
- The ordinary successful donation path still requires exact inventory debit, no currency debit and saved quest advance; a receipt alone never establishes progress.

## Owner hooks and loading

Load `helper/quest_donation_diagnostics.py` together with changed `live_controls.py` and `questdonations.py`, at the normal idle boundary. Preserve the primary owner's pending `energy_refills.manual_refill`; do not replace it with the older committed base.

The primary owner should expose `DonationQuestError.diagnostic` (or `session._last_quest_donation_failure`) in the enclosing complete-quests structured detail. That hook belongs to owner-controlled orchestration and is intentionally not edited here. The queue's public command record already exposes its structured diagnostic.

For exact inner refill RPC attribution, `manual_refill` must preserve `rpc_diagnostics.failure_context(failure)` and its local submit-versus-verification phase in its returned result instead of swallowing them. This child does not own `helper/energy_refills.py`, so it cannot recover a cause that implementation has already discarded. Until that hook lands, the boundary reports `manual-refill`/`refill-reconciliation` and mutation uncertainty honestly.

## Verification and remaining live evidence

Offline regressions cover native refresh code retention, transport redaction, missing refill implementation before submission, preservation of an ambiguous refill result, deduplication, explicit refresh before another refill, account isolation, no-donation planning failures, read-only request-list failure, post-donation refresh failure baseline and no replay. Existing donation success/caps/reservations/inventory/wallet/counter checks and Guild tests remain covered.

No account mutation or live refresh was performed. Retained queue evidence now correlates Doughpot, the exact command and timestamps as above. Historical inner-cause diagnosis still requires an endpoint/phase/native-error record that the old boundary did not retain. Any owner-controlled next operation must first reconcile the account's saved inventory, balances, quest counter and queued command outcome. A donation or refill must not be repeated merely to obtain a better error.
