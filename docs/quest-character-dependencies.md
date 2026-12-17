# Quest character dependencies

When ordinary quest resource preparation is enabled, missing quest characters contribute only their native activation shards. Owned characters, current-Era characters, future activation levels, event-only recipes, ships and premium/unknown recipe types are excluded. Faction/any-version requirements select the missing number of qualifying characters, reusing shared prerequisites and preferring existing cleared shard routes.

This does not enable farming. Energy use, refill prices, daily attempts and crystal budgets remain controlled by the existing independent farming options. Owned-shard activation still works with farming disabled. A specifically selected Legend goal retains its existing preparation scope.

After confirmed material farming, Smart Complete can activate newly available quest characters within the remaining per-account upgrade limit, apply acquired upgrades and return to quest combat. Server counter checks remain the completion evidence; missing shards or a planned route are not completion.

The dependency graph is calculated once per farming stage, and native shard thresholds include already held shards. Planning sends no requests. Recipe/route and orchestration regressions are in tests/test_quest_unlock_dependencies.py and tests/test_smart.py. Live handoff verification remains pending.
