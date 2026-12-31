"""Full account reads expected by Smart, including bounded saved-state checks."""
CHECKPOINTS=('fleetFrontierSnapshots','questCounterSnapshots','campaignFrontierSnapshots','dailyUnlockSnapshots','eventFrontierSnapshots','episodeRewardSnapshots','initialRenewalSnapshots','inventoryEntrySnapshots')

def expected_final_snapshots(stats):return 2+sum(stats.get(key,0) for key in CHECKPOINTS)
