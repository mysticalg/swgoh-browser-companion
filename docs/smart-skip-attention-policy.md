# Smart Complete attention handling

Smart Complete skips an attention task and continues scheduling the rest of the selected activities. Daily subtasks use the same rule, so a missing reward, training candidate or unconfirmed battle no longer prevents later daily tasks from being considered. Warnings and partial receipts remain visible; the final account update still happens once, keeping the start/end limit of two snapshots.

Matching explicit server rejections9/32 with no accepted response, no native updates and an unchanged local owner retain the previously provided state. The exact rejected request is recorded for this run and is never sent again. A later independent task can still use confirmed balances and inventory. Battle-finish rejections do not use this retention rule.

A missing reply or unknown state quarantines dependent mutations. The scan continues through the remaining tasks, records them as skipped where necessary, and reaches its final snapshot. It never spends from guessed balances. Cancellation remains immediate. Final daily claims use the reconciled final state when available.

Completed scans with skipped tasks and resource-blocked daily objectives have distinct group summaries. They are not reported as successful completion of those objectives. Native-session regressions cover continuation after rejection, suppression of duplicate requests, continuation of daily subtasks, quarantine after a lost reply, retained partial spending, and exactly two snapshots.
