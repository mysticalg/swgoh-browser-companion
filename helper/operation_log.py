"""Bounded in-memory public operation log. Never accepts RPC payloads or credentials."""
import threading,time
import operation_progress
from collections import deque
_lock=threading.Lock();_rows=globals().get('_rows',deque(maxlen=400));_sequence=globals().get('_sequence',0)
def emit(message,level='info',reward_items=None,category=None):
 global _sequence
 if level=='info' and not reward_items and category is None and operation_progress.redundant_progress_echo(message):return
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
def historical_stage_echo(row):
 if row.get('level')!='info' or row.get('rewardItems') or row.get('category'):return False
 labels=(row.get('progress') or {}).get('path') or []
 value=row.get('message','');account=row.get('accountName')
 if account and value.startswith('['+account+'] '):value=value[len(account)+3:]
 if value.startswith('Working: '):value=value[len('Working: '):]
 return value in labels

def snapshot():
 with _lock:return [r for r in _rows if not historical_stage_echo(r)]
