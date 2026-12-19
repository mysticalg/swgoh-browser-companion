# Native dispel groups and tag conditions

The engine now handles positive multi-tag dispel filters and native cross-group
ordering. Unresistable physical/special dispels are admitted while retaining
ordinary ability evasion. Resistible dispel without the unresistable flag and
fractional/contextual quota calculation remain guarded. Contextual and directed
conditional target filters are now admitted for dispels as described in
[journey-filtered-dispel.md](journey-filtered-dispel.md).

## Native selection and ordering

DispellModule13DC018..13DC06B selects INT_MAX for DISPELL_ALL, otherwise calculates
a quota. Unit.DispelEffect1C4D0A0 calls ClearEffects1AEA0F0. ClearEffects returns0
for a nonpositive quota; it snapshots matching instances from EffectGroups before
removing any, stopping collection when the quota is reached. Matching uses the
native positive-tag union. Empty filters match no instances.

BattleEffectTypeDictionary stores groups in a SortedList keyed by
BattleEffectTypeDO. CompareTo105C710 orders native effect type first. For equal
types, native stat bytes sort numerically except NONE0, which sorts last. The
Recovery field is not compared. Type and stat protocol IDs are translated before
sorting; protocol19/27, for example, do not have their native24/26 order.
Factory1058125..10584A6 retains parsed unit-stat names in this grouping key,
including MAX_HEALTH/MAX_SHIELD for grant-shield effects.

The selector preserves stored instance order within an equal group. Snapshot
selection happens before synchronous removal callbacks, so newly applied effects
are excluded. Removal still uses identity and the existing per-instance/final-tag
dispel and removal callback order. The returned count is the collected snapshot
size, as ClearEffects1AEA57C returns, even if a reaction already removed a later
selected instance.

## Evidence and boundaries

Nine focused checks cover multi-tag union, quota/type/stat ordering, same-group
instance order, bonus-shield grouping, empty filters, unsupported cases and
special evasion. The original Mara Jade clear-buff module executes through a
controlled root-module phase and removes five actual buffs previously applied
by complete original Anakin and Royal Guard ability graphs. They clear in native
stat-group order, despite opposite application order. Wampa's actual protection
grant remains because it has no matching clearable_buff tag. This is correct
filtering, not an unsuccessful dispel.

The original module is UNRESISTABLE with special apply type3. A separate test
gives the target sufficient native special evasion: it evades and retains its
buff without a resistance roll. Unresistable does not mean unavoidable.
The complete Mara Jade first special still has a separate
`generic_vulnerable_debuff_attack_mental` parameter blocker.

The Windows-only verifier checks the installed binary hash and executes the
unmodified original same-type comparator branch on65536 stat-byte pairs, with
zero differences. Its structures and executable copy belong to a separate local
process; no running game process is accessed. That comparison does not validate
the type-order helper, whole dispel execution or complete encounter parity.

These are offline original-module/component checks. No live account counter was
advanced and no account resources were spent. Full encounter readiness and
finish submission remain false. Matching unsupported persistent kinds still
stop because their removal callbacks are not implemented.


The expanded round regression checks also exposed and corrected an earlier
multi-rule-targeting regression: targetless scripted resolution belongs to the
explicit event-interpreter path and needs no unit-selection seed. Its round
notifications still finish, and full-encounter/result-submission guards remain
unchanged. Round and existing defense/dispel tests now run in release CI.
