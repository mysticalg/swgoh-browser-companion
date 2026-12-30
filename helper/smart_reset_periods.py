"""Native reset/record periods for Smart's two-snapshot reconciliation.

No clock-hour guesses, challenge-name rules, RPCs, or synthesized new-day quests.
"""
from protocol import decode,first,text
from daily_reset import _seconds, _challenges, MAX_ACTIVE_SECONDS


class DailyResetReached(BaseException):
 """Expected run boundary, outside ordinary task/RPC failure handlers."""


class NativeDailyPeriod:
 def __init__(self,initial,now):
  self.started_at=_seconds(now)
  reset=_seconds(first(initial,22))
  self.reset_at=reset if self.started_at is not None and reset is not None and self.started_at<reset<=self.started_at+MAX_ACTIVE_SECONDS else None
  # Some native Daily records omit ExpireTime entirely. Bind their Daily
  # classification to the held catalogue and original account records; a
  # name prefix or a newly appearing record is never proof of renewal.
  catalogue=_challenges(None) or {};known=set();duplicates=set()
  for raw in initial.get(21,[]):
   row=decode(raw);identity=text(row,1)
   if identity in known:duplicates.add(identity)
   definition=catalogue.get(identity,{})
   if len(row.get(1,[]))==1 and type(definition.get('type')) is int and definition['type']==1:known.add(identity)
  self.daily_ids=frozenset(known-duplicates)
  # This native returning-player task is a view of the current daily bundle,
  # not a cumulative days-played counter. Its parent/type/task/link are pinned
  # to GameData Challenge record cde3dea6239a3259a3d2e8642ba4435d27124a9bbfdca830414c50256fee2d55.
  self.daily_bundle_tasks={}
  parent_id='RETURNING_USER_QUEST_R_DAILY_1';task_id=parent_id+'_TASK'
  definition=catalogue.get(parent_id,{})
  expected_task=dict(id=task_id,nameKey='',descKey='RETURNING_USER_QUEST_R_DAILY_1_DESC',actionLinkDef=dict(link='DAILY_CHALLENGES',type=1),hideToast=False)
  records={};repeated=set()
  for raw in initial.get(21,[]):
   row=decode(raw);identity=text(row,1)
   if identity in records:repeated.add(identity)
   records[identity]=row
  if definition.get('type')==9 and definition.get('task')==[expected_task]:
   parent=records.get(parent_id,{});task=records.get(task_id,{})
   if (parent and task and not {parent_id,task_id}&repeated and len(parent.get(1,[]))==len(task.get(1,[]))==1
       and first(parent,3)==first(task,3)==1 and not first(parent,4) and not first(task,4)):
    self.daily_bundle_tasks[task_id]=parent_id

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
  # Explicit record expiries must renew at the exact native boundaries.
  if _seconds(first(expected,5))==self.reset_at and _seconds(first(actual,5))==reset:return True
  identity=text(expected,1)
  if identity in self.daily_bundle_tasks:
   # Only the observed 1 -> 0 renewal is admitted. Claimed rewards, changed
   # targets, missing/duplicate parent records and same-period losses fail.
   parents=[decode(raw) for raw in initial.get(21,[]) if text(decode(raw),1)==self.daily_bundle_tasks[identity]]
   daily_reset=any(text(decode(raw),1) in self.daily_ids and first(decode(raw),2)==0 and not first(decode(raw),4) for raw in initial.get(21,[]))
   task_rows=[raw for raw in initial.get(21,[]) if text(decode(raw),1)==identity]
   return (len(parents)==1 and len(parents[0].get(1,[]))==1 and first(parents[0],3)==1 and not first(parents[0],4)
    and len(task_rows)==1 and daily_reset and expected.get(1)==actual.get(1)==[identity.encode()]
    and all(len(row.get(tag,[]))<=1 for row in (expected,actual,parents[0]) for tag in (2,3,4,5))
    and expected.get(3)==actual.get(3)==[1] and first(expected,2)==1 and first(actual,2)==0
    and first(expected,5)==first(actual,5)==0 and not first(expected,4) and not first(actual,4))
  # For an expiry-free native Daily, the account's authoritative reset is
  # its period. Require the same known original ID and unchanged target.
  # An explicit stale/nonmatching expiry cannot use this branch.
  return (first(expected,5)==first(actual,5)==0
          and len(expected.get(1,[]))==len(actual.get(1,[]))==1
          and text(expected,1)==text(actual,1) and text(expected,1) in self.daily_ids
          and len(expected.get(3,[]))==len(actual.get(3,[]))==1
          and type(first(expected,3)) is int and first(expected,3)>0
          and first(expected,3)==first(actual,3))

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


def confirmed_reset_pause(result):
 """A reconciled period boundary is pending new work, never a successful run."""
 reset=result.get('dailyReset') or {}
 return bool(result.get('stoppedForDailyReset') and reset.get('crossed') and reset.get('nativePeriodAdvanced')
  and reset.get('finalAccountConfirmed') and not any(result.get(key) for key in
   ('error','stageFailures','warnings','reconciliationIssues','reconciliationNeeded','spendingUncertain','accountUnavailable')))
