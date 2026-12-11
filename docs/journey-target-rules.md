# Native preferred survivability targets

The NPC adapter now executes supported lowest/highest-survivability preferred
rules through `helper/journey_target_rules.py` when no external rule evaluator
is supplied. Unsupported rule kinds and missing metadata still stop; an empty
native result is retained rather than replaced with an invented target.

## Native meaning

Despite names such as `target_lowest_enemy`, protocol unitSelect7/8 means native
SELECT_LOWEST_SURVIVABILITY6 / SELECT_HIGHEST_SURVIVABILITY7. This is current
health plus current shields, not raw health, a health percentage or just the
first target in the list. Permanent and generated bonus protection both count.

CurrentSurvivability1C3DCB0 caps nonnegative raw HP by the queried max health,
then adds CurrentShield1C3DBE0 using signed32 arithmetic. CurrentShield caps
permanent-plus-bonus balances against max permanent protection plus maximum
bonus pools, preserving the native overflow and float-to-int conversion order.

FilterUnitsBasePool1C36660 binds the original minimum/maximum callbacks
1C37460/1C371E0. They retain every equality and replace the accumulated set only
on a strictly better value. Evaluate1C34150 then traverses the original potential
pool, preserving its output order. Qualification applies before the reduction.

The implemented predicates cover actual sides, raw alive/dead state, fled,
deployment, standard/commander class mapping, ordinary category exclusions and
requirements, and actual applied persistent-tag criteria. Base tags are not
active effect tags. The shipped lowest/highest rules' ignore_me and category
exclusions are therefore applied before choosing the extrema.

Alignment/stat filters, selected/previous/random/reinforcement/summon selectors,
legacy group-negated category shapes and incomplete controller metadata remain
guarded. This does not replace the later native weighted/current-target selector.
Tied candidates remain available to that selector in their actual order.

## Random streams and checks

EvaluateTargetingRule1719960 constructs a fresh targeting context with the source
controller and supplied potential pool. It consumes one owner-ability next32 as
RandomUnitIndex, even for a deterministic rule. The new evaluator receives that
genuine signed seed and consumes no additional RNG. The normal ally choice and
separate opponent-target stream remain with their existing native owners.

Eight focused checks cover health-versus-shield preference, all ties and pool
order, exclusions, caps, an executed Wampa bonus shield, current active-tag
exclusion, empty results, incomplete-state refusal and Bad Batch Echo's actual
modern preferred-rule metadata selected without an external callback.

`tools/verify_journey_survivability_native.py` checks the installed binary hash
then executes isolated original current-survivability/shield getter bodies with
local structures. Stat queries and bonus-sum callees are explicit controlled
hooks.10000 cases had zero differences, including caps, float conversion and
signed overflow. This is not whole-targeting/native-client trace parity, a live
account encounter or a newly saved quest-counter increase.

Full encounter initialization, remaining battle mechanics, record capture and
live transport are still required. Full encounter readiness remains false.
No account resources were spent on this increment.
