"""Use saved Arena teams and free attempts; never purchase resets or wait through cooldowns."""
from protocol import decode,first,text,field,RpcError
from battles import enter_and_report_win
from farming import energy
from rewards import RewardTotals

def run(session,payload,progress):
 if set(payload)-{'maxBattles'}:raise ValueError('Unknown Arena option')
 maximum=payload.get('maxBattles',5)
 if type(maximum)!=int or not 1<=maximum<=5:raise ValueError('Choose 1–5 free battles per Arena')
 profile=session.account();results=[];totals=RewardTotals();error=None
 for combat,label,kind in ((1,'Squad Arena',2),(2,'Fleet Arena',4)):
  for _ in range(maximum):
   available=energy(profile,kind)
   if available<=0:results.append(dict(activity=label,status='blocked',reason='No free attempts returned'));break
   own=session.rpc('PlayerRpc','GetPlayerArenaProfile',field(1,text(session._initial,1)));tab=next((decode(r) for r in own.get(5,[]) if first(decode(r),1,1)==combat),{})
   team=first(tab,3,b'');before=first(tab,2)
   if not team:results.append(dict(activity=label,status='blocked',reason='Save an Arena team in the game first'));break
   matches=session.rpc('MatchMakingRpc','FindPlayer',field(4,combat));opponent=next((decode(r) for r in matches.get(1,[]) if text(decode(r),1)),None)
   if not opponent:results.append(dict(activity=label,status='blocked',reason='No opponent returned'));break
   try:
    profile,response=enter_and_report_win(session,field(4,team)+field(7,2)+field(8,text(opponent,1)),2);totals.receive(response)
    updated=session.rpc('PlayerRpc','GetPlayerArenaProfile',field(1,text(session._initial,1)));after=next((first(decode(r),2) for r in updated.get(5,[]) if first(decode(r),1,1)==combat),before)
    verified=bool(before and after and after<before)
    results.append(dict(activity=label,status='rank improved' if verified else 'unverified',rankBefore=before,rankAfter=after))
    if not verified:error='Arena rank improvement could not be confirmed; stopped without retrying';break
   except RpcError as failure:results.append(dict(activity=label,status='blocked',reason=f'Server code {failure.code}; cooldown or eligibility may apply'));break
   progress(dict(results=list(results),running=True,**totals.snapshot()))
  if error:break
 return profile,dict(results=results,running=False,error=error,**totals.snapshot())
