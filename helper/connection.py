"""Saved-session-first connection; native client access is only a linking fallback."""
from protocol import Session,RpcError,ALLOWED_HOSTS
from urllib.parse import urlparse
import session_store
from platform_reader import Reader

def auth_recovery_message(failure):
 if not isinstance(failure,RpcError) or failure.code not in (4,5):return None
 problem='Game session expired' if failure.code==4 else 'Game server rejected session authentication'
 return f'{problem} (code {failure.code}). Try Refresh account. If it still fails, sign in to the official game and choose Link running game.'

def _save_for_profile(store,record,profile):
 try:store.save(record,str(profile.get('allyCode') or ''),profile.get('name'))
 except TypeError:store.save(record)

def _forget(store,account_id=None):
 try:store.forget(account_id)
 except TypeError:store.forget()

def connect_account(force_native=False,saved_only=False,account_id=None,store=session_store,session_factory=Session,reader_factory=Reader,compact=False):
 expired=False
 if not force_native:
  selected_id=account_id
  if selected_id is None and hasattr(store,'list_accounts'):
   rows=store.list_accounts();selected=next((row for row in rows if not row.get('legacy')),None) or next((row for row in rows if row.get('legacy')),None)
   if selected:selected_id=selected['allyCode']
  record=store.load(selected_id) if selected_id is not None else store.load()
  if record:
   session=session_factory(record);session.connection_source='saved-game-session';session.saved_session=True
   try:active=session.active()
   except RpcError as failure:
    if failure.code not in (4,5):raise RuntimeError('The saved session could not be checked. Try connecting again.') from None
    active=False
   except Exception:raise RuntimeError('The saved session could not be checked. Check the connection and retry.') from None
   if active:
    try:profile=session.account(compact=True) if compact else session.account()
    except RpcError as failure:
     if failure.code not in (4,5):raise
     active=False
    if active:
     if not profile.get('name'):raise RuntimeError('The saved session returned no account profile.')
     from daily_reset_sync import verify_on_connect as verify_pending_reset
     profile=verify_pending_reset(session,profile)
     reset_alignment=profile.get('dailyResetAlignment')
     if not (profile.get('dailyResetAlignment') or {}).get('reconciliationNeeded'):
      from tutorials import on_connect
      profile=on_connect(session,profile)
      if reset_alignment:profile['dailyResetAlignment']=reset_alignment
     if selected_id=='legacy':
      try:
       _save_for_profile(store,record,profile);_forget(store,'legacy')
      except session_store.StoreError:profile['sessionWarning']='Connected, but the legacy saved session could not be moved into the account list.'
     profile.update(connection='saved-game-session',sessionSaved=True,requiresExe=False)
     return session,profile
   # Authentication expiry invalidates the credentials, not the user's saved
   # account slot. Keep its name/code available for relinking and later runs.
   expired=True
  if saved_only or account_id is not None:raise RuntimeError('No valid saved session for this account. Link this account again from the official game.')
 try:reader=reader_factory()
 except RuntimeError:
  raise RuntimeError('The saved session expired. Open the official game once and link it again.' if expired else 'No saved session. Open the official game once, sign in, then link the account.') from None
 try:candidates,_=reader.sessions()
 finally:reader.close()
 for candidate in candidates:
  if urlparse(candidate.get('endpoint','')).hostname not in ALLOWED_HOSTS:continue
  session=session_factory(candidate)
  if not session.active():continue
  profile=session.account(compact=True) if compact else session.account()
  if not profile.get('name'):continue
  try:known={str(row.get('allyCode')) for row in store.list_accounts()} if hasattr(store,'list_accounts') else None
  except session_store.StoreError:known=None
  newly_linked=known is not None and str(profile.get('allyCode')) not in known
  session.connection_source='linked-client-session';session.saved_session=False
  try:_save_for_profile(store,candidate,profile);session.saved_session=True
  except session_store.StoreError:
   profile['sessionWarning']='Connected in memory, but Windows could not save the session. Re-linking will be needed after a helper restart.'
  from daily_reset_sync import verify_on_connect as verify_pending_reset
  profile=verify_pending_reset(session,profile)
  reset_alignment=profile.get('dailyResetAlignment')
  if not (profile.get('dailyResetAlignment') or {}).get('reconciliationNeeded'):
   from tutorials import on_connect
   profile=on_connect(session,profile,newly_linked=newly_linked)
   if reset_alignment:profile['dailyResetAlignment']=reset_alignment
  from daily_reset_sync import on_connect as align_new_account_reset
  profile=align_new_account_reset(session,profile,newly_linked=newly_linked)
  profile.update(connection=session.connection_source,sessionSaved=session.saved_session,requiresExe=False)
  return session,profile
 raise RuntimeError('No active signed-in game session was found. Finish signing in, then link the account.')
