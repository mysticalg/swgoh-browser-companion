# Additional character-quest effect mappings

The cached 0.41.1 ability/effect graph includes the following counters and owner paths. Source repository and SHA-256 values are retained in `work/quest-effect-owner-paths-20261212.json`. This is shipped-format game data mirrored by swgoh-utils, not a fresh network retrieval or a decompilation of the full turn simulator.

| Quest effect | Native counter tags submitted | Example ordinary owner |
|---|---|---|
| Outmaneuver | `featcounter_outmaneuver_buff` | Hondo |
| Demoralized | `demoralized_debuff`, `demoralized` | Moff Gideon |
| Resilient Defense | `resilient_defense_buff_part1`, `resilient_defense` | Mace Windu |

The two aliases for each latter effect are descriptive tags on the same native application. Generic tags such as `countable_buff` and `clearable_buff` are excluded from these extra criteria. Ships are excluded from character-quest owner selection; an owned ordinary actor is preferred over an active-Era actor, and missing owners remain unlock prerequisites. A counter that does not advance remains paused by the existing verification policy.

`tools/extend_quest_effect_catalogue.py` traces reverse effect-reference edges from these tags back to ability roots/tier roots, records reproducible paths, and audits by default. `--write` updates only these three entries in the small runtime effect-owner catalogue, with deterministic gzip output. It performs no network or account calls.

Ability-name matching also tolerates punctuation-only localization differences, so the native `Hop ’Til You Drop` name and quest `Hop Til’ You Drop` resolve to Jaxxon’s `specialability_jaxxon01`. Unrelated names do not use substring/fuzzy matching.

Reachability and serialization tests establish planning coverage, not actual server counter advancement, ability execution, reward claims, or full-turn simulation. Live validation is pending the end of user job `3b42f5459b14427f9f0074efe632e6b8`; no test battles or purchases were sent during it.
