"""Bounded RefreshEnergy receipts; never derive energy/crystals from a quote.

Native IStoreRpc.RefreshEnergy uses RefreshTransactionResponse (player=2,
inventory_delta=3), unlike the SIM receipt. Player.energy=4 is an absolute
Energy record; InventoryDelta credit/debit=1/2 contain currency_item=1.
Unknown resource effects require one confirmation read. No requests here.
"""
import copy, math, time, uuid
from protocol import decode, first, text, field, energy_snapshot
from receipt_state import has_unknown


def encode(mapping):
 return b''.join(field(k,v) for k,values in mapping.items() for v in values)


def matches_initial(session,profile,kind=None):
 """Only a profile belonging to this held native inventory is reusable."""
 try:
  initial=session._initial;player=decode(first(initial,2,b''));inventory=decode(first(initial,5,b''))
  code=str(profile.get('allyCode') or '').replace('-','')
  if not code or code!=str(first(player,19)):return False
  now=profile['serverTime']
  if type(now) not in (int,float) or not math.isfinite(now):return False
  actual={first(c,1,1):(first(c,2),first(c,3)) for c in map(decode,inventory.get(9,[]))}
  shown={c['type']:(c['quantity'],c.get('bonus',0)) for c in profile['currencies']}
  if actual!=shown:return False
  native={e['type']:e['current'] for e in (energy_snapshot(raw,now) for raw in player.get(4,[]))}
  shown={e['type']:e['current'] for e in profile['energy']}
  return native==shown and (kind is None or kind in native)
 except (AttributeError,ValueError,TypeError,KeyError,OverflowError):return False


def baseline(session,kind,confirmed_profile=None):
 """Accept only the owner-supplied profile or a valid same-run read cache."""
 if confirmed_profile is not None:
  if matches_initial(session,confirmed_profile,kind):return copy.deepcopy(confirmed_profile)
  # A wrong account must never be silently replaced with another account.
  raw=decode(first(getattr(session,'_initial',{}),2,b''))
  if first(raw,19) and str(first(raw,19))!=str(confirmed_profile.get('allyCode') or '').replace('-',''):
   raise ValueError('Refill account does not match the owning session')
 else:
  from account_updates import operation_scope
  scope=operation_scope();cached=getattr(session,'_account_read_cache',None)
  if scope and cached and cached[0]==scope and 0<=time.monotonic()-cached[1]<300 and matches_initial(session,cached[2],kind):return copy.deepcopy(cached[2])
 from protocol import native_session
 profile=session.account(compact=True) if native_session(session) else session.account()
 if confirmed_profile is not None and str(profile.get('allyCode'))!=str(confirmed_profile.get('allyCode')):
  raise ValueError('Refill account does not match the owning session')
 return profile


def project(initial,profile,response,kind,now,purchases,diagnostic=None):
 """Return a private raw/profile pair, or None with no partial changes."""
 def unavailable(reason):
  if diagnostic is not None:diagnostic['reason']=reason
  return None
 try:
  if not isinstance(response,dict) or has_unknown(response,{2,3}) or len(response.get(2,[]))!=1 or not response.get(3):return unavailable('unsupported-response-fields')
  if type(now) not in (int,float) or not math.isfinite(now) or now<profile['serverTime']:return unavailable('response-time-unavailable')
  player=decode(response[2][0]);code=str(profile.get('allyCode') or '').replace('-','')
  # RefreshTransactionResponse.player is a sparse update. The authenticated
  # owning Session supplies identity; an omitted ally_code does not undo it.
  if not code or 19 in player and str(first(player,19))!=code:return unavailable('account-mismatch')
  if any(tag in player and first(player,tag)!=profile.get(key) for tag,key in ((3,'level'),(2,'xp'))):return unavailable('player-level-or-xp-changed')
  new_energy={}
  for raw in player.get(4,[]):
   e=decode(raw);energy_kind=first(e,1,1)
   if has_unknown(e,{1,2,3,4,5,6}) or energy_kind in new_energy:return unavailable('unsupported-energy-fields')
   if any(type(first(e,k)) is not int or not 0<=first(e,k)<2**63 for k in (2,3,4,5,6)):return unavailable('invalid-energy-values')
   if energy_kind==kind and first(e,3)<=0:return unavailable('incomplete-absolute-energy')
   new_energy[energy_kind]=raw
  if kind not in new_energy:return unavailable('absolute-energy-missing')
  credits={};debits={}
  for raw in response[3]:
   delta=decode(raw)
   if has_unknown(delta,{1,2,4,6}):return unavailable('unsupported-inventory-delta')
   for tag,totals in ((1,credits),(2,debits)):
    if len(delta.get(tag,[]))>1:return None
    for part in map(decode,delta.get(tag,[])):
     if has_unknown(part,{1,15,18} if tag==1 else {1,18}):return unavailable('unsupported-credit-or-debit')
     for c in map(decode,part.get(1,[])):
      currency=first(c,1,1);quantity=first(c,2)
      if has_unknown(c,{1,2,3}) or type(currency) is not int or currency<=0 or type(quantity) is not int or not 0<=quantity<2**63 or first(c,3):return None
      totals[currency]=totals.get(currency,0)+quantity
     # EnergyBonus is a receipt amount, not another addition to Player.energy.
     for bonus in map(decode,part.get(15,[])):
      if has_unknown(bonus,{1,2}) or first(bonus,1,1)!=kind or type(first(bonus,2)) is not int or not 0<=first(bonus,2)<2**31:return None
  if debits.get(2,0)<=0 or credits.get(2,0):return unavailable('crystal-debit-missing')
  result=copy.deepcopy(profile);updated=copy.deepcopy(initial)
  inventory=decode(first(updated,5,b''));wallet={}
  for raw in inventory.get(9,[]):
   c=decode(raw);currency=first(c,1,1)
   if currency in wallet:return None
   wallet[currency]=c
  shown={c['type']:(c['quantity'],c.get('bonus',0)) for c in profile['currencies']}
  if shown!={k:(first(c,2),first(c,3)) for k,c in wallet.items()}:return None
  for currency in credits.keys()|debits.keys():
   c=wallet.setdefault(currency,{1:[currency]});quantity=first(c,2)+credits.get(currency,0)-debits.get(currency,0)
   if not 0<=quantity<2**63:return None
   c[2]=[quantity]
  inventory[9]=[encode(c) for c in wallet.values()];updated[5]=[encode(inventory)]
  old_player=decode(first(updated,2,b''))
  if str(first(old_player,19))!=code:return None
  energies={first(decode(raw),1,1):raw for raw in old_player.get(4,[])}
  energies.update(new_energy);old_player[4]=list(energies.values())
  updated[2]=[encode(old_player)]
  result['currencies']=[dict(type=k,quantity=first(c,2),bonus=first(c,3)) for k,c in wallet.items()]
  result['energy']=[energy_snapshot(raw,now) for raw in energies.values()]
  result['serverTime']=now
  # One confirmed successful purchase consumes one allowance, independently
  # of its amount. Keep original expiry; if absent, hold this count until a
  # real snapshot supplies its reset, rather than invent a reset timestamp.
  from farming import REFILL_CAPS
  from free_rewards import seconds
  key=REFILL_CAPS[kind];caps=list(updated.get(33,[]));found=False
  for index,raw in enumerate(caps):
   cap=decode(raw)
   if text(cap,1)!=key:continue
   if first(cap,5,1) and seconds(first(cap,4))<=now:cap[5]=[0]
   cap[3]=[purchases+1];caps[index]=encode(cap);found=True;break
  if not found:caps.append(field(1,key)+field(3,purchases+1)+field(5,0))
  updated[33]=caps
  result.update(balanceRevision='refill:'+uuid.uuid4().hex,balanceSyncedAt=time.time())
  return updated,result
 except (ValueError,TypeError,KeyError,OverflowError):return unavailable('malformed-receipt')


def shape(response):
 """Field numbers only, for diagnosing a fallback without exposing Player data."""
 try:
  if not isinstance(response,dict):return {}
  player=decode(first(response,2,b''))
  return dict(fields=sorted(response),playerFields=sorted(player),energyFields=[sorted(decode(r)) for r in player.get(4,[])[:8]],deltaFields=[sorted(decode(r)) for r in response.get(3,[])[:8]],creditFields=[sorted(decode(first(decode(r),1,b''))) for r in response.get(3,[])[:8]],debitFields=[sorted(decode(first(decode(r),2,b''))) for r in response.get(3,[])[:8]])
 except (ValueError,TypeError):return dict(malformed=True)


def publish(session,initial,profile):
 """Use the existing resource publisher/cache without account enrichment/RPC."""
 from account_updates import operation_scope,publish as publish_resources
 session._initial=initial;session._account_enriched_cache=None
 scope=operation_scope()
 session._account_read_cache=(scope,time.monotonic(),copy.deepcopy(profile)) if scope else None
 publish_resources(session,profile,confirmation='response')
 session._account_read_cache=(scope,time.monotonic(),copy.deepcopy(profile)) if scope else None
 return profile
