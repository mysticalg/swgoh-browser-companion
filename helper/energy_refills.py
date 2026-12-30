"""Per-refill price ceilings inherited by nested account work; no extra RPCs."""
from contextlib import contextmanager
import functools,threading,importlib
import manual_energy_receipt as _manual_receipt
# Idle feature reloads keep imported modules alive. Upgrade this dependency
# with its caller so a successful purchase cannot hit an older helper API.
importlib.reload(_manual_receipt)

KEYS={'autoEnergyRefills','energyRefillMax','cantinaRefillMax'}
_local=globals().get('_local') or threading.local()
NAMES={1:'Regular',3:'Fleet',5:'Cantina',6:'Mod',7:'Conquest'}
DAILY_LIMIT=3

def current():return getattr(_local,'policy',None)
def enabled():return bool(current() and current()['enabled'])
def shopping_allowance(remaining):return 0 if enabled() else remaining

@contextmanager
def policy(payload):
 previous=current()
 if not KEYS.intersection(payload):yield previous;return
 enabled=payload.get('autoEnergyRefills',True);normal=payload.get('energyRefillMax',50);cantina=payload.get('cantinaRefillMax',100)
 if type(enabled)!=bool or type(normal)!=int or normal not in (50,100,150,200) or type(cantina)!=int or cantina not in (50,100,150,200):raise ValueError('Choose valid automatic energy refill limits')
 value=dict(enabled=enabled,normal=normal,cantina=cantina,blocked={});_local.policy=value
 try:yield value
 finally:_local.policy=previous

def configured(fn):
 @functools.wraps(fn)
 def wrapped(session,payload,*args,**kwargs):
  with policy(payload):return fn(session,payload,*args,**kwargs)
 return wrapped

def filter_quote(quote,kind):
 value=current()
 if value is None:return None if quote and quote.get('purchases',0)>=DAILY_LIMIT else quote
 value['blocked'].pop(kind,None)
 if not value['enabled']:
  value['blocked'][kind]='Automatic energy refills are disabled';return None
 cap=value['cantina'] if kind==5 else value['normal']
 if quote and quote['price']>cap:
  value['blocked'][kind]=f"{NAMES.get(kind,'Energy')} refill costs {quote['price']} crystals; the per-refill limit is {cap}";return None
 if quote and quote.get('purchases',0)>=DAILY_LIMIT:
  value['blocked'][kind]=f"{NAMES.get(kind,'Energy')} daily refill limit reached ({DAILY_LIMIT}/{DAILY_LIMIT}); waiting for the server reset";return None
 return quote

def reason(kind,fallback):
 value=current()
 return value['blocked'].get(kind,fallback) if value else fallback

def confirmed_purchase(session,profile,kind,quote):
 """Submit once, then return (compact profile, 'response'/'account snapshot').

 The caller checks its remaining run budget against this exact quote and
 verifies the returned debit/gain/account. A response profile proves only
 resources, not quest flags; normal finalization/quest reads remain required.
 Never silently reprice or retry. Reconcile pending SIMs BEFORE calling it.
 """
 from farming import refill_quote,balance
 from protocol import field,account_snapshot,native_session
 receipt=_manual_receipt
 if not all(callable(getattr(receipt,name,None)) for name in ('matches_initial','shape','project','publish')):
  raise RuntimeError('Automatic refill support is not fully loaded; update helper features before buying')
 if type(kind) is not int or kind not in NAMES or not isinstance(quote,dict) or type(quote.get('price')) is not int or quote['price']<=0 or type(quote.get('purchases',0)) is not int or not 0<=quote.get('purchases',0)<DAILY_LIMIT:
  raise ValueError('A verified automatic refill quote is required')
 if getattr(getattr(session,'_resource_receipt_batch',None),'pending',0):
  raise ValueError('Reconcile the pending resource batch and reprice before buying energy')
 # Native Session instances survive feature reloads. Legacy offline adapters
 # lack raw Player/Inventory records; production native sessions must match.
 if native_session(session) and not receipt.matches_initial(session,profile,kind):
  raise ValueError('Reconcile native resources and reprice before buying energy')
 fresh_quote=refill_quote(session._initial,kind,profile['serverTime'])
 if not fresh_quote or (fresh_quote['price'],fresh_quote.get('purchases',0))!=(quote['price'],quote.get('purchases',0)):
  raise ValueError('Automatic refill quote changed; reprice within the remaining budget before buying')
 if balance(profile,2)<quote['price']:
  raise ValueError('Insufficient confirmed crystals for the automatic refill')
 local_snapshot=getattr(session,'_smart_snapshot',None)
 local_serial=getattr(local_snapshot,'serial',0)
 initial=session._initial
 response=session.rpc('StoreRpc','RefreshEnergy',field(1,kind))
 if local_snapshot is not None and local_snapshot.end_only:
  # The RPC wrapper already applied this receipt and its dynamic messages.
  # A second projection from the pre-request initial would discard those
  # messages, leaving the raw account behind Smart's projected profile.
  if (getattr(session,'_smart_snapshot',None) is not local_snapshot or not local_snapshot.valid
      or local_snapshot.serial!=local_serial+1 or local_snapshot.profile is None):
   raise local_snapshot.unavailable(local_snapshot.stop_reason or 'The automatic refill was not applied to local account state')
  return local_snapshot.read(True),'response'
 diagnostic=receipt.shape(response)
 projected=receipt.project(initial,profile,response,kind,getattr(session,'server_time',None),quote.get('purchases',0),diagnostic)
 if projected:return receipt.publish(session,*projected),'response'
 session._account_read_cache=None;session._account_enriched_cache=None
 return account_snapshot(session),'account snapshot'

def refill(session,profile,kind,cost,budget):
 """Refill only for an eligible pending action, within its remaining run budget."""
 from farming import balance,energy,refill_quote
 from operation_log import emit
 if energy(profile,kind)>=cost:return profile,dict(spent=0,refills=0,error=None,reason=None)
 quote=refill_quote(session._initial,kind,profile['serverTime'])
 if not quote:return profile,dict(spent=0,refills=0,error=None,reason=reason(kind,'No verified energy refill is available'))
 if quote['price']>min(budget,balance(profile,2)):return profile,dict(spent=0,refills=0,error=None,reason='Next energy refill exceeds the remaining total crystal budget or balance')
 before=balance(profile,2);available=energy(profile,kind);account=profile.get('allyCode')
 emit(f"{NAMES.get(kind,'Energy')} energy needed for quest · refill {quote['price']} crystals · {budget} left in total budget")
 try:
  fresh,source=confirmed_purchase(session,profile,kind,quote)
 except Exception:return profile,dict(spent=0,refills=0,error='Quest energy refill could not be confirmed; stopped without retrying',reason=None)
 debit=max(0,before-balance(fresh,2));valid=before-balance(fresh,2)==quote['price'] and energy(fresh,kind)>available and energy(fresh,kind)>=cost
 valid=valid and (not account or str(fresh.get('allyCode'))==str(account))
 if valid:emit(f"{NAMES.get(kind,'Energy')} energy refill verified · +{energy(fresh,kind)-available} energy · {debit} crystals",'success')
 return fresh,dict(spent=debit,refills=1,error=None if valid else 'Quest refill cost or energy did not match the preview; stopped without retrying',reason=None,confirmationSource=source)

def quest_energy(session,profile,quest_id,budget):
 """Known admitted quest routes; derive costs from native mission definitions."""
 from activities import MISSIONS,ENERGY_IDS
 from inbox import localize
 routes={'ANNIVERSARY_QUEST_5B_1':('C01D','1-A'),'ANNIVERSARY_QUEST_4B_1':('C01L','1-A'),'ANNIVERSARY_QUEST_4F_1':('C01L','4-L')}
 route=routes.get(quest_id)
 options=[m for m in MISSIONS.values() if route and m['campaign']==route[0] and m['difficulty']==4 and localize(m['nameKey']).strip().upper()==route[1] and not m['conditionalCost'] and len(m['cost'])==1]
 if len(options)!=1:return profile,dict(spent=0,refills=0,error=None,reason='Quest energy route has no unique verified native cost')
 price=options[0]['cost'][0];kind=ENERGY_IDS.get(price.get('id'));cost=price.get('minQuantity',0)
 if not kind or price.get('type')!=8 or cost<=0 or cost!=price.get('maxQuantity'):return profile,dict(spent=0,refills=0,error=None,reason='Quest energy cost is not supported')
 return refill(session,profile,kind,cost,budget)

def manual_refill(session,payload,progress,*,confirmed_profile=None):
 """Buy one explicitly requested energy refill at the server's current price."""
 from farming import balance,energy,refill_quote
 from protocol import account_snapshot,field
 from operation_log import emit
 import manual_energy_receipt as receipt
 # Check the dependency before any spending, including on older live helpers.
 if not all(callable(getattr(receipt,name,None)) for name in ('baseline','shape','project','publish')):
  raise RuntimeError('Manual refill support is not fully loaded; update helper features before buying')
 kind=payload.get('energyType')
 if type(kind) is not int or kind not in NAMES:raise ValueError('Choose a supported energy type')
 expected=payload.get('expectedPrice')
 if type(expected) is not int or expected<=0:raise ValueError('Refresh the account to see the current refill price')
 label=NAMES[kind]
 profile=receipt.baseline(session,kind,confirmed_profile)
 quote=refill_quote(session._initial,kind,profile['serverTime'],apply_policy=False)
 if not quote:
  message=f'No {label} refill is available; its daily refill allowance may be used up'
  emit(message,'warning')
  return profile,dict(status='unavailable',error=message,energyType=kind,crystalsSpent=0)
 before_energy=energy(profile,kind);before_crystals=balance(profile,2);price=quote['price']
 if price!=expected:
  message=f'{label} refill price changed from {expected} to {price} crystals; nothing was spent, click again to confirm'
  emit(message,'warning')
  return profile,dict(status='price changed',error=message,energyType=kind,refillCost=price,crystalsSpent=0)
 if before_crystals<price:
  message=f'{label} refill needs {price} crystals; the account has {before_crystals}'
  emit(message,'warning')
  return profile,dict(status='unavailable',error=message,energyType=kind,refillCost=price,crystalsSpent=0)
 if progress:progress(dict(current=f'Refilling {label} energy · {price} crystals',running=True))
 emit(f'Manual {label} refill requested · current price {price} crystals')
 phase='energy-refill-submission'
 try:
  initial=session._initial
  response=session.rpc('StoreRpc','RefreshEnergy',field(1,kind))
  phase='energy-refill-confirmation'
  receipt_diagnostic=receipt.shape(response)
  projected=receipt.project(initial,profile,response,kind,getattr(session,'server_time',None),quote.get('purchases',0),receipt_diagnostic)
  session._manual_refill_diagnostic=receipt_diagnostic
  if projected:
   fresh=receipt.publish(session,*projected)
  else:
   session._account_read_cache=None;session._account_enriched_cache=None
   fresh=account_snapshot(session)
 except Exception as failure:
  from quest_donation_diagnostics import failure_details
  diagnostic=failure_details(failure,phase,mutation_possible=True)
  message=f'{label} refill could not be confirmed; refresh the account before trying again'
  emit(message,'warning')
  return profile,dict(status='needs attention',error=message,energyType=kind,refillCost=price,crystalsSpent=None,costUnconfirmed=True,energyBefore=before_energy,crystalsBefore=before_crystals,diagnostic=diagnostic)
 after_energy=energy(fresh,kind);after_crystals=balance(fresh,2)
 debit=max(0,before_crystals-after_crystals);gain=max(0,after_energy-before_energy)
 verified=debit==price and gain>0 and str(fresh.get('allyCode'))==str(profile.get('allyCode'))
 # The manual result only needs confirmed balances. Rebuilding every quest,
 # roster and farming preview here used several more seconds after the reply.
 updated=fresh
 if not verified:
  message=f'{label} refill result did not match the quoted price; stopped without retrying'
  emit(f'{message} · energy +{gain} · {debit} crystals spent','warning')
  return updated,dict(status='needs attention',error=message,energyType=kind,energyGained=gain,refillCost=price,crystalsSpent=debit)
 icons={1:'icon_energy_pve',3:'icon_energy_ship_pve',5:'icon_energy_cantina',6:'icon_energy_mod',7:'icon_energy_pathofconquest'}
 items=[
  dict(category='Energy',id=str(kind),name=f'{label} energy',quantity=gain,balance=after_energy,direction='gained',detail=f'Current balance: {after_energy:,}',icon=icons[kind]),
  dict(category='Currencies',id='2',name='Crystals',quantity=debit,balance=after_crystals,direction='spent',detail=f'Current balance: {after_crystals:,}',icon='crystals'),
 ]
 source='response' if projected else 'account snapshot'
 emit(f'Manual {label} refill verified · +{gain} energy · {debit} crystals spent · {source}','success',items,'Resources')
 return updated,dict(status='refilled',energyType=kind,energyBefore=before_energy,energyAfter=after_energy,energyGained=gain,refillCost=price,crystalsSpent=debit,purchases=quote.get('purchases',0)+1,verificationSource=source,confirmationReads=0 if projected else 1,receiptDiagnostic=receipt_diagnostic)
