"""Refresh mode unlocks after level progress before the last daily pass."""
from protocol import account_snapshot


def refresh(session, previous_level):
 local=getattr(session,'_smart_snapshot',None)
 if local is not None and local.end_only:
  marker=(str(local.profile.get('allyCode') or ''),previous_level,local.profile.get('level'))
  session._daily_unlock_check=marker
  try:return local.reconcile(daily_unlocks=marker)
  finally:session._daily_unlock_check=None
 session._account_read_cache=None;session._account_enriched_cache=None
 return account_snapshot(session)
