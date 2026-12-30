"""Bounded first clears before Smart owns its local snapshot.

Uses the existing client-reported PVE outcome policy. Only free, unlocked
character Challenges are eligible; persisted pending entries prevent replay.
"""
import copy
import hashlib
import json
import os
import time
from pathlib import Path

import activities
import battles
import events
from protocol import account_snapshot,decode,field,first,native_session,profile_from_initial,text,RpcError

FRAGMENT='complete_challenge_battle'


def _unique(pairs):
 row=dict(pairs)
 if len(row)!=len(pairs):raise ValueError('Duplicate Challenge first-clear history field')
 return row


def _fresh(session):
 session._account_read_cache=None;session._account_enriched_cache=None
 return account_snapshot(session)


def _history(session):
 if native_session(session) and getattr(session,'endpoint',None):
  from runtime_config import data_directory
  player=text(session._initial,1)
  if not player:raise ValueError('A confirmed Challenge account is required')
  path=data_directory()/'challenge-first-clears'/(hashlib.sha256(player.encode()).hexdigest()+'.json')
  try:
   row=json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=_unique)
  except FileNotFoundError:row={}
  if type(row) is not dict or row and (set(row)!={'mission','state'} or type(row['mission']) is not str or row['state'] not in ('pending','paused')):
   raise ValueError('Challenge first-clear history needs reconciliation')
  return path,row
 return None,copy.deepcopy(getattr(session,'_challenge_first_clear',{}))


def _save(session,path,row):
 if path is None:session._challenge_first_clear=copy.deepcopy(row);return
 path.parent.mkdir(parents=True,exist_ok=True)
 temporary=path.with_suffix('.tmp')
 with temporary.open('w',encoding='utf-8') as stream:
  json.dump(row,stream);stream.flush();os.fsync(stream.fileno())
 temporary.replace(path)


def _cleared(initial,mission):
 return any(events.mission_key(decode(first(decode(raw),1,b'')))==mission and first(decode(raw),2)==7
            for raw in initial.get(62,[]))


def _options(initial,native_events,profile):
 options=[]
 for row in events.event_plan(initial,native_events,profile):
  if row.get('mode')!='win' or not row.get('squad') or row.get('costs') or row.get('reason'):continue
  mission=events.MISSIONS.get(events.mission_key(decode(row['identifier'])),{})
  if (mission.get('campaign'),mission.get('map'))!=('EVENTS','CHALLENGES'):continue
  if mission.get('cost') or mission.get('conditionalCost') or row.get('progress') not in (3,4,5,6):continue
  options.append(row)
 return options


def run(session,payload,progress):
 if payload:raise ValueError('Free Challenge first clears have no spending options')
 if getattr(session,'_smart_snapshot',None) is not None:raise ValueError('Challenge first clears require an independent account snapshot')
 profile=_fresh(session);rows=[];error=None;spent=0
 result=dict(results=rows,error=None,running=False,crystalsSpent=0,clientReported=True)
 try:
  path,held=_history(session)
  if held:
   if not _cleared(session._initial,held['mission']):
    raise ValueError('An earlier Challenge first clear is unconfirmed or unchanged; no repeat sent')
   _save(session,path,{})
  if not activities.remaining(profile,FRAGMENT):return profile,result
  native_events=session.rpc('BattleRpc','GetEvents')
  if activities.challenge_options(session._initial,native_events,profile['serverTime']):return profile,result
  options=_options(session._initial,native_events,profile)
  if not options:
   rows.append(dict(activity='Challenge first clear',status='blocked',reason='No free unlocked Challenge has an eligible squad'))
   return profile,result
  row=options[0];key=events.mission_key(decode(row['identifier']))
  request=field(1,row['identifier'])+field(4,row['squad'])+field(5,row['event'])+field(6,row['instance'])+field(7,1)
  needed=activities.remaining(profile,FRAGMENT)
  crystals=next((c['quantity'] for c in profile.get('currencies',[]) if c.get('type')==2),0)
  code=str(profile.get('allyCode'));_save(session,path,dict(mission=key,state='pending'))
  progress(dict(result,running=True,current='Clearing a free Challenge for daily SIM access'))
  try:battles.enter_and_report_win(session,request,stars=3,refresh=False)
  except RpcError as failure:
   if getattr(failure,'battle_started',None) is False:_save(session,path,{})
   raise
  profile=_fresh(session)
  if str(profile.get('allyCode'))!=code:raise ValueError('Challenge confirmation belongs to another account')
  after=next((c['quantity'] for c in profile.get('currencies',[]) if c.get('type')==2),0)
  spent=max(0,crystals-after)
  if spent:raise ValueError('Unexpected crystal reduction during a free Challenge; stopped')
  if not _cleared(session._initial,key):
   _save(session,path,dict(mission=key,state='paused'))
   raise ValueError('The Challenge did not save three stars; unchanged entries are paused')
  _save(session,path,{})
  if activities.remaining(profile,FRAGMENT)>=needed:raise ValueError('Challenge stars saved but the daily counter did not advance; stopped')
  rows.append(dict(activity='Challenge first clear',status='verified',mission=key,event=row['event'],stars=3,
                   confirmation='Fresh saved mission stars and daily counter',clientReported=True))
 except Exception as failure:
  error='Challenge first clear stopped: '+str(failure) if isinstance(failure,ValueError) else 'Challenge first clear could not be confirmed; no retry sent ('+type(failure).__name__+')'
  rows.append(dict(activity='Challenge first clear',status='blocked',reason=error))
 result.update(error=error,crystalsSpent=spent)
 return profile,result


def before_action(session,payload,progress):
 """Only daily-enabled Smart runs; preserve its fresh pre-action seed."""
 steps=payload.get('steps')
 if steps is not None and (type(steps) is not list or 'dailies' not in steps):return None
 initial=getattr(session,'_initial',None)
 if not isinstance(initial,dict):return None
 profile=profile_from_initial(session,initial)
 if not activities.remaining(profile,FRAGMENT):return None
 # Existing SIM access needs no extra full account reads. Unavailable events
 # stay with the normal daily planner, which presents their native blockers.
 native_events=session.rpc('BattleRpc','GetEvents')
 if activities.challenge_options(initial,native_events,profile['serverTime']):return None
 if not _options(initial,native_events,profile):return None
 value=run(session,{},progress)
 seed=getattr(session,'_smart_start_snapshot',None)
 if seed is not None:session._smart_start_snapshot=(value[0],copy.deepcopy(session._initial),time.monotonic(),seed[3])
 return value
