# Combat objective simulation: verified limits

Historical SIM-only assessment, recorded on 6 December 2026. Later Smart
Complete work verifies saved progression through the existing client-reported
battle result interface, including ordinary quest counters and eligible free
event first clears. See [saved combat progression](smart-combat-progression.md)
and [event first clears](smart-event-first-clears.md) for current behavior.
That route still does not constitute a complete native turn-by-turn engine.

Inspected 6 December 2026 against the installed PC 0.41.1 ProtoOutput signatures, existing helper transport, `session_reader.py`, `engine.js`, and quest catalogue. No live simulation, battle, energy use, reward claim or spending was performed for this investigation.

## Supported server simulation

`IBattleRpc` exposes `RedeemGrindTicketsMulti`, alongside `BattleStart`, `BattleFinish`, event lookup and war operations. Its nested `RedeemGrindTicketsRequest` has only mission identifier (1), ticket count (2), event ID (3) and instance ID (4). It has no selected squad or requested combat-effect fields. The response exposes inventory deltas, a player update and war status, not a sequence of combat events. No general server-side squad combat simulator was found in this installed interface. The `AutoBattleEnabled` fields describe client battle behavior; they are not a server simulation RPC.

Eligible cleared-node and cleared-event simulations can continue using the existing path, subject to attempts, unlocks and energy. Whether a specific quest counts a particular simulation remains a server rule: only refreshed quest counters establish progress. The Marquee runner already checks actual advancement and stops unsupported/non-repeatable cases. It does not imply all Marquee tasks are simmable.

## What remains blocked

| Objective | Evidence and available behavior |
| --- | --- |
| Wins with KX droids, Rebel Admirals or Rebel troopers | Native sim request cannot select that squad. No verified way to generate these wins through the sim API. Play the required squad in the official game, then refresh server counters. |
| Offense Up gains, Target Lock / Armor Shred attempts | Native sim response has no observed effect events. The helper cannot truthfully derive these counts. Requires official gameplay or a validated native-mechanics simulator/telemetry adapter. |
| Rebel Fighter defeats, named ability use or damage | Requires the actual actor, event sequence and damage/death/ability semantics; the same observation gap applies. |
| Named uncleared Marquee tier | Requires an active eligible event and real combat. A locked, absent or already completed non-repeatable tier is not made repeatable by a simulation label. |
| Mod slicing | An upgrade/material-consuming operation, not battle simulation. It remains separate from mod selling and requires deliberate user action. |

`BattleFinishRequest` contains an outcome plus `BattleCriteriaStats` (effects, abilities, damage, kills, categories, duration and other fields). These are report inputs, not proof that combat happened. Merely filling them in would fabricate results. The previous synthetic count path remains disabled.

## Why the offline engine cannot substitute

`engine.js` defines three provisional missions, two fixed allies, a small enemy roster and simplified HP/power/speed/cooldown rules. It lacks the full account roster, native stat formulas, native ability/effect graph interpreter, buffs/debuffs, encounter scripting, AI/RNG and event semantics. The 3D renderer animates this approximation; it does not observe official battles.

The native session reader only locates authentication/session objects. It does not export a battle event stream. Metadata names/signatures are an API inventory, not an implemented observer or recovered native mechanics.

## Larger work needed

Either establish a read-only, version-validated official-client telemetry adapter with real actor/effect events, or reconstruct the native battle runtime and validate it against authoritative battle traces. That includes complete unit/mod/datacron stats, abilities/effects, targeting, AI/RNG, encounter state and exact quest aggregation. Reconciliation must still use fresh server counters. No such adapter or simulator currently exists here.

The UI now distinguishes official-game combat, server-sim eligibility checks, and manual mod slicing. **Refresh progress after official gameplay** observes credited server counters; it does not submit combat reports or run a battle.
