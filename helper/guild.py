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
 for _ in range(100):
  available=[a for a in raid_actions(session._initial) if a['key'] not in seen]
  if not available:break
  action=available[0];seen.add(action['key'])
  try:
   response=session.rpc(action['service'],action['method'],action['payload']);totals.receive(response);profile=session.account()
   verified=action['key'] not in {a['key'] for a in raid_actions(session._initial)}
   results.append(dict(activity=action['title'],status='claimed' if verified else 'unverified'))
   if not verified:error='The reward claim could not be confirmed. Stopped without retrying.';break
  except RpcError as failure:
   error=f'Raid reward rejected by the server (code {failure.code}).';break
  except Exception:
   error='A raid reward could not be confirmed. Refresh before retrying.';break
  progress(dict(results=list(results),running=True,**totals.snapshot()))
 return profile,dict(results=results,running=False,error=error,**totals.snapshot())
