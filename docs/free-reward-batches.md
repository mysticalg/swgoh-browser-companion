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
