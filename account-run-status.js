// A period boundary is a paused run, with new daily work still outstanding.
export function isDailyResetPause(job){
 return Boolean(job?.pausedForDailyReset&&!job.error&&!job.completedWithErrors&&!job.reconciliationNeeded&&!job.spendingUncertain&&!job.accountUnavailable&&!job.stageFailures?.length&&!job.warnings?.length);
}
export function isDailyResumeWait(job){
 return Boolean(job?.waitingForDailyResume&&!job.error&&!job.completedWithErrors&&!job.reconciliationNeeded&&!job.spendingUncertain&&!job.accountUnavailable&&!job.stageFailures?.length&&!job.warnings?.length);
}
