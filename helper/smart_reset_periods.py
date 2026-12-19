"""Native reset/record periods for Smart's two-snapshot reconciliation.

No clock-hour guesses, challenge-name rules, RPCs, or synthesized new-day quests.
"""
from protocol import first
from daily_reset import _seconds, MAX_ACTIVE_SECONDS


class DailyResetReached(BaseException):
 """Expected run boundary, outside ordinary task/RPC failure handlers."""


class NativeDailyPeriod:
 def __init__(self,initial,now):
  self.started_at=_seconds(now)
  reset=_seconds(first(initial,22))
  self.reset_at=reset if self.started_at is not None and reset is not None and self.started_at<reset<=self.started_at+MAX_ACTIVE_SECONDS else None

 def reached(self,now):
  now=_seconds(now)
  return self.reset_at is not None and now is not None and now>=self.reset_at

 def next_reset(self,initial,now):
  now=_seconds(now);reset=_seconds(first(initial,22))
  if not self.reached(now) or reset is None or not now<reset<=now+MAX_ACTIVE_SECONDS or reset<=self.reset_at:return None
  return reset

 def renewed_challenge(self,expected,actual,initial,now):
  reset=self.next_reset(initial,now)
  if reset is None:return False
  # This is a new daily period only when this specific record's native
  # expiry renews from the old native daily boundary to the confirmed new one.
  return _seconds(first(expected,5))==self.reset_at and _seconds(first(actual,5))==reset

 def renewed_refill(self,expected,actual,initial,now):
  """A new expiring cap in the confirmed new daily period replaces an old one.

  Local refill predictions formerly marked counters nonexpiring, including
  counters absent at the initial read. Only a final native expiring record at
  the advanced native reset can establish that those counters were renewed.
  """
  reset=self.next_reset(initial,now)
  if reset is None or first(actual,5,1)!=1:return False
  old=_seconds(first(expected,4));new=_seconds(first(actual,4))
  return new==reset and (old is None or old==self.reset_at)

 def diagnostics(self,initial,now):
  return dict(startServerTime=self.started_at,initialResetAt=self.reset_at,
              finalServerTime=_seconds(now),finalResetAt=_seconds(first(initial,22)),
              crossed=self.reached(now),nativePeriodAdvanced=self.next_reset(initial,now) is not None)
