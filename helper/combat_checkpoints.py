"""Narrow saved-account checkpoints for headless Smart combat progression."""
from protocol import account_snapshot

def fresh_quest_counters(session,plan,targets):
 local=getattr(session,'_smart_snapshot',None)
 if local is not None:
  # Ordinary effect/buff quests need the same saved-state proof as character
  # and enemy quests. A missing push must never look like a failed battle or
  # give permission to repeat from a projected local count.
  marker=(str(local.profile.get('allyCode') or ''),plan['identifier'],tuple(row['id'] for row in targets))
  session._character_quest_counter_check=marker
  try:return local.reconcile(quest_counter=marker)
  finally:session._character_quest_counter_check=None
 session._account_read_cache=None;session._account_enriched_cache=None
 return account_snapshot(session)

def fresh_campaign_stars(session,pending):
 local=getattr(session,'_smart_snapshot',None)
 if local is not None and local.end_only:
  marker=(str(local.profile.get('allyCode') or ''),tuple(row['identifier'] for row,_ in pending))
  session._campaign_star_check=marker
  try:return local.reconcile(campaign_stars=marker)
  finally:session._campaign_star_check=None
 session._account_read_cache=None;session._account_enriched_cache=None
 return account_snapshot(session)
