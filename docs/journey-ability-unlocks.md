# Fresh native ability unlock and grant state

Build0.41.1, data version `0.41.1:e3_sd4ruRxmH3SwIiNsItA`.
Static source inspection and ordinary Python models only; no account action,
native machine-code execution, upgrade or battle result submission.

`helper/journey_ability_unlocks.py` models UnitDO.IsAbilityUnlocked1075730:

1. A nonempty UnlockRecipeId requires PurchasedAbilityIds to contain the
   **ability definition ID**, not the recipe ID.
2. Required gear tier must be <= UnitDO.CurrentTier+D1.
3. Required relic tier must be <= RelicDO+18, or native0 if RelicDO is null.
4. Required rarity must be <= **UnitDefinition.CurrentRarity+C5**; native
   definition rarity0 bypasses this one comparison.
5. FindSkillByAbilityID107E6E0 returning null bypasses the skill requirement
   at1075856. A mapping that exists but whose skill is absent uses native
   tier **-1** (10757D7), then compares the signed Int16 required skill tier
   at107585A–1075860. Unknown mapping is not the same as actual null mapping.

Protocol gear/relic ordinals must be translated to native values. Protocol
gear1..20 maps to native0..19; relic1..52 maps to native0..51. Protocol rarity
1..7 is unchanged and NOSTAR8 maps to native0. Protocol UnitDef.unitClass
field70 STANDARD6/COMMANDER7 maps to native0/1, not an unverified ordinal.

The matched raw unit definitions have Zam's basic, two specials, leader and
unique reference requirements gear1, relic1, rarity1, skill-1, empty recipe.
After translation a genuinely missing mapped skill (-1) satisfies that base
reference without a level/skill upgrade. No character-level or player/NPC
branch exists in this predicate. This does not bypass any other effect or
encounter prerequisite.

## Fresh context defaults and mission grant provenance

AbilityContext constructor1717450 writes HasBeenGranted=true at171753E,
cooldown0 at171754B. SkillTier starts at CLRzero and is written at17178AE
only when the matching owned skill exists. Thus missing skill has **context
tier0**, different from the unlock predicate's missing-skill -1. This is the
same constructor for player and opponent; it is valid only after actual
ability construction and before opening effects/saved-state restoration.

BattleUnitController.Initialize1C40540 later replaces HasBeenGranted at
1C4183B: a context whose actual AbilityDO reference appears in the supplied
grantedAbilities list is false, otherwise true. AbilityDO has no Equals
override in the addressed metadata. Definition IDs alone must not conflate
different native reference objects. The helper takes explicit provenance keys;
an independently proven empty list avoids that ambiguity.

That list is **not** simply BattleData.grantedAbilities. AssignSquad1D7EB00
calls GetAllGrantedAbilitiesForUnit1D855A0 at1D7ED6F and passes its return as
Initialize's grantedAbilities at1D7EFBE. The collector scans the player squad
and opponent encounter squads' UnitDO.GrantedAbilities+98, applies actual
GrantedAbilityDO.IsGrantedToTarget1433B60 and deduplicates resulting abilities.
PvE module GetAbilitiesForUnit1992250 separately evaluates current encounter
grants and provides them as **additionalAbilities**, a different argument.

Ordinary UnitDO.Factory.Get(UnitDefinition...)1076F60 reads definition grants
+F0 at1077CF5, creates unit grants +98 at1077D28 and copies **every** entry's
Ability+18, target rule+20 and FromLeader+51 at1077DEE–1077E02 before appending.
No owned skill/unlock predicate filters that append. Subsequent source skill
progression affects skill state, not membership. Proto UnitDO.Factory.Get(Unit)
1079660 calls this constructor at1079913 and does not overwrite +98 afterward.
Replacement/copy path1078550 likewise copies definition grants unfiltered at
107930A–1079488. Therefore verified-empty definition grant graphs for **all**
participating source units establish an empty collector; an empty mission
grant array alone does not.

Parent integration separately audits UnitDefinition.Factory.AddGrantedAbilities
1082020 and preserves actual root-effect grant metadata. Nonempty/unknown
grants and post-encounter cooldown/grant changes remain guarded until their
actual rules are implemented. Ten focused Python regressions cover enum
translation, signed narrowing, all unlock gates, null versus missing skill,
Zam's actual base reference and fresh reference-identity grant handling.

`journey_ability_grants.py` now implements that independently proven empty
ordinary collector case over every player and every encounter source unit.
It examines each referenced ability's BASE direct effects only, as the native
definition factory does; tier-specific and nested children do not populate
this definition list. Nonempty direct GRANT_ABILITY, missing base metadata or
inherited sources cannot establish emptiness. `from_native_inputs` uses that
proof for fresh special HasBeenGranted=true; other cases remain unknown and
blocked. Mission additional-ability construction remains separately guarded.
Five native-input tests exercise actual matched Zam requirements without
buying an upgrade, including real missing-skill versus recipe/gear/relic/
rarity gates and retained packet fields. Constructed context cooldown0 is a
constructor observation, not proof that later unique opening/tag/saved-state
initialization has left every final cooldown at zero.

## Ordinary unique and contract opening activation

Native AbilityTypeEnum is ACTIVATED0, PASSIVE1, REINFORCEMENT2,
ACTIVATED_ALLY_SELECT3, HARDWARE4. Protocol values are7..11 respectively.
There is **no separate native CONTRACT execution type**. In the matched data,
both `uniqueability_zamwesell01` and `contractability_zamwesell01` are protocol
PASSIVE8 and appear in UnitDefinition's ordinary unique-reference list.

GetUnlockedUniqueAbilities iterator107BA90 traverses UnitDO.UniqueAbilities+68
at107BB8B. It tests each reference with IsAbilityUnlocked1075730 at107BC04,
yielding those that pass; afterward it also yields equipment-set type2
abilities. This iterator has no owner, squad role or contract-tag filter.
Additional equipment abilities require their actual source state, not an
assumed empty list.

Unit.Initialize constructs each returned unique AbilityContext at1C41B34,
applies actual saved cooldown state through OverrideWithAbilityState1C433C0
at1C41B45 and appends the context to `_uniqueAbilityContexts+110` at1C41BA5.
There is no squad role gate around that unique loop. The separate leader
context handling is not a filter for these entries.

ApplyUniqueAbilities1C434D0 unconditionally traverses that ordered unique list.
For each it obtains a controller, initializes moveType6 with the existing
context and unique flag=true at1C4369C, calls SelectUnitsForAbility1C48B20 at
1C436AA, executes the controller18D1F20 at1C436BF, then records it in the owner
side's leader/unique controller list. The method has **no** additional cooldown,
HasBeenGranted, ability-type, contract-tag, owner or squad-role predicate.
Those opening roots must execute; inactive trigger children are not a reason
to omit their listener installation.

Zam's ordinary unique has no top-level trigger in its base data. It installs a
scoundrel marker, queries applicable allied roles and applies context-derived
offense/health/protection modifiers. Her contract also has no top-level
trigger: its base roots reset the tagged ability cooldown and install a
self listener for protocol condition28 `contract_reward`, expiring on
`zamwesell_contract_marker_10`. The payout children stay dormant until a real
matching condition fires. No contract completion is inferred from a solo
squad, from constructing this listener or from the ability's display label.

## Actual leader versus normal role

BattleLeaderAbilityController.SetupUnitLeaderAbilities1AE16A0 admits native
SquadUnitType **LEADER0 and SUPPORT1** at1AE184B–1AE185B and then requires
IsAbilityUnlocked at1AE187F. DEFAULT2 is excluded. Calling a role1 unit
"nonleader" would incorrectly suppress its native leader ability.

Protocol SquadUnitType ordinals differ: DEFAULT1 is nativeDEFAULT2, LEADER2
is nativeLEADER0, COMMANDER3 is nativeCOMMANDER3, SUPPORT4 is nativeSUPPORT1,
REINFORCEMENT5 is nativeREINFORCEMENT4. Unit.Initialize copies the actual
SquadCellDO role directly to its role148 at1C40A57. A genuine DEFAULT2 unit
still receives all unlocked uniques/contracts. Whether a particular battle
entry permits a solo default-role formation is a separate packet/formation
prerequisite; the passive source alone does not establish that admission.

## Unique stat queries and maximum-pool changes

Keep native stat ordinals distinct from the protocol/stat-catalogue ordinals:

| Effect parameter | Native UnitStatEnum | Runtime protocol UnitStat |
|---|---:|---:|
| MAX_HEALTH | 1 | 1 |
| ATTACK_DAMAGE | 6 | 6 |
| ABILITY_POWER | 7 | 7 |
| MAX_SHIELD | 25 | 28 |

In particular native28 is attack critical additive percentage, not maximum
protection. EffectDefinition.Factory10573B0 parses parameters into its
BattleEffectTypeDO.Stat byte, storing it at10584A3. Native effectType4 is
MODIFY_STAT (protocol8); QUERY_STAT is native11 (protocol12).

QueryStatModule.ApplyToTargets13E53A0 is **generic**, not offense-only. For each
target, failed chance produces0 (13E555A–13E555C). Otherwise it reads the
definition's Stat byte+21 (13E5578), and any nonzero stat calls the target's
GetStatValue1C3EE20 with bypassStatOverride=false (13E5587–13E5594). Undefined
stat0 also yields0. The float result is stored in the context per target at
13E55E5; no integer cast is applied to this query. Therefore correctly mapped
maximum-health/protection queries are native paths, subject to the actual
stat calculator and its dependencies being supported.

Zam's role counters are ordinary QueryCount protocol11; the base no-flag path
stores one per nonfailed selected target and zero on failed chance. Subsequent
native context aggregation provides the count. Do not replace the actual
target filters or active scoundrel marker by the whole squad size. Its
MODIFY_STAT context-multiplier roots need actual stat queries/contributions,
including the derived offense and maximum-pool behavior.

Maximum-pool maintenance belongs to BattlePersistentEffectsController:

- AddPersistentEffect1AE8BF0 captures old HP percentage and old total shield
  maximum before insertion. Old shield total is trunc(native stat25) plus
  the bonus-shield MaxAmount sum (1AE9084–1AE908C).
- Its final callbacks run ResolveModifiedHealth1AEF380 at1AE9D11, then
  ResolveModifiedShield1AEF600 at1AE9D24, after insertion/tag callbacks.
- HandleEffectRemoved1AEE910 runs those same handlers at1AEEEC7 and1AEEEDD,
  after removal/tag callbacks, using the supplied old snapshots.

Both handlers require native effectType4 MODIFY_STAT. Health responds to
native stat1; protection responds to native stat25. They also handle MASTERY61
only when the actual mastery contribution to that pool is nonzero (queried
via103EC90, compared with the original approximate-zero helper). Other stats
do not enter these pool updates. Mastery itself remains a separate supported
input requirement, not an inferred contribution.

ResolveModifiedHealth1AEF380 re-queries current HP percentage and current
truncated maximum after the modifier and callbacks. It computes the positive
fraction `(oldPercent-currentPercent)/100`, clamped between0 and the actual
maximum-health-limit fraction (default1.0), then uses the native rounding
helper on `truncatedNewMaximum*fraction`. It calls ApplyHeal1C4A300 at1AEF5D0
with the persistent effect's actual creator/source/moveType, zero shield,
UI/VFX off, trackHealingStat=false and resolveHealTriggers=false. Even a zero
request follows the native ApplyHeal admission/callback path. Replacing this
with a direct raw-HP assignment would omit native behavior.

ResolveModifiedShield1AEF600 computes `newTotalShieldMax-oldTotalShieldMax`
at1AEF730–1AEF733 and calls UpdateHealth1C4ABB0 with HP delta0. New total is
trunc(new native stat25) plus the **bonus maximum sum**, not current permanent
protection. The MaxBonusShield summation1D7BF40 visits every Shield.MaxAmount+1C.
With no bonus shield entries, this reduces to trunc(new25)-trunc(old25),
preserving absolute missing protection through the normal UpdateHealth path.
The native config flag at context1F0+228 changes UI messaging for a negative
modifier; it does not remove the pool update. Bonus-shield/lifecycle behavior
must be admitted separately before claiming the general path is supported.

All statements above are static source results; there was no new original
native execution comparison or live quest-counter advancement in this audit.

## Fresh special-context list and move indices

The base special list is not globally sorted. Ordinary UnitDO.Factory1076F60
enumerates UnitDefinition.LimitBreaks+D0 and appends cloned AbilityDO references
to UnitDO.LimitBreakAbilities+60 in that order (1077758–10778EB).
GetUnlockedLimitBreakAbilities iterator107B3F0 yields those references in order
after IsAbilityUnlocked1075730 at107B564, then yields equipment-set type3
abilities. These additional entries require actual equipment metadata.

BattleUnitController.Initialize composes its original special list as follows:

1. Materialize the unlocked limit-break iterator (1C4127B–1C412BB).
2. Sort only the supplied `grantedAbilities` argument+198 at1C4135E, then
   append it at the base list's existing count through InsertRange1C4138F.
3. Enumerate `additionalAbilities` argument+1A0. Native PASSIVE1/HARDWARE4
   entries go to the unique list; all other entries append to the special
   list (1C41551–1C415B3), preserving their enumeration order.
4. Enumerate this combined list unchanged to construct special AbilityContexts
   +100 (1C41670–1C418E4). Runtime move indices refer to this original list,
   before AI eligibility/force filtering.

The grant comparator `<>c.<Initialize>b__328_2`1D79FE0 compares only signed
AbilityDefinition.GrantedDisplayPriority+1C **ascending**, returning0 on equal
priority. There is no ID tie-breaker. Sort37995D0 is the native List.Sort path;
equal priorities cannot be assumed globally stable. A supported nonempty
grant path must use its actual source sorting behavior or a real supplied
ordered checkpoint. If all actual equipment/grant/mission additions are
proven empty, definition special-reference order after unlock filtering is
the exact native original-context order and needs no grant-sort approximation.
