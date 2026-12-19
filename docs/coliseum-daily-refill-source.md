# Budgeted Coliseum daily refill

Account dailies and Coliseum attempt caps have different reset periods. A battle completed before an account's daily reset can consume a boss attempt without completing the next daily.

Pinned native Windows 0.41.1 `ColiseumHomeController.HandleCooldownRefreshAttemptsClick1A8D5F0` calls `CapsAndCooldownsController.RefreshAttempts15AAC70`, which calls `CapsAndCooldownsDomainController.RefreshDailyActionCapRequest15ACC00`. That passes the existing status ID to `StoreService.ResetDailyActionCap1D5CA30`. Native declarations identify request `id` as field1 and response `inventory_delta` as field2. The current Terentatek tier1/2/3 public cap definitions list two 250-PREMIUM purchase entries each.

The helper buys at most one refill for an outstanding daily, within the remaining Smart budget after earlier daily spending. It requires a single current cap record and the exact known 250-crystal price. An accepted reply must supply the exact crystal debit, increased purchase count and reset action count through native receipts. Unknown or missing confirmation stops the run without retry. No cap counter, crystal balance or daily progress is predicted by this module. The normal proper-combat driver still executes and verifies the actual battle.

The isolated native-session regression covers inventory delta plus cap-status push with exactly two full account snapshots and zero fallbacks. Live acceptance remains separately audited.

The same native cap-reset request also supports the `ERA_ARENA_BATTLE_CAP`, whose public definition likewise lists two 250-crystal purchases. Only the outstanding daily uses this route, with one battle, a confirmed exhausted counter and no active cooldown. Optional Era Arena attempts keep their existing free-only behavior. The daily caller shares the remaining Smart budget with the Coliseum daily; it cannot buy both against the same unspent allowance.
