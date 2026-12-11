"""Per-refill price ceilings inherited by nested account work; no extra RPCs."""
from contextlib import contextmanager
import functools,threading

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
 if type(enabled)!=bool or type(normal)!=int or normal not in (50,100,150,200) or type(cantina)!=int or cantina not in (100,150,200):raise ValueError('Choose valid automatic energy refill limits')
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

def refill(session,profile,kind,cost,budget):
 """Refill only for an eligible pending action, within its remaining run budget."""
 from farming import balance,energy,refill_quote
 from protocol import field,account_snapshot
 from operation_log import emit
 if energy(profile,kind)>=cost:return profile,dict(spent=0,refills=0,error=None,reason=None)
 quote=refill_quote(session._initial,kind,profile['serverTime'])
 if not quote:return profile,dict(spent=0,refills=0,error=None,reason=reason(kind,'No verified energy refill is available'))
 if quote['price']>min(budget,balance(profile,2)):return profile,dict(spent=0,refills=0,error=None,reason='Next energy refill exceeds the remaining total crystal budget or balance')
 before=balance(profile,2);available=energy(profile,kind);account=profile.get('allyCode')
 emit(f"{NAMES.get(kind,'Energy')} energy needed for quest · refill {quote['price']} crystals · {budget} left in total budget")
 try:
  session.rpc('StoreRpc','RefreshEnergy',field(1,kind));fresh=account_snapshot(session)
 except Exception:return profile,dict(spent=0,refills=0,error='Quest energy refill could not be confirmed; stopped without retrying',reason=None)
 debit=max(0,before-balance(fresh,2));valid=before-balance(fresh,2)==quote['price'] and energy(fresh,kind)>available and energy(fresh,kind)>=cost
 valid=valid and (not account or str(fresh.get('allyCode'))==str(account))
 if valid:emit(f"{NAMES.get(kind,'Energy')} energy refill verified · +{energy(fresh,kind)-available} energy · {debit} crystals",'success')
 return fresh,dict(spent=debit,refills=1,error=None if valid else 'Quest refill cost or energy did not match the preview; stopped without retrying',reason=None)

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
