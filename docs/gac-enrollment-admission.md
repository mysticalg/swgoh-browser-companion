# Grand Arena enrollment admission

This adapter is deliberately read-only. It parses the native type-10
`GameEvent` response, evaluates the event's `EntryCategoryAllowed` against the
fresh authoritative roster/profile, and builds (but does not send) the native
`JoinTerritoryEvent` request.

## Native identity

The join request uses canonical `TerritoryTournamentEventStatusDO.EventInstanceID`
in field 1 and **GameEventType.TERRITORYTOURNAMENTEVENT (10)** in field 5.
The child `GameEventInstance.id` alone is not a valid request identity.
The client has `EventsDomainController.GenerateTerritoryMapStatusInstanceID(EventInstanceDO)`
and the existing territory scanner indexes instances as
`GameEvent.id + ":" + GameEventInstance.id`. The adapter therefore matches
status only by `eventId:instanceId`; it never falls back to the raw child ID.

The earlier implementation confused the service's player-event parameter (9)
with the serialized game-event field (10). The original method body explicitly
calls a converter. The join button also passes the status object's identity,
rather than the child instance ID. See [the native wire audit](gac-enrollment-wire-audit.md).

## Admission rules

Grand Arena first requires **player level 85**. The recovered native requirement
`feature-unlock-territorytournament-table` contains
`PLAYERLEVELMINREQUIREMENT` (type 20) with value 85. Its separate `-show`
requirement uses `GRANDARENAEVENTACTIVE` (type 69), so an active event can be
visible below the account's enrollment unlock. The helper checks the held
profile/native Player level before event queries, enrollment or defense saves;
an unknown level is held for review. This does not replay an earlier rejected
enrollment or change its journal.

An active, explicitly unlocked instance with `joined=false`, an open save deadline, and
fresh criteria satisfied is eligible for one owner-queue join even when the
status response contains no row. Missing status is expected before enrollment;
it is not proof of a closed event. A status row, when present, is authoritative
for joined state, current match, setup phase, and match deadline. An instance
that says it is joined while its canonical status is absent is held for
reconciliation. An omitted event status uses the protobuf's locked default (1).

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

