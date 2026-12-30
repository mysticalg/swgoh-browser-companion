"""Farm free native event rewards and verify Moroff's first owned Era level.

Runs before the Smart snapshot owner. Cleared tiers use native SIM; first
clears use the existing, explicitly labelled client-reported PVE interface.
No paid entries, refills, shops or invented inventory are admitted.
"""
import copy
import hashlib
import json
import os
import time

import activities
import battles
import coliseum_combat_plan as combat
import coliseum_journal as coliseum_history
import coliseum_upgrades as upgrades
import events
import farming
import job_control
import questera
import traincraft
from protocol import account_snapshot,decode,field,first,native_session,profile_from_initial,text
from rewards import item_name

MODULE='era_upgrade_basic_1'
PENDING={'event','sim','upgrade','paused'}


def _fresh(session):
 session._account_read_cache=None;session._account_enriched_cache=None
 return account_snapshot(session)


def _count(initial):return traincraft.counts(decode(first(initial,5,b'')),5).get(MODULE,0)


def _unique(pairs):
 row=dict(pairs)
 if len(row)!=len(pairs):raise ValueError('Duplicate Moroff preparation history field')
 return row


def _history(session):
 path=None
 if native_session(session) and getattr(session,'endpoint',None):
  from runtime_config import data_directory
  player=text(session._initial,1)
  if not player:raise ValueError('A confirmed account is required for Moroff preparation')
  path=data_directory()/'moroff-preparation'/(hashlib.sha256(player.encode()).hexdigest()+'.json')
  try:row=json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=_unique)
  except FileNotFoundError:row={}
 else:row=copy.deepcopy(getattr(session,'_moroff_preparation',{}))
 if (type(row) is not dict or row and (set(row)!={'kind','mission','beforeModules','era'}
     or row.get('kind') not in PENDING or type(row.get('mission')) is not str
     or type(row.get('beforeModules')) is not int or row['beforeModules']<0 or type(row.get('era')) is not str)):
  raise ValueError('Moroff preparation history needs reconciliation')
 return path,row


def _save(session,path,row):
 if path is None:session._moroff_preparation=copy.deepcopy(row);return
 path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_suffix('.tmp')
 with temp.open('w',encoding='utf-8') as stream:
  json.dump(row,stream);stream.flush();os.fsync(stream.fileno())
 temp.replace(path)


def _three_stars(initial,key):
 return any(events.mission_key(decode(first(decode(raw),1,b'')))==key and first(decode(raw),2)==7 for raw in initial.get(62,[]))


def _free_debits(before,after,materials,updated,mode):
 wallet={row['type']:row['quantity'] for row in after.get('currencies',[])}
 for row in before.get('currencies',[]):
  permitted=1 if mode=='sim' and row['type']==15 else 0
  if row['quantity']-wallet.get(row['type'],0)>permitted:raise ValueError('A free module route unexpectedly debited currency')
 energy={row['type']:row['current'] for row in after.get('energy',[])}
 if any(row['current']>energy.get(row['type'],0) for row in before.get('energy',[])):
  raise ValueError('A free module route unexpectedly used energy')
 if any(value>updated.get(key,0) for key,value in materials.items()):
  raise ValueError('A free module route unexpectedly consumed owned materials')


def _settle(session,path,held):
 if not held:return
 era,levels=questera.levels(session._initial)
 proved=era==held['era'] and (levels.get('MOROFF',0)>=1 if held['kind']=='upgrade' else
     _three_stars(session._initial,held['mission']) if held['kind']=='event' else
     _count(session._initial)>held['beforeModules'] if held['kind'] in ('sim','paused') else False)
 if not proved:raise ValueError('An earlier Moroff preparation request is unconfirmed or unchanged; no repeat sent')
 _save(session,path,{})


def _routes(initial,native_events,profile):
 name=item_name('material',MODULE);rows=[]
 if not name:return []
 for row in events.event_plan(initial,native_events,profile):
  if not row.get('identifier') or row.get('costs') or row.get('reason'):continue
  key=events.mission_key(decode(row['identifier']));mission=events.MISSIONS.get(key,{})
  if name not in farming.DROPS.get(key,[]):continue
  if mission.get('campaign')!='EVENTS' or mission.get('map')!='MARQUEE' or mission.get('cost') or mission.get('conditionalCost'):continue
  if row.get('mode')=='sim' and row.get('progress')==7 and events.sim_enabled(mission):rows.append(row)
  elif row.get('mode')=='win' and row.get('progress') in (3,4,5,6) and row.get('squad'):rows.append(row)
 return sorted(rows,key=lambda row:(row['mode']!='sim',row['event'],row['mission']))


def run(session,payload,progress):
 if payload:raise ValueError('Moroff preparation uses free routes and owned materials only')
 if getattr(session,'_smart_snapshot',None) is not None:raise ValueError('Moroff preparation requires an independent account snapshot')
 profile=_fresh(session);rows=[];report=dict(results=rows,error=None,running=False,crystalsSpent=0,farmed=0,upgraded=0)
 code=str(profile.get('allyCode'));crystals=farming.balance(profile,2)
 def fresh():
  updated=_fresh(session)
  if str(updated.get('allyCode'))!=code:raise ValueError('Moroff preparation confirmation belongs to another account')
  spent=max(0,crystals-farming.balance(updated,2));report['crystalsSpent']=spent
  if spent:raise ValueError('Unexpected crystal reduction during free Moroff preparation')
  return updated
 try:
  path,held=_history(session);_settle(session,path,held)
  if any(row['state'] in coliseum_history._PENDING for row in coliseum_history.for_session(session)._read().values()):
   raise ValueError('An earlier Coliseum attempt awaits confirmation; Moroff preparation is paused')
  ready=combat.preparation(session._initial,int(profile['serverTime']))
  if ready is None:return profile,report
  era=ready['eraId'];gate=next(row for row in questera.DATA['eras'][era]['eraLevel'] if row['level']==1)
  recipe=questera.DATA['recipes'][gate['upgradeRecipeId']]
  ingredients=recipe.get('ingredients',[])
  if (recipe.get('type')!=12 or recipe.get('craftRequirement') or recipe.get('unlockLevel',0)>profile.get('level',0)
      or recipe.get('requiredEraLevel',0)!=0 or not ingredients
      or any(c.get('minQuantity',0)<=0 or c.get('minQuantity')!=c.get('maxQuantity')
             or (c.get('type'),c.get('id')) not in ((3,'ERA_UPGRADE_CURRENCY'),(7,MODULE)) for c in ingredients)):
   raise ValueError('The first Moroff Era recipe is not supported')
  owned=[decode(raw) for raw in decode(first(session._initial,5,b'')).get(1,[]) if text(decode(raw),2).split(':')[0]=='MOROFF']
  if len(owned)!=1 or first(owned[0],8)<gate.get('requiredRarity',99):
   rows.append(dict(activity='Moroff Coliseum preparation',status='blocked',reason='Owned Moroff needs the recipe star requirement'));return profile,report
  needed=sum(c['minQuantity'] for c in ingredients if c['type']==7)
  currency=sum(c['minQuantity'] for c in ingredients if c['type']==3)
  if farming.balance(profile,50)<currency:
   rows.append(dict(activity='Moroff Coliseum preparation',status='blocked',reason='Not enough owned Era upgrade currency'));return profile,report
  for _ in range(8):
   job_control.checkpoint()
   if _count(session._initial)>=needed:break
   if combat.preparation(session._initial,int(profile['serverTime'])) is None:break
   native_events=session.rpc('BattleRpc','GetEvents');routes=_routes(session._initial,native_events,profile)
   if not routes:break
   row=routes[0];key=events.mission_key(decode(row['identifier']));before=_count(session._initial)
   kind='sim' if row['mode']=='sim' else 'event'
   held=dict(kind=kind,mission=key,beforeModules=before,era=era)
   before_profile=copy.deepcopy(profile);before_materials=traincraft.counts(decode(first(session._initial,5,b'')),5)
   _save(session,path,held)
   progress(dict(report,running=True,current='Farming Mk I Grek modules for Moroff'))
   if kind=='sim':
    request=field(1,field(1,row['identifier'])+field(2,1)+field(3,row['event'])+field(4,row['instance']))+field(2,1)
    session.rpc('BattleRpc','RedeemGrindTicketsMulti',request)
   else:
    request=field(1,row['identifier'])+field(4,row['squad'])+field(5,row['event'])+field(6,row['instance'])+field(7,1)
    battles.enter_and_report_win(session,request,stars=3,refresh=False)
   profile=fresh();after=_count(session._initial)
   _free_debits(before_profile,profile,before_materials,traincraft.counts(decode(first(session._initial,5,b'')),5),row['mode'])
   if kind=='event' and not _three_stars(session._initial,key):raise ValueError('The module source did not save three stars; no repeat sent')
   if after<=before:
    _save(session,path,dict(held,kind='paused'))
    raise ValueError('The event did not deliver the required modules; unchanged requests are paused')
   _save(session,path,{})
   report['farmed']+=after-before
   rows.append(dict(activity='Moroff module farming',status='verified',mission=key,modulesReceived=after-before,
                    mode=row['mode'],clientReported=kind=='event',confirmation='Fresh owned module inventory'))
  if _count(session._initial)<needed:
   rows.append(dict(activity='Moroff Coliseum preparation',status='blocked',reason='No further available free module route; waiting for the game',ownedModules=_count(session._initial),requiredModules=needed))
   return profile,report
  quote=questera.quote(session._initial,profile,dict(base='MOROFF',level=1))
  if not quote:
   rows.append(dict(activity='Moroff Coliseum preparation',status='blocked',reason='The first Era upgrade is not affordable or eligible'));return profile,report
  if combat.preparation(session._initial,int(profile['serverTime'])) is None:return profile,report
  state=upgrades._state(session._initial,profile,['MOROFF'])
  job_control.checkpoint();_save(session,path,dict(kind='upgrade',mission='',beforeModules=_count(session._initial),era=era))
  session.rpc('SagaRpc','LevelUpEraUnit',field(1,'MOROFF')+field(2,1))
  profile=fresh();after=upgrades._state(session._initial,profile,['MOROFF'])
  if (after[0]!=state[0] or after[1]!={**state[1],'MOROFF':1}
      or not upgrades._matches(state[2],after[2],quote['costs']) or not upgrades._matches(state[3],after[3],quote['materials'])):
   raise ValueError('Moroff Era level or exact upgrade costs could not be confirmed; no retry sent')
  _save(session,path,{})
  report.update(upgraded=1,spent=quote['costs'])
  rows.append(dict(activity='Moroff first Era upgrade',status='verified',level=1,costs=quote['costs'],materials=quote['materials']))
 except job_control.JobCancelled:raise
 except Exception as failure:
  report['error']='Moroff preparation stopped: '+(str(failure) if isinstance(failure,ValueError) else type(failure).__name__+'; no retry sent')
  rows.append(dict(activity='Moroff Coliseum preparation',status='blocked',reason=report['error']))
 return profile,report


def before_action(session,payload,progress):
 routine=payload.get('coliseumRoutine',True)
 if type(routine) is not bool or payload.get('autoUpgrades',False) is not True and not routine:return None
 steps=payload.get('steps')
 if steps is not None and (type(steps) is not list or not routine and 'coliseum' not in steps):return None
 initial=getattr(session,'_initial',None)
 if not isinstance(initial,dict):return None
 profile=profile_from_initial(session,initial)
 if combat.preparation(initial,int(profile['serverTime'])) is None:return None
 value=run(session,{},progress);seed=getattr(session,'_smart_start_snapshot',None)
 if seed is not None:session._smart_start_snapshot=(value[0],copy.deepcopy(session._initial),time.monotonic(),seed[3])
 return value
