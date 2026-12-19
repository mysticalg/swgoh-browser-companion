# Native and protocol condition numbers

Native `ConditionTypeEnum` and protocol `Protos.ConditionType` are different
enums. There is no constant offset. My earlier post-effect notes incorrectly
used native+2; the correct completion events are actor protocol40 and target41.
The owning helper comments and completion documents now use those values.

Authoritative source: ConditionTypeEnumHelper.Translate1054B90, its original
105-entry switch table1054F88, and the installed build0.41.1 enums. Native image
SHA256 `be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6`.

`tools/verify_journey_condition_translation_native.py` executes the original
translator and switch, with only metadata initialization/logging controlled.
All102 protocol members match their named native enum members. Seven undefined
or out-of-range inputs (-1,0,6,81,82,106,INT_MAX) return native UNDEFINED47.
The source method's initial metadata fragment is shorter than the complete switch;
the verifier copies the complete case bodies and checks their original targets.

## Recently used conditions, rechecked against the actual translator

| Native name | Native | Protocol name | Protocol |
|---|---:|---|---:|
| END_OF_ROUND | 1 | ENDOFROUND | 2 |
| START_OF_ROUND | 2 | STARTOFROUND | 3 |
| CRIT | 6 | CRIT | 8 |
| RECEIVE_CRIT | 7 | RECEIVECRIT | 9 |
| PERFORM_MOVE | 8 | PERFORMMOVE | 10 |
| ATTACK | 9 | ATTACK | 11 |
| LIMIT_BREAK | 10 | LIMITBREAK | 12 |
| RECEIVE_DAMAGE | 11 | RECEIVEDAMAGE | 13 |
| KILL | 15 | KILL | 17 |
| ENEMY_KILLED | 17 | ENEMYKILLED | 19 |
| ALLY_KILLED | 18 | ALLYKILLED | 20 |
| DEATH | 19 | DEATH | 21 |
| START_OF_TURN | 23 | STARTOFTURN | 25 |
| DODGED | 30 | DODGED | 30 |
| WAS_DODGED | 31 | WASDODGED | 31 |
| DODGED_POST_EVASION_EVAL | 32 | DODGEDPOSTEVASIONEVAL | 61 |
| END_OF_TURN | 33 | ENDOFTURN | 32 |
| PRE_EFFECT_EVAL | 39 | PREEFFECTEVAL | 38 |
| RECEIVE_PRE_EFFECT_EVAL | 40 | RECEIVEPREEFFECTEVAL | 39 |
| POST_EFFECT_EVAL | 41 | POSTEFFECTEVAL | 40 |
| RECEIVE_POST_EFFECT_EVAL | 42 | RECEIVEPOSTEFFECTEVAL | 41 |
| PRE_EVASION_EVAL | 43 | PREEVASIONEVAL | 42 |
| RECEIVE_PRE_EVASION_EVAL | 44 | RECEIVEPREEVASIONEVAL | 43 |
| POST_EVASION_EVAL | 45 | POSTEVASIONEVAL | 44 |
| RECEIVE_POST_EVASION_EVAL | 46 | RECEIVEPOSTEVASIONEVAL | 45 |
| DAMAGE | 58 | DEALDAMAGE | 58 |
| HEALTH_MIN_LIMIT_REACHED | 61 | HEALTHMINLIMITREACHED | 63 |
| HEALTH_MAX_LIMIT_REACHED | 62 | HEALTHMAXLIMITREACHED | 62 |
| BONUS_SPEED_GAIN | 64 | BONUSSPEEDGAIN | 65 |
| BONUS_SPEED_REMOVE | 65 | BONUSSPEEDREMOVE | 66 |
| BONUS_SPEED_GAIN_ACTUAL | 67 | BONUSSPEEDGAINACTUAL | 68 |
| BONUS_SPEED_REMOVE_ACTUAL | 68 | BONUSSPEEDREMOVEACTUAL | 69 |
| PRE_DAMAGE | 70 | PREDAMAGE | 71 |

AttackFinished emits ATTACK/LIMITBREAK then PERFORMMOVE at the finish checkpoint.
Descriptive labels such as 'basic ability finished' explain that placement but
are not additional enum members and must not be used to infer event numbers.

Counter-source TAUNT and COUNTER_ATTACK_RATING numbers in the counter audit
belong to effect-type and stat enums respectively, not this condition enum.
Combat-type, damage-type, apply-type and FSM-state numbers likewise require
their own mappings. This check does not validate gameplay, callbacks or server
progress; it validates translation of every named protocol condition using the
original code. No game process or account requests are involved.
