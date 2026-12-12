"""Remember definite battle-entry refusals only for the current account run."""
import hashlib
import job_control

def _cache(session):
 token=job_control.current()
 if not token:return None
 key=token['id']
 if getattr(session,'_entry_rejection_run',None)!=key:session._entry_rejection_run=key;session._entry_rejections={}
 return session._entry_rejections

def reason(session,mode,request):
 cache=_cache(session)
 return cache.get((mode,hashlib.sha256(request).digest())) if cache is not None else None

def remember(session,mode,request,code):
 if code!=9:return None
 message=f'{mode} battle entry was rejected by the server (code 9); this unchanged entry is skipped for the rest of the run'
 cache=_cache(session)
 if cache is not None:cache[mode,hashlib.sha256(request).digest()]=message
 return message
