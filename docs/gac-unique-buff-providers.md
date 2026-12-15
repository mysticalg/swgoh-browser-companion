# Native rare-buff providers

`gac_unique_buff_providers` is data and locked-skill admission only. It does not
send combat, manufacture counts, or assert the server's Unique Buffs achievement
criterion. A caller must separately prove native frozen unused roster admission,
perform the selected activity, and compare the exact saved quest counter.

The catalogue pins SHA-256 hashes of the recovered version-matched `ability.json`,
`effect.json`, `skill.json` and existing compact unit/ability/skill ownership data.
Its generator selects only direct, positively classified self/friendly effects
from two active special abilities at every native skill tier0–7:

- Admiral Ackbar, `specialability_admiralackbar02` / `specialskill_ADMIRALACKBAR02`:
  Tactical Genius carries actual `special_buff` plus `tactical_genius`, `buff`,
  `countable_buff` and `clearable_buff` tags, targeting friendly units. The native
  ability's trigger conditions remain explicit evidence, not a guaranteed cast.
- Darth Vader, `specialability_vader03` / `specialskill_VADER03`: Merciless
  Massacre's direct attack modifier carries actual `countable_special_buff`,
  `vader_merciless_buff`, `featcounter_vader_merciless_buff` and `buff` tags on self.

No `featcounter_unique_buffs` tag is introduced. Passive/leader, enemy, unproven
reference-chain, creator-override and conditional-context providers are excluded.
Native effect trigger/expiration conditions are retained; provider classification
does not assert that they executed during a battle.

`DATA` maps actual rare classification tags to provider records. `PROVIDERS`
exposes the unique records, `ACTUAL_TAGS` the classifications, `tags_for` exact
primary effect tags at a supported locked tier, and `eligible` requires the exact
unit's frozen native skill tier. `PROVENANCE` exposes source hashes and limits.

The recovered native `BattleStatController.BattleEffectExecuted` at RVA1C2F770
adds each descriptive effect tag's qualified target count; it does not require a
`featcounter_` prefix. The counter is recorded before `ApplyToTargets`, so it is
not proof of successful application. See [execution-derived counters](journey-criteria.md).
This explains why real non-prefixed tags are retained without claiming their
relationship to a particular server-side achievement.
