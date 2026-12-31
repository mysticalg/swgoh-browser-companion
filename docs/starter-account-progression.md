# Starter account progression

Tutorial completion and player XP are separate native account values. The existing automatic tutorial routine verifies the saved character onboarding flag, starter roster and typed FTUE messages. A level-3 account with onboarding complete and no FTUE messages does not need another tutorial skip.

Smart Complete clears available campaign missions first. For starter levels 1–5, the campaign leveling planner can continue after SIM tickets run out by replaying a saved three-star, ordinary Light Side mission with an eligible owned squad. SIMs retain priority whenever tickets are available. The fallback uses stored regular energy, never purchases energy, and stops at the next level or its bounded battle allowance before checking newly unlocked missions again. It stops entirely at level 6.

Each replay uses the existing client-reported campaign outcome transport. It requires a fresh native account checkpoint proving increased player XP, matching identity and mission rating, unchanged crystals, and the expected energy cost including any receipted level-up bonus. A three-star rating alone is insufficient proof of replay progress. These checks do not establish authentic turn-by-turn combat simulation.

An atomic account-specific journal records a pending request before entry. An uncertain entry, finish or checkpoint prevents further replays across helper reloads and new sessions. Confirmed zero-XP results pause the unchanged route. Neither an old three-star rating nor another Smart run clears an uncertain request automatically.

For a bounded owner-scoped diagnostic, `campaigns.run` accepts `{ "replayForXp": true, "maxBattles": 2, "crystalLimit": 0 }`. This path requires 1–20 battles, automatic mission selection and a zero crystal budget; it does not alter ordinary campaign clear behavior. Tutorial defaults remain controlled by the existing settings.

`tests/test_starter_campaign_replays.py` covers saved XP and energy verification, SIM priority and depletion, Smart checkpoint ordering, account isolation, rejected options, and durable uncertain-write handling using offline native-shaped fixtures.
