"""Read owned Datacrons and Lightspeed tokens without consuming resources."""
import gzip,json
from pathlib import Path
from protocol import account_snapshot,decode,first,text
from inbox import localize
from free_rewards import seconds
from farming import balance
from operation_log import emit
with gzip.open(Path(__file__).with_name('consumable-upgrade-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)

def overview(initial,profile):
 datacrons=[];tokens=[];now=profile['serverTime']
 for raw in initial.get(77,[]):
  d=decode(raw);set_id=str(first(d,2));definition=DATA['sets'].get(set_id,{});template=DATA['templates'].get(text(d,3),{});expiry=seconds(definition.get('expirationTimeMs',0))
  datacrons.append(dict(id=text(d,1),setId=set_id,template=text(d,3),name=localize(definition.get('displayName','')) or 'Datacron set '+set_id,level=len(d.get(5,[])),focused=bool(first(d,11)),rerollPending=bool(d.get(9)),knownDefinition=bool(definition and template),expiresAt=expiry,expired=bool(expiry and expiry<=now)))
 for raw in decode(first(initial,5,b'')).get(14,[]):
  t=decode(raw);definition=DATA['tokens'].get(text(t,3),{});expiry=seconds(first(t,2))
  tokens.append(dict(id=text(t,1),definition=text(t,3),name=localize(definition.get('nameKey','')) or text(t,3),description=localize(definition.get('descriptionKey','')),knownDefinition=bool(definition),expiresAt=expiry,expired=bool(expiry and expiry<=now),upgrade=definition.get('unitUpgrade'),applicableUnits=definition.get('applicableUnitDefs',[])))
 return dict(datacronCurrency=balance(profile,40),datacrons=datacrons,lightspeedTokens=tokens)

def scan(session,payload,progress):
 if payload:raise ValueError('Consumable inspection takes no spending options')
 profile=account_snapshot(session);result=overview(session._initial,profile)
 emit(f"Owned upgrades inspected · {result['datacronCurrency']:,} datacron currency · {len(result['datacrons'])} datacrons · {len(result['lightspeedTokens'])} Lightspeed tokens")
 return profile,dict(result,results=[],running=False)
