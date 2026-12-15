"""Native territory replies and accepted persistent-defense projections.

Wire fields follow ProtoOutput 0.41.1 DeployUnits/JoinTerritoryEvent/
SaveTerritoryDefense responses. None of these responses contain InventoryDelta.
An accepted defense save returns an empty response; the submitted complete
layout is projected until the final full-account read verifies it.
"""
from protocol import decode,first,text
from receipt_state import has_unknown

REPLIES={
 ('TerritoryRpc','DeployUnits'):((),None,{1,2,4}),
 ('TerritoryRpc','JoinTerritoryEvent'):((),None,{1,2,3}),
 ('TerritoryRpc','SaveTerritoryDefense'):((),None,set()),
}

def apply(initial,pair,request,response):
 """Apply a supported state-only reply; caller owns the initial-data copy."""
 from smart_snapshot import upsert
 if pair not in REPLIES:raise ValueError('Unsupported territory reply')
 request=decode(request) if isinstance(request,(bytes,bytearray)) else request
 if not isinstance(request,dict) or not isinstance(response,dict) or has_unknown(response,REPLIES[pair][2]):
  raise ValueError('Unsupported territory reply fields')
 method=pair[1];changes={}
 if method=='SaveTerritoryDefense':
  if has_unknown(request,{1}) or len(request.get(1,[]))!=1:raise ValueError('Missing complete defense layout')
  raw=first(request,1,b'');layout=decode(raw)
  if not text(layout,1) or has_unknown(layout,{1,2}):raise ValueError('Unsupported defense layout')
  _layout_signature(raw) # Check zones/cells before publishing the projection.
  changes[76]=upsert(initial.get(76,[]),[raw])
 else:
  allowed={1,2,4,5,6,7} if method=='DeployUnits' else {1,5}
  identity=text(request,1);kind=first(request,5,9)
  if not identity or has_unknown(request,allowed) or kind not in (8,9,10):raise ValueError('Unsupported territory request')
  if method=='DeployUnits' and not text(request,2):raise ValueError('Missing territory deployment zone')
  fields={1:50,2:52,4 if method=='DeployUnits' else 3:56}
  expected={9:1,8:2,10:4 if method=='DeployUnits' else 3}[kind]
  if not any(text(decode(raw),1)==identity for raw in response.get(expected,[])):
   raise ValueError('Territory response omitted the requested map status')
  for source,target in fields.items():
   if response.get(source):changes[target]=upsert(initial.get(target,[]),response[source])
 initial.update(changes)

def _layout_signature(raw):
 layout=decode(raw);zones={}
 for raw_zone in layout.get(2,[]):
  zone=decode(raw_zone);number=first(zone,1);allowed=first(zone,3)
  if type(number) is not int or number<0 or number in zones or type(allowed) is not int or allowed<0:
   raise ValueError('Ambiguous defense zone')
  squads=[]
  for raw_squad in zone.get(2,[]):
   squad=decode(raw_squad)
   if first(squad,3,1)==4:continue
   units=[];cells=set()
   for raw_unit in squad.get(1,[]):
    unit=decode(raw_unit);base=text(unit,1);kind=first(unit,2,1);cell=first(unit,3)
    if not base or type(kind) is not int or type(cell) is not int or cell<0 or cell in cells:
     raise ValueError('Ambiguous defense unit cell')
    cells.add(cell);units.append((cell,base,kind))
   squads.append((text(squad,2),tuple(sorted(units))))
  zones[number]=(allowed,tuple(squads))
 return zones

def tournament_battle(initial,raw,*,event_id,match_id):
 """Apply only the native match returned for the admitted type-9 battle."""
 from smart_snapshot import upsert,encode
 match=decode(raw)
 if not event_id or type(match_id) is not int or first(match,8)!=match_id or not text(match,1):raise ValueError('Tournament battle returned a different match')
 events=[decode(r) for r in initial.get(56,[]) if text(decode(r),1)==event_id]
 if len(events)!=1 or first(events[0],3)!=match_id:raise ValueError('Tournament battle event identity is absent or ambiguous')
 event=events[0]
 previous=[decode(r) for r in event.get(2,[]) if first(decode(r),8)==match_id]
 if len(previous)!=1 or text(previous[0],1)!=text(match,1):raise ValueError('Tournament battle map identity changed')
 for tag in (2,3):
  if text(decode(first(previous[0],tag,b'')),1)!=text(decode(first(match,tag,b'')),1):raise ValueError('Tournament battle participant identity changed')
 event[2]=upsert(event.get(2,[]),[raw],key=lambda r:first(r,8))
 initial[56]=upsert(initial.get(56,[]),[encode(event)])

def verify(expected_initial,actual_initial):
 """Compare expected config IDs/zone squads, ignoring action normalization.

 Additional server configurations and empty default zones are irrelevant.
 Missing/changed expected zones, units, leaders or datacrons fail verification.
 """
 try:
  expected={};actual={}
  for source,target in ((expected_initial,expected),(actual_initial,actual)):
   for raw in source.get(76,[]):
    identity=text(decode(raw),1)
    if not identity:continue
    if identity in target:raise ValueError('Duplicate defense config')
    target[identity]=_layout_signature(raw)
  for identity,zones in expected.items():
   observed=actual.get(identity)
   if observed is None or any(observed.get(number)!=value for number,value in zones.items()):return False
   if any(squads for number,(_,squads) in observed.items() if number not in zones):return False
  return True
 except (ValueError,TypeError,IndexError,KeyError):return False
