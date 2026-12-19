"""Restore the exact connected account from its existing in-memory session."""
import re
import session_store
from protocol import Session,RpcError,decode,first


def _identity(initial):
 if not isinstance(initial,dict) or len(initial.get(1,[]))!=1 or len(initial.get(2,[]))!=1:raise ValueError('The current connection has no confirmed native account identity. Link the running game again.')
 identity=first(initial,1,b'');player=decode(first(initial,2,b''));code=first(player,19)
 if not isinstance(identity,bytes) or not identity or len(player.get(19,[]))!=1 or type(code) is not int or not re.fullmatch(r'[0-9]{9}',str(code)):raise ValueError('The current connection has no confirmed native account identity. Link the running game again.')
 return str(code),identity


def _record(session):
 record=dict(endpoint=getattr(session,'endpoint',None),authid=getattr(session,'_authid',None),token=getattr(session,'_token',None))
 if any(not isinstance(value,str) or not value for value in record.values()):raise ValueError('The current connection cannot restore saved sign-in data. Link the running game again.')
 # Validate the existing endpoint through the same allowlisted native client;
 # constructing it performs no transport and never opens the account store.
 try:Session(record)
 except ValueError:raise ValueError('The current connection has no approved game endpoint. Link the running game again.') from None
 return record


def restore_current(session,payload,progress,store=None):
 """Read only game state; persist credentials only after exact fresh proof.

 The generic activity endpoint already owns the foreground Session and its
 busy lock. This fixed action cannot select another session or accept auth.
 """
 if not isinstance(payload,dict) or set(payload)!={'allyCode'} or not isinstance(payload['allyCode'],str) or not re.fullmatch(r'[0-9]{9}',payload['allyCode']):raise ValueError('Choose the exact connected account Ally Code to restore.')
 if session is None or getattr(session,'_smart_snapshot',None) is not None:raise ValueError('Wait for the current account activity to finish before restoring its saved entry.')
 code,identity=_identity(getattr(session,'_initial',None))
 if payload['allyCode']!=code:raise ValueError('The requested account does not match the current connected account. No saved entry was changed.')
 record=_record(session)
 try:active=session.active()
 except RpcError as failure:
  if failure.code not in (4,5):raise RuntimeError('The current game session could not be verified. No saved entry was changed.') from None
  active=False
 except Exception:raise RuntimeError('The current game session could not be verified. No saved entry was changed.') from None
 if not active:raise RuntimeError('The current game session has expired. Sign in to this account in the official game and choose Link running game to restore its saved entry.')
 # A cached profile does not establish the identity of today's active auth.
 # This recovery is outside Smart; require one fresh compact native read.
 session._account_read_cache=None;session._account_enriched_cache=None;session._smart_final_scope=None
 try:profile=session.account(compact=True)
 except RpcError as failure:
  if failure.code in (4,5):raise RuntimeError('The current game session has expired. Sign in to this account in the official game and choose Link running game to restore its saved entry.') from None
  raise RuntimeError('The current account could not be verified. No saved entry was changed.') from None
 except Exception:raise RuntimeError('The current account could not be verified. No saved entry was changed.') from None
 if _identity(getattr(session,'_initial',None))!=(code,identity) or not isinstance(profile,dict) or str(profile.get('allyCode') or '')!=code or not isinstance(profile.get('name'),str) or not profile['name'].strip():raise ValueError('The verified account does not match the original connected account. No saved entry was changed.')
 if _record(session)!=record:raise ValueError('The connected sign-in changed during verification. No saved entry was changed; try restoring again.')
 store=session_store if store is None else store
 # A queued Link running game can save during an activity. Compare/create
 # under the Windows store's shared writer lock, never a separate load/save.
 atomic=getattr(store,'save_if_absent',None)
 if not callable(atomic):raise RuntimeError('This account store does not support safe current-session recovery. Link the running game to restore its saved entry.')
 try:outcome=atomic(record,code,profile['name'])
 except Exception:raise RuntimeError('Windows could not restore the saved account entry. The current connection is still in memory; try again before restarting the helper.') from None
 if outcome=='different':raise ValueError('This account already has a different saved sign-in. No saved entry was changed; refresh the account to use its newer saved connection.')
 if outcome not in ('created','already-saved'):raise RuntimeError('The saved account entry could not be confirmed. Refresh the account before trying again.')
 already_saved=outcome=='already-saved'
 session.saved_session=True
 profile.update(sessionSaved=True,requiresExe=False,connection=getattr(session,'connection_source','linked-client-session'))
 result=dict(running=False,error=None,restored=True,alreadySaved=already_saved,allyCode=code,name=profile['name'],sessionSaved=True,message='This verified connection is already saved.' if already_saved else 'Saved account entry restored from the verified current connection.')
 progress(dict(result))
 return profile,result
