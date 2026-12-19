# Per-account native daily reset source

`helper/daily_reset.py` replaces reset-hour guesses with metadata derived only
from the held native per-account challenge reset. It performs no RPC, refresh,
account switch, background timer, game action or disk/history read.

## Verified owning source

The existing native flow in `helper/protocol.py` obtains decoded GetInitialData:

- Initial field2 contains native Player; its field19 is the account's ally code.
- Original `Protos/InitialDataResponse.cs` field22 is `challenge_reset_time`
  (`ChallengeResetTime`, offset0x78). It is the primary account reset boundary,
  including when all Daily challenge records have been claimed or removed.
  `ChallengeUpdate.cs` also declares `challenge_reset_time` at field2, while
  `ChallengeDomainController` exposes `DailyResetTimestamp`. This implementation
  reads only the original held InitialDataResponse value; it does not guess an
  update message's identity from arbitrary response fields.
- Initial repeated field21 contains challenge records. Record field1 is the
  challenge ID and field5 is its expiry timestamp.
- `helper/activities.py:daily_tasks` identifies actual Daily records through
  `DATA['challenges'][id]['type'] == 1`, using the held native
  `helper/activity-catalogue.json.gz` metadata. Other types include Episode/event
  objectives and cannot establish a daily reset. Known Daily record expirations
  are a fallback only when the explicit native reset is absent or unusable.

The old reset block scanned **all** initial21 expiries, chose the earliest
nearby one, then guessed a universal06:00UTC boundary. That can substitute a
nearby Episode expiry for an account's actual daily window. The new helper
never derives a reset from unrelated objective expiry, a local clock hour,
timezone, claimed state, last-run time or an old public `dailyResetAt` value.
Replacing the old protocol/UI block belongs to the primary owner.

## API and returned fields

```python
from daily_reset import daily_reset_metadata, attach, reconcile_cached

metadata = daily_reset_metadata(initial, confirmed_server_time, catalogue=None)
attach(initial, profile, catalogue=None)  # Mutates/returns this public profile.

# Caller holds the existing state lock; no extra poll or account/session call.
counts = reconcile_cached(state, catalogue=None)
```

`catalogue` may be the full existing activity DATA dictionary or its challenges
mapping. The default reuses `activities.DATA`; it does not create another
catalogue fetch. Explicit fixtures do not import that module.

Every result contains:

| Field | Verified evidence | Missing/mismatched evidence |
| --- | --- | --- |
| `dailyResetAt` | Native epoch seconds, preserving any millisecond fraction | `None` |
| `dailyResetVerified` | `True` | `False` |
| `dailyResetSource` | `native-challenge-reset-time`, or fallback `native-daily-challenge-expiry` | `unknown` |
| `dailyResetQuestIds` | Sorted unique Daily IDs supporting the selected boundary | Empty list |
| `dailyResetReason` | `None` | Bounded reason such as missing server time, identity mismatch or no active native Daily expiry |

Only strict numeric, finite, positive second/millisecond epochs are accepted.
The source expiry must be strictly after the corresponding confirmed server
time and no more than48 hours away. The earliest qualifying **Daily** boundary
is selected. Claimed Daily records still identify their native daily window;
they are not ignored merely because their reward has been claimed. Expired,
zero, absent, malformed or distant expiries are not rolled forward to another
day. Unknown catalogue IDs/types are ignored. The8192-record bound fails to
unknown instead of interpreting only part of a list.

`daily_reset_metadata` interprets an observation without an expected public
account identity. `attach` adds the required pairing check: native Player19 must
match `profile.allyCode`, and `profile.serverTime` must be present. It never uses
`syncedAt` or the local wall clock to fabricate a source time. Existing guessed
timestamps, source strings or even pre-existing verified flags are overwritten
with unknown unless that native evidence is available. Other public profile
fields, native initial data and catalogue data are left unchanged.

## Cached reconciliation

`reconcile_cached` operates only on existing
`state['_accountInspection'][allyCode]['initial'/'profile'/'rendered']` records
and the existing current `state['profile']`. The cache key, profile account and
native Player19 must agree. Rendered/current profiles additionally require the
same account and snapshotRevision as the paired cached profile. When both old
profiles omit a revision, their held cache account/native pairing is still
required; a revision present on only one side is a mismatch.

Each target's own serverTime is checked, so an expiry that has passed for a newer
current/rendered clock cannot be rearmed from an older cached clock. Mismatched
or unavailable evidence clears only the reset metadata to unknown. Repeated
references to the same profile object are patched once. Diagnostics lists are
copied rather than shared between profiles. The return counts are `profiles`,
`verified` and `unknown`; they do not represent game progress.

The function does not alter raw native observations, account identity,
snapshotRevision, balances, actor selection, sessions, busy status or runner
state. It creates no new accounts. The primary feed integration remains
responsible for carrying these fields to existing multi-account cards and for
strictly requiring `dailyResetVerified is True` plus this known native source.
Frontend expiry must become unknown/expired until fresh authoritative data is
already available; it must not guess a new UTC boundary or make another poll.

## Verification

```powershell
python -m unittest discover -s tests -p test_daily_reset.py -v
```

Tests use synthetic native protobuf records only. They cover distinct06:00 and
23:00 account boundaries, the reported19h22m case with a closer Episode expiry,
seconds/milliseconds, claimed/duplicate records,48-hour limits, malformed data,
unknown evidence, account/revision mismatches, clearing old guessed verified
flags, held-catalogue reuse and read-only native/cache reconciliation. No live
account snapshot, history, RPC or account job is touched.
