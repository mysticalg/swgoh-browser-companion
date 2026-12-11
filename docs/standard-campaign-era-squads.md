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
