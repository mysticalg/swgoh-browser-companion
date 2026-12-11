# Campaign battle and leveling batches

Campaign first clears now submit up to 20 already available battles before one
GetInitialData check, rather than reading the entire account after every finish.
Each battle still requires its separate BattleStart and BattleFinish requests.
The helper reserves the known energy cost locally and excludes attempted nodes
from further selection. It labels outcomes awaiting verification until the
batch read confirms each exact mission's saved three-star rating.

A read also occurs when no further known nodes are eligible, before buying
energy, at the end, or after a server rejection. New nodes are selected only
after their unlock appears in saved server state. Unknown outcomes stop further
submissions; a failed star check never silently becomes a successful clear.

Player-level SIM loops can use explicit same-level XP and inventory receipts
without a read after every request. They reconcile after ten receipt batches,
before a refill, and at the end. Level changes or incomplete receipts retain
the full-read path to obtain native unlocks and quest state. Final XP, currencies,
items and energy are checked against projected receipts. This is selective
refresh scheduling, not an unverified smaller server endpoint.

Minimum player-level quest requirements now also use up to 20 SIMs per request,
bounded by the quest run's SIM ceiling, owned energy and tickets. A batch may
pass a minimum-level target; the saved quest counter must still confirm it.
Smart Complete rechecks campaign eligibility after quest XP or roster upgrades
change the account, before optional farming, retaining the remaining crystal,
battle and SIM allowances from the initial campaign stage.

Complete all quests also handles first clears for exact linked campaign lessons
and native Fleet stage Normal/Hard objectives. It restricts those battles to
the quest's mission or stage and separately checks the quest counter. Saved
stars alone never prove a quest was completed. These paths use the existing
user-authorized client-reported campaign outcomes, not a turn-by-turn simulator.

Constructed regressions verify 12 battle pairs with one final check, the
20-battle boundary, stopping when a batch contains unconfirmed stars, unchanged
default refresh behavior in other modes, fewer same-level XP reads, unknown
receipt fallback, and XP mismatch detection. Live evidence is reported separately.
