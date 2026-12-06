"""Non-crystal bargain watcher, serialized with all other companion operations."""
import threading,time,json,os,hashlib
from pathlib import Path
import shop,relic_deals,objective_resources
from operation_log import emit
_path=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'SWGoHBrowserCompanion'/'shipment-watcher.json'
try:_saved=json.loads(_path.read_text(encoding='utf8'))
except (OSError,ValueError):_saved={}
enabled=_saved.get('enabled',True);seen={tuple(v) for v in _saved.get('seen',[])};last_check=0;last_error=None
def save():
 _path.parent.mkdir(parents=True,exist_ok=True)
 temporary=_path.with_suffix('.tmp');temporary.write_text(json.dumps(dict(enabled=enabled,seen=list(seen)[-2000:])),encoding='utf8');temporary.replace(_path)
def public():return dict(enabled=enabled,lastCheck=last_check,error=last_error,crystalsEnabled=False)
def configure(session,payload,progress):
 global enabled
 if set(payload)!={'enabled'} or type(payload['enabled'])!=bool:raise ValueError('Choose whether to watch shipments')
 enabled=payload['enabled']
 save()
 return session.account(),dict(results=[dict(activity='Non-crystal shipment watcher',status='enabled' if enabled else 'disabled')],running=False)
def start(state,lock):
 def loop():
  global last_check,last_error
  while True:
   time.sleep(60)
   with lock:
    if not enabled or state['busy'] or not state['connected']:continue
    session=state['session'];state['busy']=True
   try:
    emit('Shipment watcher: checking current offers')
    profile=session.account();last_check=time.time();last_error=None;quotes=relic_deals.deals(session._initial,profile)
    account=hashlib.sha256(profile['allyCode'].encode()).hexdigest()
    fresh=[r for r in quotes if (account,r['key'],r.get('endTime',0)) not in seen]
    if fresh:
     emit('Shipment watcher: verified non-crystal relic bargains found')
     limits=objective_resources.limits(profile,0)
     profile,result=shop.buy(session,dict(limits=limits,offerKeys=[r['key'] for r in fresh]),lambda _:None,price_ceilings={r['key']:r['price'] for r in fresh})
     for r in fresh:seen.add((account,r['key'],r.get('endTime',0)))
     save()
     last_error=result.get('error')
     with lock:state['actionResults']['shipments.watch']=result
    with lock:state.update(profile=profile,busy=False)
   except Exception:
    last_error='Shipment watcher could not confirm the check; waiting before retrying'
    emit(last_error,'warning')
    with lock:state['busy']=False
 threading.Thread(target=loop,daemon=True).start()
