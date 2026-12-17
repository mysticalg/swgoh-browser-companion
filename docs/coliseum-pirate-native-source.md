# Pirate AT-ST source scope

The Pirate extension retains the existing compiled decoder version
`0.41.1:e3_sd4ruRxmH3SwIiNsItA`. It independently qualifies public native
GameData `0.41.1:HdwLXnhHTQe6QiaNjrzxkA`, segment
`TqF5zd6mRBOD1rFvJr17ZQ`; it does not alias that revision to the earlier
Dryax/Terentatek revisions.

The deterministic gzip proof contains 33 ability payload hashes and 667
reachable effect payload hashes, all ranks of the owned Moroff/four-loan
party, twelve native mission/cap rows, targeting comparisons and exact
float32 Era/relic delta tables. Full Era and four loaned UnitDefs match the
previous native source. All six owned Moroff definitions, 21 skills, 40
loan skill recipe thresholds and stat contributions for 130 referenced
equipment IDs were compared. Empty equipment sentinel9999 has no stat contribution and is
absent from the compact calculator.

Current native `uniqueability_pirateatst01_coliseum_SOE_handler` has three
children, rather than the compiled five. The extension executes that exact
current handler on a copied catalogue. It removes the two obsolete Mon
Mothma children; it does not waive their hashes or alter other modes.

Public cache file SHA256 values, in mask order:

- `00000000001FFFFF`: `79da58b418d528698072444165b1f746793061b5740700a36c1d9b0b1f680958`
- `0000003000000000`: `3e56d4a405527781db8a0f21b7e1791d82d8c4b77fa576c6ceb4c65d559a3c38`
- `0004000FFFE00000`: `46631e5247c4c11e9ba604203eadcaae649987b19962f9dffd2f28c18705ac17`
- `001BFFC000000000`: `1a0b37bcd6275ff320d01c5b0219b894d689cc952bb3a38a978052a6256ea793`

## Native primitives

These are static installed-file inspections, with no game process access.
RVAs are for the pinned 0.41.1 GameAssembly used by the other combat modules.

- Common `ApplyToValidTargets13DE638..13DE741` applies contextual filtering
  before the concrete tag module. Type6 now admits that existing common path.
- `BlackboardLoop13D6BC0` reads each target's board value, calculates the
  float32 contextual/additive step, checks `Mathf.Approximately(step,0)`,
  floors `value/step`, and caps the result at100. The cap is initialized at
  `GameConstants125B829`. Negative results execute no iterations and retain
  their native numeric result. Each iteration creates a fresh context at
  `13D6EDA..13D6EF6`; its child modules share that iteration's context.
  The concrete loop ignores chance failures; its common base still consumes
  the chance draws. Children use the ordinary triggered selection path.
- Damage `13DA071..13DA0D8` separately selects source(bit35) and stat
  attacker(bit36). Pirate's source override is admitted only for fixed,
  untyped percentage damage with counterattacks and health steal disabled.
  Creator attribution does not import creator stats. Native damage records
  use the stat attacker (`13DA7F4`); damage callbacks/statistics use the source
  (`13DA835`). Other override combinations remain rejected.

## Entry boundary

Native mission displayable enemy IDs bind DIFF01..11 to
`PVE_PIRATEATST:COLISEUM_NORMAL`. DIFF12 advertises the distinct ENDLESS
definition and remains ineligible before entry. Static qualification alone
does not establish an executed battle or an earned score. Actual BattleStart
definitions and replacement stats must pass the existing fresh NPC guards;
combat, records, terminal state and score still require real execution.
No snapshot or battle RPC is made by qualification.


The root `char_veh_atst_pirate_pre` CharacterFsm/component was selected by
its exact bundle container GameObject, independently of the embedded
ATSTBrain and projectile FSMs. Its death states, transitions, initial timing
and suppression match the verified Zam baseline in both cached revisions:
`ce7457d8f9b1bb3063a830d8c107cb32708ffe3c9c9f0e58994b85fb43743c86`
and `bc7a926c018b4f984cc8a6ef9aefd3ab0d9f4a689d4885aabad241f157bd18c5`.
This admits the existing intentional renderer-free wait profile; it does not
claim that a live game renderer or a future prefab revision was inspected.


The current Overcharge definition, all six ordered stat groups, tier-capacity
table and Era mapping exactly match the retained catalogue. Pirate binds the
full catalogue SHA256 `a1ebe547160d63520535b0667bf5b491a5c258f79fee80d9af43f7201283f2f5`
to its own metadata/segment receipt before resolving held Overcharge levels.
The old metadata identity is preserved for the old source scope.


The returned native tier4 NPC actually references `unit.char_atst_boss_pre`.
Both audited revisions retain identical root death states/transitions and
fade time, but their initial `DeathDissolveWait` is1.5 seconds. The runtime
uses that exact per-prefab value, rather than the humanoid .15 default.
See `evidence/coliseum-pirate-actual-death-assets.json`. The enemy-only tier4
fixture replaces the NPC instance ID and retains no owned/account/session
inputs. Its complete synthetic-party regression executes native scoring and
terminal-state logic without any result submission.
