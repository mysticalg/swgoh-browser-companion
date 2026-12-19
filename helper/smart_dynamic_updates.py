"""Native non-inventory dynamic pushes for Smart's held account state."""
import copy
from protocol import decode,first,text,field
from receipt_state import has_unknown

KINDS=frozenset({5,12,14,15,16})

def _encode(row):return b''.join(field(tag,value) for tag,values in row.items() for value in values)

def _upsert(rows,updates,key,removed=()):
 replacements={};removed=set(removed)
 for raw in updates:
  identity=key(decode(raw))
  if identity in replacements:raise ValueError('Duplicate dynamic record identity')
  replacements[identity]=raw
 output=[];seen=set()
 for raw in rows:
  identity=key(decode(raw))
  if identity in removed:continue
  if identity not in replacements:output.append(raw)
  elif identity not in seen:output.append(replacements[identity]);seen.add(identity)
 output.extend(raw for identity,raw in replacements.items() if identity not in seen and identity not in removed)
 return output

def _allowed(update,fields,label):
 if has_unknown(update,fields):raise ValueError('Unsupported '+label+' fields')

def apply(initial,kind,update):
 """Apply one known push atomically; return False for an unknown push type.

 kind18 INVENTORYUPDATE is deliberately unsupported: schema declarations do
 not establish whether a push delta duplicates a method's inventory receipt.
 """
 if kind not in KINDS:return False
 update=decode(update) if isinstance(update,bytes) else update
 working=copy.deepcopy(initial)
 if kind==5:
  _allowed(update,{1},'game-event update')
  for raw in update.get(1,[]):
   if not text(decode(raw),1):raise ValueError('Missing updated event identity')
  working[13]=_upsert(working.get(13,[]),update.get(1,[]),lambda row:text(row,1))
 elif kind==12:
  _allowed(update,{1,2},'season-status update');removed=[];rows=[];key=lambda row:(text(row,1),text(row,2))
  for raw in update.get(2,[]):
   row=decode(raw);_allowed(row,{1,2},'season-status removal')
   if not text(row,1):raise ValueError('Missing removed season identity')
   removed.append(key(row))
  for raw in update.get(1,[]):
   row=decode(raw);_allowed(row,{1,2,3,5,6,8,9,10,11,12,13},'season status')
   if not text(row,1) or first(row,12) not in (0,1):raise ValueError('Invalid updated season identity or removal flag')
   if first(row,12):removed.append(key(row))
   else:rows.append(raw)
  working[57]=_upsert(working.get(57,[]),rows,key,removed)
 elif kind==14:
  _allowed(update,{1,2},'player rating');rating=decode(first(working,75,b''))
  for tag,allowed in ((1,{1}),(2,{1,2})):
   if tag not in update:continue
   if len(update[tag])!=1:raise ValueError('Ambiguous player-rating update')
   returned=decode(update[tag][0]);_allowed(returned,allowed,'player-rating detail')
   prior=decode(first(rating,tag,b''));prior.update(returned);rating[tag]=[_encode(prior)]
  working[75]=[_encode(rating)]
 elif kind==15:
  # Native DefensesZoneCapacityUpdate wraps repeated TerritoryDefenseUpdate.
  _allowed(update,{1},'territory-defense capacity update');seen=set()
  for raw in update.get(1,[]):
   returned=decode(raw);_allowed(returned,{1,2},'territory-defense update');identity=text(returned,1)
   if not identity or identity in seen:raise ValueError('Missing or duplicate territory-defense identity')
   seen.add(identity);existing=next((decode(row) for row in working.get(76,[]) if text(decode(row),1)==identity),{1:[identity.encode()]});zones=[];zone_ids=set()
   for raw_zone in returned.get(2,[]):
    zone=decode(raw_zone);_allowed(zone,{1,2},'territory-defense zone update');number=first(zone,1);capacity=first(zone,2)
    if type(number) is not int or number<0 or number in zone_ids or type(capacity) is not int or capacity<0:raise ValueError('Invalid territory-defense zone capacity')
    zone_ids.add(number);prior=next((decode(row) for row in existing.get(2,[]) if first(decode(row),1)==number),{1:[number]})
    prior[3]=[capacity];zones.append(_encode(prior))
   existing[2]=_upsert(existing.get(2,[]),zones,lambda row:first(row,1));working[76]=_upsert(working.get(76,[]),[_encode(existing)],lambda row:text(row,1))
 elif kind==16:
  _allowed(update,{1,2,3},'Datacron-set expiration');start=first(update,1);end=first(update,2)
  if type(start) is not int or type(end) is not int or not 0<start<=end<2**31:raise ValueError('Invalid expired Datacron-set range')
  working[77]=[raw for raw in working.get(77,[]) if not start<=first(decode(raw),2)<=end]
  if update.get(3):
   if len(update[3])!=1:raise ValueError('Ambiguous Datacron expiration inventory receipt')
   from smart_snapshot import inventory_delta
   bonuses=inventory_delta(working,update[3][0],allow_unlocks=True)
   if any(bonuses.values()):raise ValueError('Datacron expiration energy bonus requires shared energy projection')
 initial.clear();initial.update(working)
 return True
