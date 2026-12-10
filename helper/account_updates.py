"""Publish confirmed resources without another RPC; reuse adjacent read snapshots.

The existing Session class is patched in place so a linked session survives an
idle feature reload. No authenticated request, payload or credential is stored
in the public progress state.
"""
import copy,functools,sys,time,uuid

_state=None
_lock=None
RESOURCE_FIELDS=('currencies','energy','serverTime','balanceSyncedAt','balanceRevision','portraitId')
READ_ONLY_RPC={('AuthRpc','IsSessionActive'),('BattleRpc','GetEvents'),('PlayerRpc','GetPlayerArenaProfile'),('LeaderboardRpc','GetLeaderboard'),('MatchMakingRpc','FindPlayer'),('TerritoryRpc','GetTerritoryMapStatuses')}

def bind(state,lock):
 global _state,_lock
 _state,_lock=state,lock

def publish(session,profile):
 if _state is None or _lock is None:return
 with _lock:
  current=_state.get('profile')
  if not _state.get('connected') or _state.get('session') is not session or not current:return
  if current.get('allyCode')!=profile.get('allyCode'):return
  _state['profile']={**current,**{key:copy.deepcopy(profile[key]) for key in RESOURCE_FIELDS if key in profile}}

def operation_scope():
 import operation_progress
 run=getattr(operation_progress._local,'run',None)
 return run['id'] if run else None

def install(session_class=None):
 if session_class is None:
  from protocol import Session
  session_class=Session
 if session_class.__dict__.get('_account_updates_installed'):return
 original_account,original_rpc=session_class.account,session_class.rpc

 @functools.wraps(original_rpc)
 def rpc(self,*args,**kwargs):
  # Read-only lookups do not invalidate an adjacent snapshot. Any mutation,
  # including a failed/uncertain write, forces a fresh server verification.
  if tuple(args[:2]) not in READ_ONLY_RPC:self._account_read_cache=None
  return original_rpc(self,*args,**kwargs)

 @functools.wraps(original_account)
 def account(self,compact=False):
  scope=operation_scope();cached=getattr(self,'_account_read_cache',None)
  if scope and cached and cached[0]==scope and 0<=time.monotonic()-cached[1]<5:
   profile=copy.deepcopy(cached[2])
   return profile if compact else self.enrich_profile(profile)
  profile=original_account(self,compact=True)
  if not hasattr(self,'_account_revision_epoch'):
   self._account_revision_epoch=uuid.uuid4().hex;self._account_revision=0
  self._account_revision+=1
  revision=f'{self._account_revision_epoch}:{self._account_revision}'
  profile.update(snapshotRevision=revision,balanceRevision=revision,balanceSyncedAt=profile.get('syncedAt',time.time()))
  self._account_read_cache=(scope,time.monotonic(),copy.deepcopy(profile)) if scope else None
  publish(self,profile)
  return profile if compact else self.enrich_profile(profile)

 session_class.rpc=rpc;session_class.account=account
 session_class._account_updates_installed=True

def refresh():
 install()
 server=sys.modules.get('__main__')
 if getattr(server,'PORT',None)==5185 and hasattr(server,'state') and hasattr(server,'lock'):bind(server.state,server.lock)
