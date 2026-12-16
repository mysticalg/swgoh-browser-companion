# Ability-material quest bulk cost

`UnitRpc.CraftSkill.tier` names the target tier. When a material-use quest targets a later tier, the server also purchases its missing earlier tiers. The material quest planner previously searched ahead for the first recipe containing the requested material and priced only that recipe.

The live HandSolo failure for Luke's Bullseye spent 7,600 credits. The held native recipes identify the missing prefix as 1,300 + 2,500 + 3,800 credits. The planner had admitted only the final 3,800-credit recipe. It now sums every missing recipe, checks all owned ingredients and the complete credit allowance, then uses the existing single target-tier request. Returned tier, complete cost, materials and quest progress remain verified; rejected or ambiguous writes are not retried. An ineligible earlier tier or a Zeta/Omicron gate stops admission of the whole chain.

The regression independently simulates a server purchasing a three-rank prefix in one request and verifies that a shortage in any earlier ingredient, total credits, level gate or excluded tier prevents submission.
