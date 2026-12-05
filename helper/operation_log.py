"""Bounded in-memory public operation log. Never accepts RPC payloads or credentials."""
import threading,time
from collections import deque
_lock=threading.Lock();_rows=deque(maxlen=400);_sequence=0
def emit(message,level='info'):
 global _sequence
 with _lock:
  _sequence+=1
  _rows.append(dict(id=_sequence,time=time.time(),message=str(message)[:500],level=level))
def snapshot():
 with _lock:return list(_rows)
