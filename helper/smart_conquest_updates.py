"""Native Conquest state receipts used by Smart's private local snapshot.

Schemas: recovered 0.41.1 ProtoOutput declarations. Inventory deltas are
returned separately so the shared inventory adapter applies them exactly once.
"""
import copy
from protocol import decode,first,text,field
from receipt_state import has_unknown

ALLOWED_FIELDS={
 ('ConquestRpc','JoinConquest'):{1,2},
 ('ConquestRpc','ClaimImmediateReward'):{1},
 ('ConquestRpc','SelectArtifact'):{1,3},
 ('ConquestRpc','SelectMerchantNode'):{1},
 ('ConquestRpc','GetConquestStatus'):{1,2},
 ('ConquestRpc','UpdateArtifact'):{1,2,3,4},
 ('ConquestRpc','UseConsumable'):{1,2,3},
}
PAIRS=frozenset(ALLOWED_FIELDS)
DIFFICULTIES={8:'I_DIFF',9:'II_DIFF',10:'III_DIFF',11:'IV_DIFF',12:'V_DIFF',13:'VI_DIFF'}

def _encode(row):return b''.join(field(tag,value) for tag,values in row.items() for value in values)

def _replace(rows,raw,key=lambda row:text(row,1)):
 identity=key(decode(raw))
 if identity in ('',b'',None):raise ValueError('Missing Conquest record identity')
 output=[];seen=False
 for old in rows:
  if key(decode(old))!=identity:output.append(old)
  elif not seen:output.append(raw);seen=True
 if not seen:output.append(raw)
 return output

def _numbers(values):
 output=[]
 for value in values:
  if type(value) is int:numbers=[value]
  elif isinstance(value,bytes):
   numbers=[];number=shift=0
   for byte in value:
    if shift>=35:raise ValueError('Invalid Conquest int32')
    number|=(byte&127)<<shift
    if byte<128:numbers.append(number);number=shift=0
    else:shift+=7
   if shift:raise ValueError('Truncated Conquest int32')
  else:raise ValueError('Invalid Conquest int32')
  if any(type(number) is not int or not 0<=number<2**31 for number in numbers):raise ValueError('Invalid Conquest int32 range')
  output.extend(numbers)
 return output

def _validate(pair,response):
 if not isinstance(response,dict) or has_unknown(response,ALLOWED_FIELDS[pair]):raise ValueError('Unsupported Conquest response fields')

def inventory_deltas(pair,response):
 """Extract only ClaimImmediateReward's top-level InventoryDelta field."""
 if pair not in PAIRS:return ()
 _validate(pair,response)
 return tuple(response.get(1,())) if pair==('ConquestRpc','ClaimImmediateReward') else tuple(response.get(3,())) if pair==('ConquestRpc','UpdateArtifact') else ()

def _context(status):
 if not text(status,6) or not text(status,8) or first(status,7) not in DIFFICULTIES:raise ValueError('Missing active Conquest context')

def point_credit(initial,values):
 """Validate native ConquestPoint notifications; progress remains receipt-derived.

 These are not CurrencyItems. Saved node ratings and ChallengeProgress flags
 own the keycard total; adding these again would double-count feat rewards.
 """
 _context(decode(first(initial,71,b'')))
 return sum(_numbers(values))

def item_credit(initial,source,values):
 """Project owned native consumable/artifact instances granted by free rewards."""
 working=copy.deepcopy(initial);status=decode(first(working,71,b''));_context(status)
 if source not in (23,24):raise ValueError('Unknown Conquest inventory item')
 target=12 if source==23 else 10;allowed={1,2,3,4,5} if source==23 else {1,2,3}
 seen=set()
 for raw in values:
  item=decode(raw);identity=text(item,1);definition=text(item,2)
  if not identity or not definition or identity in seen or has_unknown(item,allowed):raise ValueError('Invalid Conquest reward item')
  for tag,rows in item.items():
   if len(rows)!=1:raise ValueError('Ambiguous Conquest reward item field')
   if tag in ({1,2,3} if source==23 else {1,2}):
    if not isinstance(rows[0],bytes):raise ValueError('Invalid Conquest reward item text')
   elif type(rows[0]) is not int or not 0<=rows[0]<2**63:raise ValueError('Invalid Conquest reward item value')
  if source==24 and any(text(decode(r),1)==identity for r in status.get(9,[])):raise ValueError('Conquest artifact credit is already equipped')
  seen.add(identity);status[target]=_replace(status.get(target,[]),raw)
 working[71]=[_encode(status)];initial.clear();initial.update(working)

def _complete_node(status,identifier):
 _context(status);parts=identifier.split(':')
 if len(parts)!=5 or parts[:3]!=['CONQUEST',text(status,8),DIFFICULTIES[first(status,7)]] or not all(parts[3:]):raise ValueError('Conquest node context changed')
 sector,node=parts[3:];key=lambda row:(text(row,3),text(row,2))
 old=next((decode(raw) for raw in status.get(11,[]) if key(decode(raw))==(sector,node)),{})
 old.update({1:[max(4,first(old,1))],2:[node.encode()],3:[sector.encode()]})
 status[11]=_replace(status.get(11,[]),_encode(old),key)

def cost(initial,request):
 """Return a known native Conquest BattleStart energy debit, else None.

 The owner must stop if this returns None for a Conquest battle that omitted
 authoritative Player energy. Other battle types belong to their own adapter.
 """
 request=decode(request) if isinstance(request,bytes) else request
 if first(request,7,1)!=10:return None
 identifier=decode(first(request,1,b''));status=decode(first(initial,71,b''))
 definition=text(identifier,2);difficulty=first(identifier,4);sector=text(identifier,3);node=text(identifier,5)
 if text(identifier,1)!='CONQUEST' or (definition,difficulty)!=(text(status,8),first(status,7)):return None
 if request.get(5) or request.get(6):
  if text(request,5)+':'+text(request,6)!=text(status,6):return None
 import conquest
 definitions=conquest.DATA['definitions'].get(definition,{}).get('difficulties',{}).get(str(difficulty),{})
 sectors=[row for row in definitions.get('sectors',[]) if row['id']==sector]
 if len(sectors)!=1:return None
 nodes=[row for row in sectors[0].get('nodes',[]) if row['id']==node]
 if len(nodes)!=1:return None
 mission=conquest.DATA['missions'].get(nodes[0].get('conquestMissionId'),{});prices=mission.get('cost',[])
 if mission.get('conditionalCost') or len(prices)!=1:return None
 price=prices[0];amount=price.get('minQuantity')
 if price.get('type')!=8 or price.get('id')!='CONQUEST' or type(amount) is not int or amount<=0 or price.get('maxQuantity')!=amount:return None
 return 7,amount

def apply_battle_finish(initial,payload,response,identifier=None):
 """Project native BattleFinish fields24 stamina and25 node status.

 Pass the held BattleStart mission identifier when available so the returned
 node is checked against the mission actually submitted. No win is predicted.
 """
 request=decode(payload) if isinstance(payload,bytes) else payload
 if first(request,7,1)!=10 or not (response.get(24) or response.get(25)):return False
 working=copy.deepcopy(initial);status=decode(first(working,71,b''));_context(status)
 if response.get(25):
  if len(response[25])!=1:raise ValueError('Ambiguous Conquest battle node receipt')
  node=decode(response[25][0]);progress=first(node,1)
  if has_unknown(node,{1,2,3}) or not text(node,2) or not text(node,3) or type(progress) is not int or not 1<=progress<=7:raise ValueError('Invalid Conquest battle node receipt')
  if identifier is not None:
   mission=decode(identifier)
   if (text(mission,1),text(mission,2),first(mission,4),text(mission,3),text(mission,5))!=('CONQUEST',text(status,8),first(status,7),text(node,3),text(node,2)):raise ValueError('Conquest battle node does not match its entry')
  status[11]=_replace(status.get(11,[]),response[25][0],lambda row:(text(row,3),text(row,2)))
 seen=set()
 for raw in response.get(24,[]):
  stamina=decode(raw);identity=text(stamina,1);remaining=first(stamina,2);refreshed=first(stamina,4)
  if not identity or identity in seen or has_unknown(stamina,{1,2,4}) or type(remaining) is not int or not 0<=remaining<=100 or type(refreshed) is not int or refreshed<0:raise ValueError('Invalid Conquest stamina receipt')
  seen.add(identity);status[14]=_replace(status.get(14,[]),raw)
 working[71]=[_encode(status)];initial.clear();initial.update(working)
 return True

def matches(expected,actual):
 """Check projected Conquest state against the final full account read.

 Claimed flags, nodes and owned disks may advance; stamina may regenerate.
 Disk moves between equipped and unequipped lists retain ownership.
 """
 if not expected.get(71):return True
 try:
  prior=decode(first(expected,71,b''));fresh=decode(first(actual,71,b''))
  if any(first(prior,tag)!=first(fresh,tag) for tag in (6,7,8)):return False
  for tag in (18,20):
   if not set(_numbers(prior.get(tag,[])))<=set(_numbers(fresh.get(tag,[]))):return False
  nodes={(text(decode(raw),3),text(decode(raw),2)):first(decode(raw),1,1) for raw in fresh.get(11,[])}
  if any(nodes.get((text(decode(raw),3),text(decode(raw),2)),1)<first(decode(raw),1,1) for raw in prior.get(11,[])):return False
  stamina={text(decode(raw),1):first(decode(raw),2) for raw in fresh.get(14,[])}
  if any(stamina.get(text(decode(raw),1),100)<first(decode(raw),2) for raw in prior.get(14,[])):return False
  owned={text(decode(raw),1) for tag in (9,10) for raw in fresh.get(tag,[])}
  if not {text(decode(raw),1) for tag in (9,10) for raw in prior.get(tag,[])}<=owned:return False
  consumables={(text(decode(raw),1),text(decode(raw),2)) for tag in (12,13) for raw in fresh.get(tag,[])}
  if not {(text(decode(raw),1),text(decode(raw),2)) for raw in prior.get(12,[])}<=consumables:return False
  choices={text(decode(raw),1):first(decode(raw),2) for raw in fresh.get(17,[])}
  return all(choices.get(text(decode(raw),1))==first(decode(raw),2) for raw in prior.get(17,[]))
 except (ValueError,TypeError,KeyError,IndexError):return False

def apply(initial,pair,payload,response):
 """Validate and project a supported receipt in-place; return whether handled.

 No inventory receipt is applied here. Call inventory_deltas (or the normal
 top-level field1 adapter for claims) once in the owning snapshot adapter.
 Invalid input raises ValueError and leaves initial untouched.
 """
 if pair not in PAIRS:return False
 _validate(pair,response);request=decode(payload);working=copy.deepcopy(initial);method=pair[1]
 status=decode(first(working,71,b''))
 if method=='JoinConquest':
  returned=decode(first(response,1,b''));_context(returned)
  if first(returned,7)!=first(request,1) or text(returned,6)!=text(request,2):raise ValueError('Joined Conquest does not match the request')
  working[71]=[_encode(returned)]
  reset={value.decode('utf8') for value in response.get(2,[])}
  if '' in reset:raise ValueError('Missing reset store item identity')
  if reset:
   stats=decode(first(working,19,b''));stats[1]=[raw for raw in stats.get(1,[]) if text(decode(raw),1) not in reset];working[19]=[_encode(stats)]
 elif method=='GetConquestStatus':
  if not response.get(1) and not response.get(2):raise ValueError('Missing Conquest status receipt')
  if response.get(1):
   if len(response[1])!=1:raise ValueError('Ambiguous Conquest status receipt')
   returned=decode(response[1][0]);_context(returned)
   if text(status,6) and any(first(status,k)!=first(returned,k) for k in (6,7,8)):raise ValueError('Conquest status event/difficulty changed')
   working[71]=list(response[1])
  if response.get(2):
   if len(response[2])!=1:raise ValueError('Ambiguous Conquest energy receipt')
   energy=decode(response[2][0])
   if first(energy,1,1)!=7:raise ValueError('Conquest status returned another energy type')
   player=decode(first(working,2,b''));player[4]=_replace(player.get(4,[]),response[2][0],lambda row:first(row,1,1));working[2]=[_encode(player)]
 elif method=='UpdateArtifact':
  _context(status)
  if set(request)!={1} or not request[1] or any(not isinstance(v,bytes) or not v for v in request[1]):raise ValueError('Only owned disk equips without removals are supported')
  before={text(decode(r),1):text(decode(r),2) for tag in (9,10) for r in status.get(tag,[])}
  old_equipped={text(decode(r),1) for r in status.get(9,[])};returned={};equipped=set()
  for source,target in ((1,9),(2,10)):
   for raw in response.get(source,[]):
    item=decode(raw);identity=text(item,1);definition=text(item,2)
    if not identity or not definition or identity in returned or has_unknown(item,{1,2,3}) or before.get(identity)!=definition:raise ValueError('Conquest disk response changed an owned instance')
    returned[identity]=definition
    if target==9:equipped.add(identity)
   status[target]=list(response.get(source,[]))
  if set(returned)!=set(before) or not old_equipped<=equipped or not {v.decode('utf8') for v in request[1]}<=equipped:raise ValueError('Conquest disk equip was not confirmed')
  working[71]=[_encode(status)]
 elif method=='UseConsumable':
  _context(status)
  if set(request)!={1} or len(request[1])!=1:raise ValueError('Only an owned party Tech can be activated')
  item=next((decode(r) for r in status.get(12,[]) if text(decode(r),1)==text(request,1)),None)
  if not item or text(item,2)!='deployablecoolingsystems_tech_overcharged':raise ValueError('Unsupported owned consumable activation')
  for raw in response.get(1,[]):
   row=decode(raw)
   if not text(row,1) or has_unknown(row,{1,2,4}) or type(first(row,2)) is not int or not 0<=first(row,2)<=100:raise ValueError('Invalid consumable stamina observation')
  if response.get(3):
   if len(response[3])!=1 or first(decode(response[3][0]),1,1)!=7:raise ValueError('Consumable returned another energy type')
  if response.get(2) and (len(response[2])!=1 or type(first(response,2)) is not int or first(response,2)<0):raise ValueError('Invalid Tech expiry receipt')
  # This RPC acknowledges the owned item; it does not return the new active
  # consumable list. The caller must read GetConquestStatus before any battle.
 elif method=='ClaimImmediateReward':
  _context(status)
  if not response.get(1):raise ValueError('Missing Conquest reward inventory receipt')
  regular=_numbers(request.get(2,[]));premium=_numbers(request.get(3,[]))
  if not regular and not premium:raise ValueError('Missing supported Conquest reward rank')
  if any(rank<=0 for rank in regular+premium):raise ValueError('Invalid Conquest reward rank')
  for target,ranks in ((18,regular),(20,premium)):
   previous=_numbers(status.get(target,[]));status[target]=list(dict.fromkeys(previous+ranks))
  working[71]=[_encode(status)]
 elif method=='SelectArtifact':
  identifier=text(request,1);index=first(request,2)
  if type(index) is not int or index<0:raise ValueError('Invalid Conquest disk choice')
  artifact=decode(first(response,1,b''))
  if not text(artifact,1) or not text(artifact,2):raise ValueError('Missing Conquest artifact receipt')
  selection=decode(first(response,3,b'')) if response.get(3) else {1:[identifier.encode()],2:[index]}
  if text(selection,1)!=identifier or first(selection,2)!=index:raise ValueError('Conquest disk selection did not match the request')
  _complete_node(status,identifier)
  status[10]=_replace(status.get(10,[]),response[1][0]);status[17]=_replace(status.get(17,[]),_encode(selection));working[71]=[_encode(status)]
 elif method=='SelectMerchantNode':
  identifier=text(request,1)
  if text(response,1)!=identifier or not identifier:raise ValueError('Conquest merchant receipt did not match the request')
  _complete_node(status,identifier);working[71]=[_encode(status)]
 initial.clear();initial.update(working)
 return True
