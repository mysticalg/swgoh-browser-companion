"""Quest-aware Coliseum attempts using the native current boss and loaned squad."""
from protocol import decode,first,text,account_snapshot,finish_snapshot,RpcError
from activities import coliseum_plan
from objectives import overview
from battles import retreat_payload
from operation_log import emit
import battle_entry_rejections as entry_rejections
def needed(initial,profile):
 quests=[q for q in overview(initial,profile['serverTime']) if not q['claimed'] and not q.get('progressComplete') and ('coliseum' in q['description'].lower() or any('coliseum' in t['description'].lower() and t['current']<t['target'] for t in q['tasks']))]
 daily=any('coliseum' in q['description'].lower() and not q.get('claimed') and q.get('current',0)<q.get('target',0) for q in profile.get('dailies',[]))
 return bool(quests) or daily
def counters(initial):return {text(decode(r),1):first(decode(r),2) for r in initial.get(21,[])}
def run(session,payload,progress):
 if set(payload)-{'maxBattles'}:raise ValueError('Unknown Coliseum option')
 maximum=payload.get('maxBattles',3)
 if type(maximum)!=int or not 1<=maximum<=20:raise ValueError('Choose 1–20 Coliseum attempts')
 profile=account_snapshot(session);results=[];error=None
 for _ in range(maximum):
  if not needed(session._initial,profile):break
  request=coliseum_plan(session._initial,profile['serverTime'])
  if not request:results.append(dict(activity='Coliseum',status='blocked',reason='No active boss and eligible loaned squad could be verified'));break
  skipped=entry_rejections.reason(session,'Coliseum',request)
  if skipped:results.append(dict(activity='Coliseum',status='blocked',reason=skipped));break
  started=False
  before=counters(session._initial);emit('Coliseum: entering the current boss');progress(dict(current='Coliseum battle',results=list(results),running=True))
  try:
   data=first(session.rpc('BattleRpc','BattleStart',request),1,b'')
   if not data:raise RuntimeError()
   started=True
   session.rpc('BattleRpc','BattleFinish',retreat_payload(data,11));profile=account_snapshot(session)
   after=counters(session._initial);advanced=any(v>before.get(k,0) for k,v in after.items())
   results.append(dict(activity='Coliseum',status='progress verified' if advanced else 'no quest progress'))
   if not advanced:break
  except RpcError as failure:
   if not started and failure.code==9:results.append(dict(activity='Coliseum',status='blocked',reason=entry_rejections.remember(session,'Coliseum',request,9)))
   else:error=f'Coliseum rejected (server code {failure.code}); no automatic retry'
   break
  except Exception:error='Coliseum attempt could not be confirmed; stopped without retrying';break
 return finish_snapshot(session,profile),dict(results=results,running=False,error=error)
