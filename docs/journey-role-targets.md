# Native leader and support targets

Preferred targeting and seeded effect qualification now support protocol selector9
LEADER /10 SUPPORT. Evaluate1C3441D..1C3443F tests the controller's native role148
against LEADER0 / SUPPORT1; public squad roles are LEADER2 / SUPPORT4. Default,
commander and reinforcement roles are distinct. Nothing is inferred from a name,
portrait, first slot, health or an ability's displayed leader skill.

## Cardinality and ordering

The native IsTargetLimitOne getter1059E30 dispatches through its table1059E58.
Entries for native selectors3..10 are true,false,true,true,true,true,false,true.
Thus LEADER8 stops after its first qualified match, while SUPPORT9 does not.
Both traverse the supplied candidate order after ordinary side, health, class,
category, persistent-tag and selected/self exclusions. Leader role reads also stop
at that first match. Support continues through all qualified candidates.

The existing unseeded ordinary role query path was corrected to the same first-
leader cardinality and explicit role validation. Seeded role effects reuse their
already-drawn module seed; these selectors consume no additional RNG. Player
planning uses the same read-only qualification and no execution-stream draws.

Unit-class data is now required only when the native rule actually supplies a
class filter, matching CanBeApplied105A195..105A1E6. The previous unconditional
class guard was too broad. Missing class still stops class-filtered rules, while
an empty class list never invents a classification. An obsolete negative Fulcrum
test was updated to check its real deployment requirement and a separate class-
filtered rule; a positive check preserves missing, unused class data unchanged.

## Evidence and limits

Darth Revan's original basic AI metadata prefers `target_leader_enemy`; the bound
adapter now chooses the supplied enemy leader without an external rule callback.
Its owner-AI seed/ally-choice draws are preserved; no target or battle stream is
consumed by this deterministic preference. This does not execute Revan's full
ability graph or establish full encounter support.

The original `query_is_jabba_my_leader` module executes using the actual allied
leader role and `selftag_jabbathehutt` category, excluding an enemy with the same
tag. Eight role checks cover first-match order, multiple support results, actual
GL/class exclusions, required/unused metadata, early role-read termination, actual
AI selection and original query execution. Summon operations remain guarded:
the supplied SUPPORT effect definitions are summon modules, not newly supported
summoning or event clears.

`verify_journey_module_selection_native.py` now also executes the unmodified
IsTargetLimitOne getter together with its jump table in the tool's own process.
All256 selector-byte inputs match the decoded table. Its10000 module-selection
comparisons still pass. The installed binary hash is checked; no game process is
read or modified. This is getter/RNG comparison, not whole role-filter parity.

No account counter was submitted or verified and no account resources were spent.
Full encounter readiness/result submission remain false while remaining mechanics,
initialization and verified records are implemented.
