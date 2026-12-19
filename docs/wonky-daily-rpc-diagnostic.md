# Wonky daily-objective rejection

The retained run reports **response code 40**, not 4, during `Remaining daily objectives` (`activities.run_resource_dailies`). Previous stage results remain retained. The bounded operation log no longer contains that account's original request row, so its exact rejected endpoint cannot be recovered from the available evidence.

This routine can issue `StoreRpc.BuyShipmentItem`, `BattleRpc.RedeemGrindTicketsMulti`, and `PlayerRpc.GetInitialData`. None can be identified as the failed request from the retained generic exception alone. The numeric code does not establish a transient, authentication or unsupported-operation cause without verified native enum/runtime evidence.

The runner conservatively records the stage as unverified and stops that account before more spending. It does not undo completed stages. No retry or confirmation policy was changed: a blind retry could repeat a mutation whose surrounding account state is uncertain. Refresh/reconcile before a later run; if the rejection repeats, inspect the now-retained endpoint and numeric response code before choosing an endpoint-specific recovery.

The narrow diagnostic change attaches service/method to the existing stable `RpcError` instance and retains sanitized `request` and `responseCode` fields in the failed stage details. It stores no payload, token or authentication fields and makes no extra requests. It does not retrospectively identify the old rejection. The currently running helper has not been restarted to load this change.
