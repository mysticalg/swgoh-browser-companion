# Galactic War without SIM

Smart Complete advances an available Galactic War even when the server's
SIM flag is false. The same route serves every account; player names and
account aliases do not select different behavior. An actual open native map
and a living owned character squad are required.

The daily stage attempts one node. The Galactic War stage continues the map
and collects its earned chests. The existing SIM path remains available when
the game enables it. Restarting requires the existing verified free restart;
no crystal reset or energy purchase is added. A Smart run that plays nodes
finishes the current map before a later run can restart it after its saved
state has been checked. Standalone runs accept a 1–24 battle limit.

This uses the companion's existing client-reported outcome interface, rather
than a turn simulator. The battle planner excludes dead/fled retained units.
It never constructs health, protection, turn meter or cooldown updates; only
native returned WarStatus records update those pools. Smart requires explicit
native node progress before another entry, then checks the final map and
retained roster against its second full account snapshot.

Private per-account attempt journals prevent uncertain battles being replayed
across reloads. A fresh native map must prove progress before a previous
unconfirmed attempt can be closed. An accepted unchanged outcome pauses the
identical squad/plan. Corrupt history is preserved and blocks admission.

The UI binds Advance to the inspected saved account, including cached views,
and permits battles when SIM is unavailable. Empty/locked maps remain gated.

Live verification on a level-64 account completed 12 battles and 12 chests
with zero crystals spent. Its eight retained unit states were unchanged. The
remaining eleven battles ran inside Smart with two full account snapshots
and no local-update fallbacks. SIM stayed false, as supplied by the game.
