"""Bounded in-memory public operation log. Never accepts RPC payloads or credentials."""
import threading,time
import operation_progress
from collections import deque
_lock=threading.Lock();_rows=globals().get('_rows',deque(maxlen=400));_sequence=globals().get('_sequence',0)
def emit(message,level='info',reward_items=None,category=None):
 global _sequence
 message,progress=operation_progress.describe(str(message))
 with _lock:
  _sequence+=1
  row=dict(id=_sequence,time=time.time(),message=message[:800],level=level)
  if category:row['category']=str(category)[:40]
  if isinstance(reward_items,list) and reward_items:row['rewardItems']=reward_items[:80]
  account=getattr(operation_progress._local,'account_name',None)
  if account:row['accountName']=account
  if progress:row['progress']=progress
  _rows.append(row)
  __import__('private_run_log').append(row)
def snapshot():
 with _lock:return list(_rows)
