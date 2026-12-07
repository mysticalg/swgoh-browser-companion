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
