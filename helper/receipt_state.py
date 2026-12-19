"""Private, conservative resource bookkeeping from native SIM receipts.

Never fabricates quest progress. Unknown delta types fall back to a snapshot.
Energy is a lower-bound projection of the known mission cost and returned
EnergyBonus; a full read is mandatory before a refill and at the batch end.
"""
import copy,functools
from protocol import decode,first,text,field,account_snapshot,finish_snapshot

def has_unknown(mapping,allowed):
 # Native serialization includes default-valued pass/stamina fields even in
 # ordinary receipts. An explicitly false/zero field changes no resource.
 return any(any(v not in (0,b'',b'\0'*4,b'\0'*8) for v in values) for key,values in mapping.items() if key not in allowed)

def sim_resources(profile,response,kind,cost,count):
 if not response.get(2):return None
 working=copy.deepcopy(profile);wallet={c['type']:c for c in working.get('currencies',[])};debits={};credits={};items={};bonus=0
 try:
  player=decode(first(response,3,b''))
  if 19 in player and str(first(player,19))!=str(profile.get('allyCode')):return None
  # A level-up changes unlocks and can grant other resources. Replan from the
  # server rather than continuing with the old mission/account assumptions.
  if first(player,3) and first(player,3)!=profile.get('level'):return None
  for raw in response[2]:
   delta=decode(raw)
   # InventoryDelta fields 4/6 are reason_detail/reason_code, not inventory.
   if has_unknown(delta,{1,2,4,6}):return None
   for tag,totals in ((1,credits),(2,debits)):
    for raw_part in delta.get(tag,[]):
     part=decode(raw_part)
     if has_unknown(part,({1,4,13,15,18} if tag==1 else {1,18})):return None
     for raw_item in part.get(1,[]):
      item=decode(raw_item);currency=first(item,1,1);quantity=first(item,2)
      if type(quantity)!=int or quantity<0 or first(item,3):return None
      totals[currency]=totals.get(currency,0)+quantity
     for item_tag,inventory_tag in ((4,5),(13,10)):
      for raw_item in part.get(item_tag,[]):
       item=decode(raw_item);quantity=first(item,2);id=text(item,1)
       if not id or type(quantity)!=int or quantity<0 or first(item,3):return None
       key=(inventory_tag,id);items[key]=items.get(key,0)+quantity
     for raw_energy in part.get(15,[]):
      energy=decode(raw_energy);amount=first(energy,2)
      if first(energy,1,1)!=kind or type(amount)!=int or not 0<=amount<=100000:return None
      bonus+=amount
  if debits!={15:count} or credits.get(2,0):return None
  for currency in set(debits)|set(credits):
   row=wallet.setdefault(currency,dict(type=currency,quantity=0,bonus=0));row['quantity']+=credits.get(currency,0)-debits.get(currency,0)
   if row['quantity']<0:return None
  energy=next((e for e in working.get('energy',[]) if e['type']==kind),None)
  if energy is None or energy['current']<cost*count:return None
  energy['current']+=bonus-cost*count
  working['currencies']=list(wallet.values())
  return working,items
 except (ValueError,TypeError,KeyError):return None

def sim_level_resources(profile,response,kind,cost,count):
 """Only explicit same-level player XP permits deferred leveling reads."""
 try:
  player=decode(first(response,3,b''));level=first(player,3);xp=first(player,2,-1)
  if type(level)!=int or level!=profile.get('level') or type(xp)!=int or xp<=profile.get('xp',0):return None
  projected=sim_resources(profile,response,kind,cost,count)
  if projected:projected[0]['xp']=xp
  return projected
 except (ValueError,TypeError):return None

def shape(response,delta_field=2):
 """Safe diagnostics: field numbers and resource amounts, never raw records."""
 rows=[]
 for raw in response.get(delta_field,[]):
  delta=decode(raw);parts=[]
  for tag,label in ((1,'credit'),(2,'debit')):
   for raw_part in delta.get(tag,[]):
    part=decode(raw_part);amounts=[f'{first(c,1,1)}:{first(c,2)}' for c in map(decode,part.get(1,[]))]
    energy=[f'{first(c,1,1)}:{first(c,2)}' for c in map(decode,part.get(15,[]))]
    parts.append(f'{label} fields={sorted(part)} currencies={amounts} energy={energy}')
  rows.append(f'delta fields={sorted(delta)} '+', '.join(parts))
 player=decode(first(response,3,b'')) if delta_field==2 else {}
 return ('; '.join(rows) if rows else 'no inventory delta')+(f'; player fields={sorted(player)} level={first(player,3)}' if player else '')

def verify_resources(expected,actual,items,initial,kind):
 from shop import currency_counts,inventory_counts
 before=currency_counts(expected);after=currency_counts(actual)
 if expected.get('allyCode') and str(expected['allyCode'])!=str(actual.get('allyCode')):return False
 if any(before.get(k,0)!=after.get(k,0) for k in set(before)|set(after)):return False
 energy=lambda p:next((e['current'] for e in p.get('energy',[]) if e['type']==kind),0)
 # A batch may span ordinary energy regeneration, never an unexplained loss.
 elapsed=max(0,actual.get('serverTime',0)-expected.get('serverTime',0))
 rate=next((e.get('regenSeconds',0) for e in expected.get('energy',[]) if e['type']==kind),0)
 allowed=int(elapsed/rate)+1 if rate and rate>0 else 1
 if not 0<=energy(actual)-energy(expected)<=allowed:return False
 counts=inventory_counts(initial)
 return all(counts.get(key,0)>=quantity for key,quantity in items.items())

class ResourceBatch:
 """Span objective-directed node changes, with no speculative quest updates."""
 def __init__(self,session,profile):
  self.session=session;self.profile=copy.deepcopy(profile);self.pending=0;self.items={};self.kinds=set();self.confirmed_initial=session._initial;self.error=None
 def take(self,profile,pending,items,kind):
  self.profile=copy.deepcopy(profile);self.pending=pending;self.items=dict(items)
  if not pending:
   self.confirmed_initial=self.session._initial;self.kinds.clear();return
  if kind:self.kinds.add(kind)
  initial=copy.deepcopy(self.session._initial);inventory=decode(first(initial,5,b''))
  # Only resource fields are projected. Owned units, unlocks, missions, quest
  # counters and all other raw records remain intact until reconciliation.
  inventory[9]=[field(1,c['type'])+field(2,c['quantity'])+field(3,c.get('bonus',0)) for c in profile.get('currencies',[])]
  for tag in (5,10):
   rows={text(decode(raw),1):decode(raw) for raw in inventory.get(tag,[])}
   for (item_tag,id),quantity in items.items():
    if item_tag==tag:rows.setdefault(id,{1:[id.encode()]})[2]=[quantity]
   inventory[tag]=[b''.join(field(k,v) for k,values in row.items() for v in values) for row in rows.values()]
  initial[5]=[b''.join(field(k,v) for k,values in inventory.items() for v in values)]
  self.session._initial=initial
 def finish(self):
  if not self.pending:return self.profile
  fresh=account_snapshot(self.session)
  if not all(verify_resources(self.profile,fresh,self.items,self.session._initial,kind) for kind in self.kinds):self.error='Farming resources did not match the batch receipts. Stopped without retrying.'
  self.take(fresh,0,{},0);return fresh
 def abort(self):
  if self.pending:self.session._initial=self.confirmed_initial;self.session._account_read_cache=None

def defer_resource_verification(fn):
 """Only resource planning runs inside this scope, never combat/quest claims."""
 @functools.wraps(fn)
 def wrapped(session,*args,**kwargs):
  if getattr(getattr(session,'_smart_snapshot',None),'end_only',False):return fn(session,*args,**kwargs)
  previous=getattr(session,'_resource_receipt_batch',None)
  if previous is not None:return fn(session,*args,**kwargs)
  batch=ResourceBatch(session,account_snapshot(session));session._resource_receipt_batch=batch
  try:
   profile,result=fn(session,*args,**kwargs)
   if batch.pending:
    expected_crystals=next((c['quantity'] for c in batch.profile.get('currencies',[]) if c['type']==2),0)
    profile=batch.finish();actual=next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==2),0)
    result['crystalsSpent']=result.get('crystalsSpent',0)+max(0,expected_crystals-actual)
   if batch.error:result['error']=batch.error
   return finish_snapshot(session,profile),result
  finally:
   batch.abort();session._resource_receipt_batch=previous
 return wrapped
