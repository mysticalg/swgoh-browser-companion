# Galactic War after helper feature reloads

Activity RPC registrations now retain the same allowlist through protocol reloads. This prevents ResetWar and ClaimWarChest from being rejected locally after actions reloads the protocol module. Unknown methods remain blocked. Smart Complete records the failing method or safe internal cause when a stage stops.

Validation: 4 protocol reload, 19 Smart Complete, 7 Galactic War and 7 connection tests passed. The reload regression retains the previous exception-identity and snapshot-adapter checks and stubs the network.

Live Shahnit Sleemo verification on 2026-12-11: free Galactic War restart followed by the supported twelve-battle server SIM succeeded. The remaining Galactic War daily changed from 1 to 0, with no crystal spending. The server returned 25 crystals, 647,280 credits and 1,200 Galactic War tokens among the rewards; crystals changed from 64 to 89. Safe local evidence: work/validation/shahnit-galactic-war-reload-fix-live-20261211.json. This verifies Galactic War, not a complete rerun of every Smart Complete activity.
