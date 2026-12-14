# Grand Arena enrollment admission

This adapter is deliberately read-only. It parses the native type-10
`GameEvent` response, evaluates the event's `EntryCategoryAllowed` against the
fresh authoritative roster/profile, and builds (but does not send) the native
`JoinTerritoryEvent` request.

## Native identity

The join request uses the raw child `GameEventInstance.id` in field 1 and
`PlayerEventType.TERRITORYTOURNAMENTEVENT` (9) in field 5. The saved
`TerritoryTournamentEventStatus.tournament_event_id` is different: the client
has `EventsDomainController.GenerateTerritoryMapStatusInstanceID(EventInstanceDO)`
and the existing territory scanner indexes instances as
`GameEvent.id + ":" + GameEventInstance.id`. The adapter therefore matches
status only by `eventId:instanceId`; it never falls back to the raw child ID.

## Admission rules

An active, unlocked instance with `joined=false`, an open save deadline, and
fresh criteria satisfied is eligible for one owner-queue join even when the
status response contains no row. Missing status is expected before enrollment;
it is not proof of a closed event. A status row, when present, is authoritative
for joined state, current match, setup phase, and match deadline. An instance
that says it is joined while its canonical status is absent is held for
reconciliation.

Category, rarity, level, tier, relic, mandatory-roster, quantity, and (when
fresh profile data contains it) Galactic Power requirements are checked. Mod,
ability, datacron, era, and unverified legend/big-unit restrictions are blocked
instead of guessed. No credentials, tokens, request envelopes, or account
identifiers are logged by this module.

## Owner-queue contract

The parent account queue must take a fresh session/profile snapshot, call
`assess`, send exactly one `join_request` only for `eligible=true` and
`action=join`, then refresh canonical status and the persisted defense layouts.
Rejected or ambiguous outcomes are reconciled before any retry. This module
does not enroll, save defenses, attack, spend currency, or claim quests itself.

