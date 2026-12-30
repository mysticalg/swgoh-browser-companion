"""Free standard event first clears inside the Smart action's account scope.

Uses the existing client-reported PvE result route, not a full turn engine.
Only native unlocked standard events with known entry metadata are admitted.
Every result needs a fresh saved account; uncertain entries survive reloads.
"""
import copy,hashlib,json,os,time
from functools import lru_cache
from protocol import account_snapshot,decode,field,first,text,native_session,profile_from_initial,RpcError
import battles,events,job_control
from rewards import RewardTotals


def _roster_signature(initial):
 # Claimed native prerequisites can open tiers without changing a unit.
 claimed=tuple(sorted(text(row,1) for raw in initial.get(21,[]) for row in (decode(raw),) if first(row,4)))
 return (first(decode(first(initial,2,b'')),3),tuple(sorted(decode(first(initial,5,b'')).get(1,[]))),tuple(initial.get(84,[])),claimed)


def _roster_changed(session):
 local=getattr(session,'_smart_snapshot',None)
 return bool(local and _roster_signature(session._initial)!=_roster_signature(local.confirmed_initial))


def pending(session):
 ratings=_ratings(session._initial)
 changed=_roster_changed(session)
 return any(_supported(key) and progress in (1,2,3,4,5,6) and not _completed_rating(key,progress)
            and (progress in (3,4,5,6) or changed) for key,progress in ratings.items())


def _fresh(session,*,battle=None):
 local=getattr(session,'_smart_snapshot',None)
 if local is not None:
  if battle is None and not _roster_changed(session):return account_snapshot(session)
  marker=(str(local.profile.get('allyCode') or ''),'battle' if battle is not None else 'roster',
          battle if battle is not None else _roster_signature(session._initial))
  session._event_frontier_check=marker
  try:return local.reconcile(event_frontier=marker)
  finally:session._event_frontier_check=None
 session._account_read_cache=None;session._account_enriched_cache=None
 return account_snapshot(session)


def _ratings(initial):
 result={}
 for raw in initial.get(62,[]):
  row=decode(raw);key=events.mission_key(decode(first(row,1,b'')))
  result[key]=None if key in result else first(row,2)
 return result


def _rating(initial,key):return _ratings(initial).get(key)


def _counters(initial):
 return {text(row,1):(first(row,2),first(row,3),bool(first(row,4)))
         for raw in initial.get(21,[]) for row in (decode(raw),)}


@lru_cache(maxsize=4096)
def _legacy_tier(key):
 from journeys import DATA
 mission=events.MISSIONS.get(key,{})
 if mission.get('campaign')!='EVENTS' or mission.get('map') not in ('LEGENDARY','PROGRESSION','JOURNEY'):return None
 return next(((guide,tier) for guide in DATA['guides'] for tier in guide['tiers'] if tier['id']==key),None)


def _legacy_locks(initial,key):
 """Retain the exact catalogue activation and claimed prerequisite gates."""
 held=_legacy_tier(key)
 if held is None:return []
 from journeys import DATA,gate
 guide,tier=held;locks=[]
 if guide['preview'] or not guide['displayEnabled']:locks.append('Preview or disabled Journey entry')
 for requirement in [guide['activationRequirement']]+tier['gates']:
  # Generated tier requirements absent from the catalogue are already
  # confirmed by the unlocked native mission state, as in Journey coverage.
  if requirement in tier['gates'] and requirement not in DATA['requirements'] and _rating(initial,key) in (3,4,5,6,7):continue
  reason=gate(initial,requirement)
  if reason:locks.append(reason)
 return locks


def _supported(key):
 from journeys import TIERS
 mission=events.MISSIONS.get(key,{})
 family=(mission.get('campaign'),mission.get('map'))
 # Scheduled events need the pinned repeatability/entry metadata. Legacy
 # guides use exact catalogue gates; paid, Epic and Galactic tiers stay out.
 standard=family in (('EVENTS','CHALLENGES'),('SHIP_EVENTS','SHIP'),('EVENTS','MARQUEE'),('SHIP_EVENTS','PRELUDE'),('EVENTS','BASICTRAINING'),('SHIP_EVENTS','FLEET'),('EVENTS','SHIP'))
 scheduled=family==('EVENTS','SCHEDULED') and events.sim_enabled(mission)
 legacy=_legacy_tier(key) is not None
 return ((key not in TIERS or legacy) and not mission.get('cost') and not mission.get('conditionalCost')
         and (standard or scheduled or legacy))


def _complete(initial,key):
 return _completed_rating(key,_rating(initial,key))


def _completed_rating(key,progress):
 mission=events.MISSIONS.get(key,{})
 repeatable=(events.sim_enabled(mission) if hasattr(events,'sim_enabled') else bool(mission.get('grind')
     or (mission.get('campaign'),mission.get('map')) in (('EVENTS','CHALLENGES'),('SHIP_EVENTS','SHIP'))))
 return progress==7 if repeatable else progress in (4,5,6,7)


def _options(initial,native_events,profile):
 # Normal SIM planning prefers an already-cleared tier. Exclude those exact
 # event/tier pairs here so a lower repeatable tier cannot hide its next clear.
 ratings=_ratings(initial);excluded=set()
 completed=[events.MISSIONS[key] for key,progress in ratings.items() if key in events.MISSIONS and _completed_rating(key,progress)]
 for raw in native_events.get(1,[]):
  event=decode(raw)
  for instance_raw in event.get(10,[]):
   parent=decode(first(decode(instance_raw),7,b''))
   for mission in completed:
    if all((first(parent,tag) if tag==4 else text(parent,tag))==mission[column]
           for tag,column in ((1,'campaign'),(2,'map'),(3,'node'),(4,'difficulty'))):
     excluded.add((text(event,1),mission['mission']))
 rows=events.event_plan(initial,native_events,profile,excluded)
 return [row for row in rows if row.get('mode')=='win' and row.get('squad') and not row.get('costs')
         and not row.get('reason') and row.get('progress') in (3,4,5,6)
         and _supported(key:=events.mission_key(decode(row['identifier']))) and not _legacy_locks(initial,key) and ratings.get(key)==row['progress']]


def _unique(pairs):
 result=dict(pairs)
 if len(result)!=len(pairs):raise ValueError('Duplicate event first-clear history fields')
 return result


def _history(session):
 path=None
 if native_session(session) and getattr(session,'endpoint',None):
  from runtime_config import data_directory
  player=text(session._initial,1)
  if not player:raise ValueError('A confirmed first-clear account is required')
  path=data_directory()/'event-first-clears'/(hashlib.sha256(player.encode()).hexdigest()+'.json')
  try:held=json.loads(path.read_text(encoding='utf8'),object_pairs_hook=_unique)
  except FileNotFoundError:held={}
 else:held=copy.deepcopy(getattr(session,'_event_first_clear',{}))
 if type(held) is not dict or held and (set(held)!={'mission','state'} or not _supported(held['mission']) or held['state'] not in ('pending','paused')):
  raise ValueError('Event first-clear history needs reconciliation')
 return path,held


def _save(session,path,held):
 if path is None:session._event_first_clear=copy.deepcopy(held);return
 path.parent.mkdir(parents=True,exist_ok=True);temporary=path.with_suffix('.tmp')
 with temporary.open('w',encoding='utf8') as stream:
  json.dump(held,stream);stream.flush();os.fsync(stream.fileno())
 temporary.replace(path)


def run(session,progress,*,native_events=None,maximum=100):
 local=getattr(session,'_smart_snapshot',None)
 if local is not None and not local.end_only:raise ValueError('Event first clears require an owned Smart scope or standalone account')
 if type(maximum) is not int or not 1<=maximum<=100:raise ValueError('Choose 1-100 free first clears')
 profile=_fresh(session);rows=[];totals=RewardTotals();error=None
 report=dict(results=rows,battlesStarted=0,crystalsSpent=0,clientReported=True,running=False,error=None)
 try:
  path,held=_history(session)
  if held:
   if not _complete(session._initial,held['mission']):raise ValueError('An earlier event first clear is unconfirmed or unchanged; no repeat sent')
   _save(session,path,{})
  if native_events is None:native_events=session.rpc('BattleRpc','GetEvents')
  for index in range(maximum):
   job_control.checkpoint()
   if index:native_events=session.rpc('BattleRpc','GetEvents')
   options=_options(session._initial,native_events,profile)
   if not options:break
   row=options[0];key=events.mission_key(decode(row['identifier']));before=_rating(session._initial,key)
   owner=str(profile.get('allyCode') or '')
   crystals=next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==2),0)
   _save(session,path,dict(mission=key,state='pending'))
   before_counters=_counters(session._initial);compatible=[]
   def criteria(data):
    import marquee_quest_routes
    statistics,targets=marquee_quest_routes.criteria(session._initial,profile,row['squad'],data)
    compatible[:]=targets
    return statistics
   progress(dict(report,current='Free event first clear: '+row.get('name',key),running=True))
   request=field(1,row['identifier'])+field(4,row['squad'])+field(5,row['event'])+field(6,row['instance'])+field(7,1)
   try:
    report['battlesStarted']+=1
    _,receipt=battles.enter_and_report_win(session,request,stars=3,refresh=False,criteria=criteria)
   except RpcError as failure:
    if getattr(failure,'battle_started',None) is False:_save(session,path,{})
    raise
   totals.receive(receipt);profile=_fresh(session,battle=row['identifier'])
   after_crystals=next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==2),0)
   if str(profile.get('allyCode') or '')!=owner:raise ValueError('Event confirmation belongs to another saved account')
   report['crystalsSpent']+=max(0,crystals-after_crystals)
   if report['crystalsSpent']:raise ValueError('Unexpected crystal reduction during a free event first clear')
   after=_rating(session._initial,key)
   if not _complete(session._initial,key) or after<=before:
    _save(session,path,dict(mission=key,state='paused'))
    raise ValueError('The event first clear was not saved; unchanged entries are paused')
   _save(session,path,{})
   after_counters=_counters(session._initial);quest_progress=[]
   for target in compatible:
    previous=before_counters.get(target['id']);current=after_counters.get(target['id'])
    if previous and current and previous[1]==current[1]==target['target'] and current[0]>previous[0]:
     quest_progress.append(dict(questId=target['id'],activity=target['description'],before=previous[0],current=current[0],target=target['target'],status='progress verified',method='client-reported party criteria verified against saved counter'))
   rows.append(dict(activity=row.get('name',key),mission=key,event=row['event'],status='first clear verified',questProgress=quest_progress,
       serverProgressBefore=before,serverProgressAfter=after,stars=after-4 if after in (5,6,7) else None,
       confirmation='Fresh saved native mission progress',clientReported=True))
   progress(dict(report,running=True,**totals.snapshot()))
 except job_control.JobCancelled:raise
 except Exception as failure:
  error=str(failure) if isinstance(failure,ValueError) else 'Event first clear could not be confirmed; no retry sent ('+type(failure).__name__+')'
  rows.append(dict(activity='Free event first clears',status='blocked',reason=error))
 report.update(error=error,**totals.snapshot())
 return profile,report


def routine_enabled(payload):
 enabled=payload.get('eventsRoutine',True)
 if type(enabled) is not bool:raise ValueError('Invalid solo event routine setting')
 return enabled


def before_action(session,payload,progress):
 enabled=routine_enabled(payload)
 steps=payload.get('steps')
 if steps is not None:
  from smart import STEPS
  if type(steps) is not list or any(step not in STEPS for step in steps) or len(set(steps))!=len(steps):return None
  if 'events' not in steps and not enabled:return None
 initial=getattr(session,'_initial',None)
 if not isinstance(initial,dict):return None
 if not any(_supported(key) and progress in (3,4,5,6) and not _completed_rating(key,progress)
            for key,progress in _ratings(initial).items()):return None
 profile=profile_from_initial(session,initial);native_events=session.rpc('BattleRpc','GetEvents')
 if not _options(initial,native_events,profile):return None
 value=run(session,progress,native_events=native_events)
 seed=getattr(session,'_smart_start_snapshot',None)
 if seed is not None:session._smart_start_snapshot=(value[0],copy.deepcopy(session._initial),time.monotonic(),seed[3])
 return value


def attach(value,cleared):
 if cleared is None:return value
 profile,result=value[:2];totals=RewardTotals();totals.restore(result);previous=totals.receipts
 totals.restore(cleared[1]);totals.receipts+=previous
 return (profile,dict(result,eventFirstClears=cleared[1],**totals.snapshot()),*value[2:])
