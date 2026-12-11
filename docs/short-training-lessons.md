# Separate short character-training lessons

Within each quest category, a pending single-character "Train … to Level N"
lesson now gets its own upgrade group. Its target is resolved through the native
unit link/name logic. Eligible owned characters below the player-level cap are
ordered by remaining levels. The helper finishes that lesson's upgrade wave,
then returns to quest/reward handling before choosing another investment.

This prevents separate same-category objectives from merging a level-7 or
level-9 lesson into a later level-50/85 requirement for the same character.
Other upgrade targets and complete dependency plans remain available. Claimed,
ready, blocked, unowned and player-level-locked lessons are not admitted by this
new prioritization. Existing training cost/material verification remains active.

Live evidence on Brill Adrien, 11 December 2026: the bounded 5,000-credit
upgrade run selected `Combat_Supressive_Fire`, trained Jedi Knight Anakin from
level 5 to 9 for exactly 1,280 credits and stopped at that lesson. Native parent
progress became 1/1 (ready), and child `Combat_Supressive_Fire_1` became 9/9.
Ahsoka stayed level 2 during that wave. No crystals or energy were spent.

Regression tests cover two lessons in the same category retaining targets
4 and 85, native Ahsoka/Anakin links and targets, one-wave stopping, already
completed lessons and prior category priority behavior.
