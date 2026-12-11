# Health Steal and Accuracy quest-effect modifiers

The original HEALTH_STEAL parameter now maps to native24/protocol27. EVASION_NEGATE_PERCENT_ADDITIVE maps to native58/protocol52; the existing active-effect query aliases it to physical Accuracy33 and special Accuracy34. The separate ACCURACY parameter remains Potency17; the two names are not interchangeable.

## Executed graphs

Visas Marr special1 (context tier0) now executes its complete original graph with the existing native healing callbacks. The objective player provider observes one featcounter_healthsteal_buff attempt and the +0.5 modifier. The controlled wounded-unit fixture separately verifies the normal 2,000-point heal.

An original Zaalbar basic follow-up gains health steal from the resulting damage in addition to its own distinct 10%-health recovery. The stat-derived amount uses the native float/truncation path. Health steal does not double-count ordinary healing statistics. This is a real graph followed by a real damage/healing calculation, not just a tag assertion.

Baze special2 (context tier0) now passes graph admission and converts an existing Health Steal Up buff to -0.5 Health Steal. The removed buff does not reappear when the two-turn debuff expires. A negative rate does not produce healing or extra damage; ordinary Zaalbar recovery remains independent. With no matching buff, Baze skips that conditional conversion rather than inventing a debuff attempt.

Baze also converts an original Accuracy Up module into -0.15 Accuracy for both attack families. The Accuracy Up setup is explicitly an isolated original self-targeted module fixture, not proof of its source unit's full ability. A player Baze records the resulting accuracy-debuff attempt; an opponent Baze does not credit the player's counter. Buff attempts follow the same ownership restriction.

## Validation and remaining scope

245 related combat and healing tests passed, including seven new Health Steal/Accuracy checks. The installed binary's isolated numeric amount/classifier verifier passed240,000 comparisons with zero mismatches. New native24/58 cases include the actual positive and negative0.5/0.15 coefficients. The verifier covers numeric amounts and classification only, not complete native effect-query/healing trace parity.

The broader mission/quest objective remains active. These checks used no account energy, crystals or materials and submitted no battle results or client quest criteria. Full encounter readiness remains disabled. Live automatic encounter completion, counter advancement and reward verification are still required before this release can be described as completing these quests on an account.
