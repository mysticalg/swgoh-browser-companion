"""Client-reported GW outcomes, with native map and retained-roster checks.

This uses the existing requested-outcome interface, not turn simulation. No
health, protection, turn meter, cooldown, node or SIM flag is manufactured.
"""
import hashlib

import galactic_war_daily as daily
import galactic_war_journal as journals
import job_control
import war
from battles import win_payload
from protocol import account_snapshot,decode,field,first,text,RpcError


def _advanced(initial,profile,context):
 current=war._current(initial,profile,context['warId'])
 return bool(current and (current['warsCompleted']>context['wins'] or
             current['warsCompleted']==context['wins'] and current['battlesCompleted']>context['battle']))


def _owner(session):
 local=getattr(session,'_smart_snapshot',None)
 return (job_control.current() or {}).get('id') or 'session-'+str(id(local or session))


def _runtime(session):
 value=getattr(session,'_galactic_war_combat_checks',None)
 owner=_owner(session)
 if value is None or value.get('owner')!=owner:
  value=dict(items=[],roster=None,owner=owner);session._galactic_war_combat_checks=value
 return value


def admission(session,profile,identity):
 local=getattr(session,'_smart_snapshot',None);runtime=_runtime(session)
 source=getattr(local,'confirmed_initial',session._initial)
 native=war._current(source,profile,identity)
 journals.for_session(session).check(approved=tuple(item['token'] for item in runtime['items']),run=_owner(session),native=native)


def _fingerprint(initial,planned):
 inventory=decode(first(initial,5,b''));selected=set(planned['selected'])
 owned=[raw for raw in inventory.get(1,[]) if text(decode(raw),1) in selected]
 return hashlib.sha256(planned['request']+b''.join(sorted(planned['warRoster']))+b''.join(sorted(owned))).hexdigest()


def attempt(session,profile):
 planned=daily.plan(session._initial,profile,require_daily=False)
 before=war._current(session._initial,profile,planned['warId'])
 player=text(session._initial,1)
 if not player:raise ValueError('A confirmed account identity is required for Galactic War battles')
 local=getattr(session,'_smart_snapshot',None)
 owner=_owner(session)
 context=dict(warId=planned['warId'],nodeId=planned['nodeId'],wins=before['warsCompleted'],
              battle=before['battlesCompleted'],run=owner,fingerprint=_fingerprint(session._initial,planned))
 journal=journals.for_session(session);runtime=_runtime(session)
 native_initial=getattr(local,'confirmed_initial',session._initial)
 native=war._current(native_initial,profile,planned['warId'])
 approved=tuple(item['token'] for item in runtime['items'] if item['context']['run']==owner)
 job_control.checkpoint()
 token=journal.begin(context,planned['request'],approved=approved,native=native)
 row=dict(activity='Galactic War battle',warId=planned['warId'],nodeId=planned['nodeId'],
          before=before['battlesCompleted'],status='entering',clientReported=True,
          method='client-reported Galactic War outcome',savedAccountConfirmed=False)
 item=dict(token=token,journal=journal,context=context,row=row)
 started=False
 try:
  reply=session.rpc('BattleRpc','BattleStart',planned['request']);started=True
  row['entryAccepted']=True
  data=first(reply,1,b'')
  if not isinstance(data,bytes) or not data:raise ValueError('Galactic War entry returned no native battle data')
  finish=win_payload(data,3,1)
  journal.update(token,'finishing')
  reply=session.rpc('BattleRpc','BattleFinish',finish)
  # The owned Smart adapter has applied only returned native WarStatus fields.
  # Outside Smart, the independent full read supplies the authoritative map.
  profile=account_snapshot(session)
  if not _advanced(session._initial,profile,context):
   journal.update(token,'uncertain' if local is not None else 'no-progress')
   row.update(status='unverified',reason='The Galactic War battle did not establish saved node progress; no repeat sent')
   return profile,row,reply,row['reason']
  current=war._current(session._initial,profile,planned['warId'])
  if current['battlesCompleted']!=before['battlesCompleted']+1 or current['warsCompleted']<before['warsCompleted']:
   raise ValueError('Galactic War advanced by an unexpected number of battles; no repeat sent')
  pools=daily._roster(daily._war(session._initial,planned['warId']))
  if local is not None:
   statuses=[decode(raw) for raw in reply.get(17,[]) if text(decode(raw),1)==planned['warId']]
   if len(statuses)!=1:raise ValueError('Galactic War needs an explicit native result before another battle')
   journal.update(token,'acknowledged');runtime['items'].append(item)
   runtime['roster']=(planned['warId'],pools)
   row.update(status='progress awaiting final account check',verificationPending=True)
  else:
   journal.update(token,'verified');row.update(status='progress verified',savedAccountConfirmed=True)
  row['battlesCompleted']=current['battlesCompleted']
  return profile,row,reply,None
 except job_control.JobCancelled:
  journal.update(token,'uncertain');raise
 except Exception as failure:
  journal.update(token,'rejected' if not started and isinstance(failure,RpcError) else 'uncertain')
  row.update(status='unverified',reason=str(failure)+'; no repeat sent')
  return profile,row,{},row['reason']


def reconcile(session,profile):
 runtime=getattr(session,'_galactic_war_combat_checks',None)
 if not runtime or not runtime['items']:return
 try:
  for item in runtime['items']:
   if not _advanced(session._initial,profile,item['context']):
    raise RuntimeError('Galactic War battle progress did not match the final saved account')
  identity,expected=runtime['roster']
  current=daily._roster(daily._war(session._initial,identity))
  if current!=expected:raise RuntimeError('Galactic War retained health or cooldowns changed before the final account check')
  for item in runtime['items']:
   item['journal'].update(item['token'],'verified')
   item['row'].update(status='progress verified',verificationPending=False,savedAccountConfirmed=True)
 finally:
  session._galactic_war_combat_checks=None
