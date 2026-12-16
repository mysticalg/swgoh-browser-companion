# Native omitted Galactic War status

The Windows0.41.1 `BattleService.<SendBattleFinishRequest>b__0` callback is at `F946D0`. In the pinned installed GameAssembly, `F94E28` compares the response's `WarStatus` pointer at offset`60` with zero. The null branch jumps to `F951CC`, past the entire war-status translation/update block. The native client therefore retains its current war roster when the optional field17 is absent; it does not require a replacement status after every accepted retreat.

The initial helper guard incorrectly stopped five accounts after accepted retreats with confirmed daily credit. The adapter now preserves the existing roster for this exact omission case. A present but unrelated or changed status still stops. Lost finish replies still stop without retry. Every omitted roster is independently compared with the second native account snapshot before final reward pickup. No additional account download or predicted challenge increment is added.

Native-session regressions cover credited and uncredited omission, unchanged pools, missing/changed final roster, and exactly two snapshots with zero fallbacks. Cached inspection exposes only retained combat pools from the already-held snapshot to support live comparison; it sends no game request and exposes no session data.
