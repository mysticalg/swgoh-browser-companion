# Grand Arena Daze route (next release candidate)

Exact quest `Achievement_TacticalGenius_8`: Daze enemies 20 times in Grand Arena. Native evidence maps `specialskill_AMILYNHOLDO01` to `specialability_amilynholdo01`; tier index 0 reaches the nonexcluded `featcounter_daze_debuff` effect tag. The effect path, installed-data versions and source hashes are in `work/grand-arena-quest-repair/daze-source.json`.

This is a debuff effect-attempt route, distinct from Protection Up and Retribution buff-gain routes. Candidate basic/special providers must occur in the locked unused roster with their mapped native skill. The native criteria tag is reported in BattleFinishRequest.battle_stats (10), BattleCriteriaStats.effect_stat (3), under the previously authorized client-reported policy (at most remaining count/10 per request). It is not an observed native execution count or a completed turn-by-turn engine. Only freshly saved exact quest-counter/claim transitions establish progress.

Offline checks cover the exact Daze tag and frozen provider skill, one-use exclusion, native criteria field/count, actual 5v5 maximum size, and refusal to reinterpret Stun or another arena as Daze. Shared native entry, saved-counter and durable journal guards apply.

This candidate is isolated from the frozen inspection/Retribution release at `0d8f4d7`. Do not change that in-flight composition. After inspecting actual account eligibility and integrating this next incremental candidate, the owner may select an eligible account and use the existing bounded queue action `{"questId":"Achievement_TacticalGenius_8","maxQuestBattles":1}`. No new endpoint, parallel Session, automatic refill or replay is introduced. Live saved Daze progress remains unverified.
