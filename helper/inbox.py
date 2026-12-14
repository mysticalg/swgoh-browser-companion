"""Inbox decoding and bounded reward acceptance; no invitation or purchase actions."""
from pathlib import Path
import gzip,json,re
from protocol import decode,first,text,field
_loc=globals().get('_loc')
MOD_STORAGE=500 # native GameConstants.StatModMaxStorage
REWARD_TYPES={1,4,7,8,9,10,11,12,14,15,16,17,19,20,29}
CURRENCY={'GRIND':'Credits','PREMIUM':'Crystals','SOCIAL':'Ally points','SHIPGRIND':'Ship building materials','GRINDTICKET':'Sim tickets','PVPCURRENCY':'Squad Arena tokens','PVPSHIPCURRENCY':'Fleet Arena tokens','FORCEPOINT':'Cantina tokens','WARSHIPCURRENCY':'Galactic War tokens','GUILDCURRENCY':'Guild tokens','SHARDCURRENCY':'Shard Shop currency','ARENA_CURRENCY':'Arena tokens','EPISODE_CURRENCY':'Episode currency','ERA_CURRENCY':'Era currency','ERA_UPGRADE_CURRENCY':'Era upgrade currency'}
def localize(key,value='',params=()):
 global _loc
 if _loc is None:
  try:
   with gzip.open(Path(__file__).with_name('localization.json.gz'),'rt',encoding='utf8') as f:_loc=json.load(f)
  except (OSError,ValueError):_loc={}
 result=value or _loc.get(key,key)
 for raw in params:
  p=decode(raw);k=text(p,1);v=text(p,2);result=result.replace('{'+k+'}',v)
 result=result.replace('\\n','\n').replace('<br>','\n')
 return re.sub(r'\[(?:/?(?:b|i|u|s)|/?color[^\]]*|/?size[^\]]*|/?url[^\]]*|[0-9a-fA-F]{6}|-)\]','',result)
def reward(raw):
 r=decode(raw);id=text(r,1);kind=first(r,2,1);minimum=first(r,4);maximum=first(r,5,minimum)
 name=CURRENCY.get(id) if kind==3 else None
 name=name or localize('UNIT_'+id.split(':')[0]+'_NAME') if kind==2 else name
 return dict(id=id,type=kind,name=name or id or ('Mod' if kind==15 else f'Reward type {kind}'),minimum=minimum,maximum=maximum)
def mod_slots(initial):
 return max(0,MOD_STORAGE-len(decode(first(initial,5,b'')).get(13,[])))

def messages(initial,now):
 box=decode(first(initial,16,b''));out=[]
 for raw in box.get(1,[]):
  m=decode(raw);kind=first(m,8,1);start=first(m,11);expire=first(m,6);attachments=[reward(r) for r in m.get(7,[])];mod_ids={text(decode(r),1) for r in m.get(20,[])}
  for r in m.get(7,[]):
   item=decode(r)
   if first(item,2)==15 and first(item,7,b''):mod_ids.add(text(decode(first(item,7,b'')),1))
  mods=len(mod_ids);active=(not start or start<=now) and (not expire or expire>now)
  if not active:continue
  claimable=bool(text(m,1)) and kind in REWARD_TYPES and bool(attachments or mods) and not first(m,35,b'') and not first(m,36,b'')
  out.append(dict(id=text(m,1),subject=localize(text(m,2),text(m,3),m.get(28,[])) or 'Message',body=localize(text(m,4),text(m,5),m.get(29,[])),sender=localize(text(m,9),text(m,10)) or 'Galaxy of Heroes',type=kind,expiresAt=expire,startAt=start,rewards=attachments,mods=mods,claimable=claimable))
 rows=sorted(out,key=lambda m:(not m['claimable'],-m['startAt'],m['subject']))
 available=mod_slots(initial)
 for row in rows:
  if not row['claimable'] or not row['mods']:continue
  if row['mods']>available:
   row.update(claimable=False,storageBlocked=True,claimBlocked='Not enough mod storage; free space before claiming this message')
  else:available-=row['mods']
 return sorted(rows,key=lambda m:(not m['claimable'],-m['startAt'],m['subject']))
def claim_all(session):
 # Always select IDs from a fresh server snapshot, never from arbitrary browser input.
 before=session.account();eligible=[m for m in before['inbox'] if m['claimable']]
 accepted=[];failure=None
 for message in eligible:
  try:
   payload=field(1,message['id'])+field(2,0)+field(4,message['type'])
   session.rpc('PlayerRpc','UpdateInbox',payload)
   accepted.append(message['id'])
  except Exception:
   failure='A claim could not be confirmed. Processing stopped; refresh the inbox before trying again.';break
 try:
  after=session.account();remaining={m['id'] for m in after['inbox']};verified=[id for id in accepted if id not in remaining]
 except Exception:
  after=before;verified=[];failure='The server accepted some requests, but the refreshed inbox could not be checked. Refresh before trying again.'
 return after,dict(attempted=len(accepted)+(1 if failure and len(accepted)<len(eligible) else 0),claimed=len(verified),eligible=len(eligible),remaining=sum(m['claimable'] for m in after['inbox']),error=failure,unverified=len(accepted)-len(verified))
