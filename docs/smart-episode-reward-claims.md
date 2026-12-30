# Episode reward pickup on every Smart run

Every outer Smart Complete run requests a final free-track Episode reward
sweep. This applies to individual, selected-alt and all-alt runs, including
accounts added later and saved activity selections that omit Free rewards,
Quests or Dailies. Nested quest passes leave this work to the outer owner.

The sweep runs after the final native account update and after the existing
final daily reward pickup. It therefore sees points earned by late farming,
quest claims, solo-event clears and final daily claims. It uses the existing
active Episode catalogue and genuine rank threshold IDs, excludes already
claimed ranks, and lets the existing free-claim planner recheck readiness.
The scope is the free Episode reward track.

Each accepted batch is followed by a native account checkpoint. The Episode
identity and saved regular-claim IDs must match the accepted claims. New
thresholds seen in that native checkpoint can be collected in a bounded follow-up
pass. A reward already attempted in this final sweep is never submitted again.
Declined, unverified, lost or unsaved claims produce an incomplete result;
uncertain account state defers further mutations. A controlled daily-reset stop
keeps its existing reset notice and does not replay previous-period actions.

Normal runs with no newly ready rewards retain the initial/final two-read
policy. Runs that claim rewards after the final update add a bounded
`episodeRewardSnapshots` checkpoint, included in the shared expected-snapshot
count. This preserves daily completion and account-reconciliation checks.
Actual grants are merged into the root reward totals once, and claims cost no
crystals or Episode Points.

Results include `episodeRewardPickup` and `episodeRewardProof`: verified native
Episode ID, current points, saved regular rank IDs and any unlocked rewards
remaining. Missing active Episode data or incomplete verification cannot be
reported as full success. Expired Episodes are not claimed.

Coverage in `tests/test_smart_episode_claims.py` includes 33 actual Smart calls
against synthetic servers across 11 account IDs, all 50 tiers, no Free/Quests
selection, points first visible in snapshot two, points from final daily pickup,
repeated runs, declined/lost/unsaved claims, an uncertain account and expired
Episodes. These fixtures are separate from live account verification.
