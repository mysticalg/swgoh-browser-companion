"""Cooperative cancellation across nested routines, at RPC/progress boundaries."""
import threading,secrets
READ_ONLY={('AuthRpc','IsSessionActive'),('PlayerRpc','GetInitialData'),('BattleRpc','GetEvents'),('PlayerRpc','GetPlayerArenaProfile'),('LeaderboardRpc','GetLeaderboard'),('MatchMakingRpc','FindPlayer')}
class Cancelled(BaseException):
 """Intentionally bypass nested Exception handlers that might continue a batch."""
class Control:
 def __init__(self,action):
  self.id=secrets.token_urlsafe(16);self.action=action;self.cancel=threading.Event();self.status='running';self.uncertain=False;self.completed=0
 def checkpoint(self):
  if self.cancel.is_set() or self.uncertain:raise Cancelled()
 def request_cancel(self):self.cancel.set();self.status='cancelling'
 def public(self):return dict(id=self.id,action=self.action,status=self.status,cancelRequested=self.cancel.is_set(),uncertain=self.uncertain,completedRequests=self.completed)
 def rpc(self,callback,service,method,payload):
  mutation=(service,method) not in READ_ONLY
  if mutation:self.checkpoint()
  try:value=callback(service,method,payload)
  except Exception as e:
   from protocol import RpcError
   if mutation and not isinstance(e,RpcError):self.uncertain=True
   raise
  if mutation:self.completed+=1
  return value
