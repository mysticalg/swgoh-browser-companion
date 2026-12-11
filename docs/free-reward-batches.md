# Free reward and inbox claim groups

The combined Free rewards and inbox routine sends up to 20 distinct ready
claims before one account verification read. ChallengeRpc.ClaimChallenge,
calendars, inbox messages and other singular-ID APIs retain individual requests;
their payloads are not concatenated into an unsupported bulk request. Saga's
native repeated-ID API continues to accept up to 50 ready quests in one request.

Every selected claim still comes from the native free/entitlement plan. Only one
attempt is made for each ready offer key in a run, so a first-free pack is never
repeated after its price changes. Refreshing after each group discovers newly
unlocked rewards and verifies every individual claimed flag. A timeout stops
further claims, reconciles prior responses once, and never replays the request.
Reward quantities are summed from receipts without duplication; when all
receipts lack known item fields, a verified inventory increase is attributed to
the group once rather than copied onto every item.

The dedicated Inbox action already uses initial/final reads around its individual
UpdateInbox requests. This change brings the combined routine into line with
that behavior. Constructed tests cover twelve singular claims with two total
reads, the 20-claim boundary, stalled flags, timeout stopping, native Saga bulk
claims, free-offer checks and existing inbox verification.

## Store visibility gates and live verification (11 December 2026)

Previously the planner excluded every StoreItem.show_requirement. That hid
eligible gifts and calendar unlock offers in Featured/Era store data. The planner
now evaluates verified inclusive player-level minimum/maximum gates, active
calendar presence (including a negated not-yet-active gate), and account Episode
Pass/Pass Plus flags. Unknown gates and unknown OR expressions remain excluded.
Subscription, real-money, dynamic-price and webstore offers remain excluded;
only an explicit FREE-currency offer at zero price can generate BuyItem.
Cascading packs still select only the current unlocked step, and each store key
is attempted once per run. Calendar unlocks are followed by the newly available
calendar claim in a later verified batch.

Original client RequirementController methods checked: player-level minimum
0x1A5E910 (`setge`), maximum 0x1A5E960 (`setle`), Episode Pass 0x1A649C0
and Pass Plus 0x1A649F0. Protocol fields: StoreItem.show_requirement 31,
RequirementItem.type/value/negate 1/3/5, EpisodeStatus flags 4/5, DailyLogin.id 9.

Live helper run verified 54 claims across six saved accounts: Brill 10,
Doughpot 7, HandoCumriseian 14, HandSolo 9, Shahnit 7, Wonky 7. These include
store offers, newly unlocked calendar rewards and ready objectives, not 54
unique store packs. No paid offer was requested. Receipts include 300 crystals
for Brill, 200 for Hando and 300 for HandSolo. Some receipt fields (including
energy/calendar updates) are still disclosed as unparsed; their quantities are
not inferred from previews. This is evidence for the supported gates, not proof
that every possible native store requirement is implemented.

## Additional account-backed gates (11 December 2026)

Store visibility now also recognizes `PLAYERDAYSSINCERETURN` (protocol type
141) from `Player.returning_status.lapsed_duration_days`, and
`GALACTICBUNDLEREQUIREMENT` (type 95) from
`Player.galactic_bundle_purchased`. Both are evaluated locally from the same
account snapshot and honor native negation. Missing returning status, unknown
targets, recursive requirements and event/roster gates remain conservative and
are not treated as eligibility. Focused free-reward and cascading-offer tests
pass after this change.
