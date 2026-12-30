"""Owned feat items only: no purchases, paid removals or consumable overwrites."""
import gzip,json
from pathlib import Path
from protocol import decode,first,text,field
with gzip.open(Path(__file__).with_name('conquest-items.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)

def status(initial):return decode(first(initial,71,b''))
def instances(c,tag):return [decode(r) for r in c.get(tag,[])]

def plan(initial,strategy):
 c=status(initial);kind=strategy['kind']
 if kind=='disk-assists':
  definition=strategy['disk']
  if any(text(r,2)==definition for r in instances(c,9)):return dict(ready=True,action=None)
  item=next((r for r in instances(c,10) if text(r,2)==definition),None)
  if item is None:return dict(ready=False,reason='Requires the owned Booming Voice disk; earn Dark Master’s Training first or select the disk if offered')
  costs=[DATA['artifacts'].get(text(r,2),{}).get('cost') for r in instances(c,9)]+[DATA['artifacts'].get(definition,{}).get('cost')]
  if any(type(cost) is not int or cost<=0 for cost in costs):return dict(ready=False,reason='Equipped disk capacity is not verified')
  if sum(costs)>DATA['powerLimit']:return dict(ready=False,reason='Not enough free disk capacity; automatic paid unequips are disabled')
  return dict(ready=True,action='equip',id=text(item,1),definition=definition)
 if kind=='consumable-battle':
  definition=strategy['consumable'];meta=DATA['consumables'].get(definition,{})
  if meta.get('type')!='tech' or meta.get('uses')!=1 or meta.get('seconds')!=0:return dict(ready=False,reason='The current native Cooling Systems use metadata is not supported')
  if any(text(r,2)==definition and first(r,4)>0 for r in instances(c,13)):return dict(ready=True,action=None)
  if any(DATA['consumables'].get(text(r,2),{}).get('type')=='tech' for r in instances(c,13)):return dict(ready=False,reason='Another Tech is active; it will not be overwritten')
  item=next((r for r in instances(c,12) if text(r,2)==definition),None)
  if item is None:return dict(ready=False,reason='Requires owned Deployable Cooling Systems; earn the Stormtrooper (Concept) feat first')
  return dict(ready=True,action='activate',id=text(item,1),definition=definition)
 return dict(ready=True,action=None)

def refresh(session):
 before=status(session._initial);response=session.rpc('ConquestRpc','GetConquestStatus')
 # Standalone native sessions do not have Smart's response projector.
 if getattr(session,'_smart_snapshot',None) is None:
  import smart_conquest_updates
  smart_conquest_updates.apply(session._initial,('ConquestRpc','GetConquestStatus'),b'',response)
 after=status(session._initial)
 if tuple(first(before,k) for k in (6,7,8))!=tuple(first(after,k) for k in (6,7,8)):raise ValueError('Conquest item status belongs to a different event/difficulty')
 return session.account()

def prepare(session,profile,strategies,results):
 done=set()
 for strategy in strategies:
  kind=strategy['kind']
  if kind not in ('disk-assists','consumable-battle') or kind in done:continue
  done.add(kind);p=plan(session._initial,strategy)
  if not p['ready']:raise ValueError(p['reason'])
  if p.get('action') is None:continue
  before={r['type']:r['quantity'] for r in profile.get('currencies',[])}
  energy=next((r['current'] for r in profile.get('energy',[]) if r['type']==7),None)
  method='UpdateArtifact' if p['action']=='equip' else 'UseConsumable'
  session.rpc('ConquestRpc',method,field(1,p['id']));profile=refresh(session)
  after={r['type']:r['quantity'] for r in profile.get('currencies',[])}
  if any(after.get(k,0)<v for k,v in before.items()):raise RuntimeError('Unexpected currency debit while preparing a free owned Conquest item; stopped without retrying')
  current_energy=next((r['current'] for r in profile.get('energy',[]) if r['type']==7),None)
  if energy is not None and current_energy is not None and current_energy<energy:raise RuntimeError('Unexpected energy debit while preparing a free owned Conquest item; stopped without retrying')
  verified=plan(session._initial,strategy)
  if not verified['ready'] or verified.get('action') is not None:raise RuntimeError('Conquest item activation/equip was not confirmed; stopped without retrying')
  results.append(dict(activity=('Equip Booming Voice' if p['action']=='equip' else 'Activate owned Deployable Cooling Systems'),status='completed',ownedItem=p['id'],confirmationSource='native Conquest status',crystalsSpent=0))
 return profile
