"""Guild raid overview and explicitly requested earned personal reward claims."""
from protocol import decode,first,text,RpcError
from free_rewards import raid_actions,numbers,seconds
from rewards import RewardTotals

def overview(initial):
 guild=decode(first(initial,40,b''));profile=decode(first(guild,1,b''));player=text(initial,1);raids=[]
 for raw in guild.get(4,[]):
  raid=decode(raw);member=next((decode(m) for m in raid.get(23,[]) if text(decode(m),1)==player),{})
  score=first(member,2);claimed=set(numbers(raid.get(30,[])));tiers=[]
  for raw_tier in decode(first(raid,31,b'')).get(2,[]):
   tier=decode(raw_tier);rank=first(tier,1)
   if rank>0 and (tier.get(3) or tier.get(4)):tiers.append(dict(points=rank,claimed=rank in claimed,earned=bool(member) and score>=rank))
  raids.append(dict(id=text(raid,1),state={1:'In progress',2:'Tallying',3:'Complete',4:'Expired',5:'Finishing'}.get(first(raid,17,1),'Unknown'),personalPoints=score,guildPoints=first(raid,28),participated=bool(first(raid,15)),eligibleForRewards=bool(first(raid,19)),endsAt=seconds(first(raid,2)),tiers=tiers))
 return dict(name=text(profile,2),inGuild=bool(text(profile,1)),raids=raids,claimable=len(raid_actions(initial)))

def claim_rewards(session,payload,progress):
 if payload:raise ValueError('This action does not accept options')
 profile=session.account();results=[];totals=RewardTotals();error=None;seen=set()
 while len(seen)<100:
  available=list({a['key']:a for a in raid_actions(session._initial) if a['key'] not in seen}.values())[:min(20,100-len(seen))]
  if not available:break
  attempted=[]
  for action in available:
   seen.add(action['key']);attempted.append(action)
   try:
    response=session.rpc(action['service'],action['method'],action['payload'])
    if not isinstance(response,dict):raise ValueError('Missing claim response')
    totals.receive(response)
   except RpcError as failure:
    error=f'Raid reward rejected by the server (code {failure.code}).';break
   except Exception:
    error='A raid reward could not be confirmed. Stopped without retrying.';break
  # Reconcile all sent claims, including an ambiguous final request. Absence
  # from the ready list is insufficient: require the exact raid instance flag.
  saved=set()
  try:
   profile=session.account()
   for raw in decode(first(session._initial,40,b'')).get(4,[]):
    raid=decode(raw)
    saved.update('raid:'+text(raid,1)+':'+text(raid,11)+':'+str(rank) for rank in numbers(raid.get(30,[])))
  except Exception:
   error=error or 'The raid reward batch could not be confirmed. Stopped without retrying.'
  for action in attempted:
   verified=action['key'] in saved
   results.append(dict(activity=action['title'],status='claimed' if verified else 'unverified'))
   if not verified:error=error or 'The reward claim could not be confirmed. Stopped without retrying.'
  progress(dict(results=list(results),running=True,**totals.snapshot()))
 return profile,dict(results=results,running=False,error=error,**totals.snapshot())
  if error:break
 if not error and len(seen)==100 and raid_actions(session._initial):error='More earned raid rewards remain after the claim safety limit.'
