# Current Era units in standard squads

Standard campaign, challenge and repeatable quest campaign squads now exclude
the active Era's release categories, using the account's native Era identifier
and the unit catalogue. Explicit Era-exclusive entries retain their own rules.
Shared entry metadata is not mutated. Past Era units are not blanket excluded.

Live investigation on Brill found a Light Side 1-F entry rejected with code 9
when Moroff was selected. Removing current Era units produced an accepted
five-character squad of Old Ben, Jedi Knight Anakin, Ahsoka Tano, Luke Skywalker
and Greef Karga. No borrowed support was supplied. The final account read saved
that exact mission at progress 7 (three stars). This used the user-authorized
client-reported campaign outcome, not the unfinished native combat simulator.

Regression checks cover selection, Era-exclusive preservation and immutable
catalogue entries. A focused campaign node option also restricts probes to the
named mission and rejects unknown nodes.

## Follow-up Smart Complete run

The updated running helper completed Brill's selected campaign/quest/daily run
without a top-level error. Its initial campaign stage recorded 22 battle starts,
92 SIMs and 450 crystals spent. Brill advanced from level 33 to 36. This
continuation retained 600 of the original 750-crystal allowance after an earlier
150 spend; cumulative test spending is therefore 600, with 150 still available.
The next Regular/Mod refills cost 100 and Cantina 200, above the configured
50/100 per-refill caps, so they were skipped.

Server-confirmed claims included the Hard Battles, Challenges, Coliseum and
Shipments dailies and several Journey objectives. The bounded data-card handler
purchased 11 cards for 2,750 ally points and zero crystals; its saved objective
advanced 39 to 58 against a target of 50 and was subsequently claimed (final
counter 60). This is now live evidence for that handler, beyond its earlier tests.

The final cached account had no ready unclaimed quests. Era Arena remained on
cooldown, leaving that daily and the aggregate daily objective unfinished.
Episode squad objectives remained at zero because no affordable eligible route
remained; Moroff shard gates and unimplemented Era-level upgrade logic also
remain. This run does not establish completion of all Character/Episode quests
or authentic native encounter simulation. Detailed local receipts are retained
in work/validation/brill-era-squad-smart-live-20261211.json.
