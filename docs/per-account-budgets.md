# Per-account spending limits

Smart Complete gives every saved account its own full allowance. A setting of
750 crystals allows up to 750 crystals on each account, subject to its balance;
unused allowance never moves to another account. Selected activities within one
account share that account's run allowance. The group total is informational.

Credit, ship-material and shop limits are copied separately for each account.
For example, an upgrade credit limit of 10,000,000 permits up to that amount from
each account's own credits. It is a ceiling, not a target to exhaust. Explicit
upgrade and ship-material caps remain effective with automatic resources enabled,
and later upgrade stages receive the unused portion of the credit allowance.

Regression checks cover independent crystal allowances, nested option isolation,
individual overspending even below the combined maximum, and explicit credit and
ship-material caps across Smart Complete stages. These checks establish budget
handling; they do not claim that every account has spent its allowance live.

Campaign progression also isolates a server-declined node for the rest of that
run, allowing other eligible nodes and player-level progression to continue.
Unknown outcomes and inactive sessions still stop further work.
