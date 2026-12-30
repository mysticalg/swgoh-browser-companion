"""Claim earned Era ranks and add recommended owned/loaned Overcharge stats.

Native points are a per-unit allowance, not a shared wallet. Allocation is
monotonic: no existing stat level is reduced, reset or bought. Final native
account data confirms every acknowledged change before its journal is cleared.
"""
import copy
import gzip
import hashlib
import json
import os
from pathlib import Path
import uuid

import activities
import coliseum_journal
import job_control
import smart_snapshot
import traincraft
from free_rewards import seconds
from protocol import ALLOWED_METHODS,RpcError,account_snapshot,decode,field,first,native_session,text
from rewards import RewardTotals

ALLOWED_METHODS.update({('SagaRpc','ClaimTotalEraLevelReward'),('SagaRpc','UpdateOverchargeStatGroups')})
with gzip.open(Path(__file__).with_name('era-automation-catalogue.json.gz'),'rt',encoding='utf-8') as stream:DATA=json.load(stream)
with gzip.open(Path(__file__).with_name('overcharge-catalogue.json.gz'),'rt',encoding='utf-8') as stream:STATS=json.load(stream)


def _int(row,tag):
 values=row.get(tag,[0])
 if len(values)!=1 or type(values[0]) is not int or not 0<=values[0]<2**31:raise ValueError('Ambiguous native Overcharge number')
 return values[0]


def _status(initial):
 if len(initial.get(84,[]))!=1:raise ValueError('A single native Era status is required')
 row=decode(initial[84][0])
 if len(row.get(1,[]))!=1 or not text(row,1):raise ValueError('A native Era identity is required')
 return row


def _records(status,loaned):
 rows={}
 for raw in status.get(8 if loaned else 3,[]):
  row=decode(raw);base=text(row,1)
  if not base or len(row.get(1,[]))!=1 or base in rows:raise ValueError('Ambiguous Era unit status')
  groups={}
  for value in row.get(3 if loaned else 4,[]):
   group=decode(value);identity=text(group,1)
   if not identity or identity in groups:raise ValueError('Ambiguous Overcharge stat group')
   groups[identity]=_int(group,3)
  groups={k:v for k,v in groups.items() if v}
  # ProtoOutput marks AppliedOverchargePoints obsolete on both status types.
  # The native EraTypeUnitStatus factory derives spend from group levels.
  # Keep the received legacy counter separate; never manufacture that field.
  costs=_costs(DATA['eras'][text(status,1)])[1] if groups else {}
  if any(k not in costs or v>len(costs[k]) for k,v in groups.items()):raise ValueError('Unknown native Overcharge group level')
  spent=sum(sum(costs[k][:v]) for k,v in groups.items())
  rows[base]=dict(groups=groups,applied=spent,reportedApplied=_int(row,2 if loaned else 3),level=0 if loaned else _int(row,2))
 return rows


def definition(initial,now):
 if type(now) not in (int,float) or not 0<now<2**53:return None
 if len(initial.get(84,[]))!=1:return None
 status=_status(initial);row=DATA['eras'].get(text(status,1))
 return row if row and row['start']<=now*1000<row['end'] else None


def _costs(definition):
 entry=STATS['definitions'].get(definition['overchargeId'])
 if not entry:raise ValueError('Native Overcharge configuration is unavailable')
 table=STATS['tables'].get(entry['levelsPerTierTableId'],{})
 tiers={int(row['key']):int(row['value']) for row in table.get('row',[])}
 slots=list(entry['statGroupId'])
 costs={};positions={}
 for identity in slots:
  group=STATS['groups'].get(identity,{})
  cost=[];position=[]
  for index,tier in enumerate(group.get('tier',[]),1):
   count=tiers.get(index);amount=tier.get('levelCost')
   if type(count) is not int or count<=0 or type(amount) is not int or amount<=0:raise ValueError('Invalid native Overcharge tier costs')
   cost.extend([amount]*count);position.extend([index]*count)
  if not cost:raise ValueError('Missing native Overcharge stat tiers')
  costs[identity]=cost;positions[identity]=position
 return slots,costs,positions


def allocation(definition,base,current,points):
 slots,costs,tiers=_costs(definition);groups=dict(current['groups'])
 if set(groups)-set(slots):raise ValueError('An existing Overcharge group is outside the native definition')
 if any(type(v) is not int or not 0<=v<=len(costs[k]) for k,v in groups.items()):raise ValueError('An existing Overcharge level is invalid')
 spent=sum(sum(costs[k][:v]) for k,v in groups.items())
 if spent!=current['applied']:raise ValueError('Existing Overcharge levels disagree with applied points')
 allowance=min(points,definition['maxPoints'])
 if allowance<spent:raise ValueError('Applied Overcharge exceeds the native point allowance')
 recommended=definition['recommendations'].get(base)
 if not recommended:return None
 order=list(reversed(recommended))+[k for k in slots if k not in recommended]
 if len(set(order))!=len(order) or set(order)!=set(slots):raise ValueError('Ambiguous native Overcharge recommendations')
 while True:
  choices=[k for k in order if groups.get(k,0)<len(costs[k]) and spent+costs[k][groups.get(k,0)]<=allowance]
  if not choices:break
  chosen=min(choices,key=lambda k:(tiers[k][groups.get(k,0)],order.index(k)))
  level=groups.get(chosen,0);spent+=costs[chosen][level];groups[chosen]=level+1
 return dict(groups={k:v for k,v in groups.items() if v},applied=spent) if groups!=current['groups'] else None


def targets(initial,definition,now):
 status=_status(initial);era=text(status,1);schedule=activities.ERAS.get(era,{})
 owned={text(decode(raw),2).split(':')[0] for raw in decode(first(initial,5,b'')).get(1,[])}
 rows=[]
 for base in schedule.get('units',[]):
  if base in owned and 0<seconds(schedule.get('unitRelease',{}).get(base,0))<=now:rows.append((base,False))
 for row in schedule.get('loaned',[]):
  base=row['id']
  if seconds(row['expireTime'])>now and base not in {b for b,_ in rows}:rows.append((base,True))
 return rows


def has_work(initial,profile,apply):
 row=definition(initial,profile.get('serverTime'))
 if row is None:return False
 status=_status(initial);total=sum(unit['level'] for unit in _records(status,False).values())
 if any(_int(status,4)<r['start']<=total for r in row['rewards']):return True
 if apply and _int(status,7):
  for base,loaned in targets(initial,row,profile['serverTime']):
   current=_records(status,loaned).get(base,dict(groups={},applied=0,level=0))
   if allocation(row,base,current,_int(status,7)):return True
 return False


def _unique(pairs):
 row=dict(pairs)
 if len(row)!=len(pairs):raise ValueError('Duplicate Overcharge history field')
 return row


class Journal:
 def __init__(self,path=None):self.path=path;self.memory=[]
 def read(self):
  if self.path is None:return copy.deepcopy(self.memory)
  try:rows=json.loads(self.path.read_text(encoding='utf-8'),object_pairs_hook=_unique)
  except FileNotFoundError:return []
  if type(rows) is not list or len(rows)>256:raise ValueError('Overcharge history needs reconciliation')
  required={'token','era','kind','base','loaned','rank','groups','applied','points','state'}
  for row in rows:
   if (type(row) is not dict or set(row)!=required or row['kind'] not in ('claim','allocate') or row['state'] not in ('pending','acknowledged')
       or any(type(row[k]) is not str or len(row[k])>150 for k in ('token','era','base'))
       or type(row['loaned']) is not bool or any(type(row[k]) is not int or not 0<=row[k]<2**31 for k in ('rank','applied','points'))
       or type(row['groups']) is not dict or any(type(k) is not str or type(v) is not int or not 0<=v<10000 for k,v in row['groups'].items())):
    raise ValueError('Overcharge history needs reconciliation')
  return rows
 def write(self,rows):
  if self.path is None:self.memory=copy.deepcopy(rows);return
  self.path.parent.mkdir(parents=True,exist_ok=True);temp=self.path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
  try:
   with temp.open('x',encoding='utf-8') as stream:json.dump(rows,stream);stream.flush();os.fsync(stream.fileno())
   temp.replace(self.path)
  finally:temp.unlink(missing_ok=True)


def _journal(session):
 if native_session(session) and getattr(session,'endpoint',None):
  from runtime_config import data_directory
  identity=text(session._initial,1)
  if not identity:raise ValueError('A confirmed account is required for Overcharge')
  return Journal(data_directory()/'era-overcharge'/(hashlib.sha256(identity.encode()).hexdigest()+'.json'))
 if not isinstance(getattr(session,'_era_overcharge_journal',None),Journal):session._era_overcharge_journal=Journal()
 return session._era_overcharge_journal


def _proved(status,row):
 if text(status,1)!=row['era']:return False
 if row['kind']=='claim':return _int(status,4)>=row['rank']
 unit=_records(status,row['loaned']).get(row['base'])
 return bool(unit and unit['applied']>=row['applied'] and all(unit['groups'].get(k,0)>=v for k,v in row['groups'].items()) and _int(status,7)>=row['points'])


def _settle(journal,status,approved=()):
 kept=[]
 for row in journal.read():
  if row['state']=='acknowledged' and row['token'] in approved:kept.append(row)
  elif not _proved(status,row):raise ValueError('An earlier Overcharge request is unconfirmed; no repeat sent')
 journal.write(kept)


def _begin(journal,context,row):
 _settle(journal,_status(context['session']._initial),context['tokens'])
 rows=journal.read();row=dict(row,token=uuid.uuid4().hex,state='pending');rows.append(row);journal.write(rows)
 return row['token']


def _ack(journal,context,token):
 rows=journal.read();row=next(row for row in rows if row['token']==token);row['state']='acknowledged'
 # A later monotonic acknowledgement proves the earlier allocation too.
 # Retain the latest target per unit/rank until the final native read.
 def superseded(old):
  if old['token']==token or old['token'] not in context['tokens'] or old['state']!='acknowledged':return False
  if any(old[k]!=row[k] for k in ('era','kind','base','loaned')):return False
  return row['rank']>=old['rank'] if row['kind']=='claim' else row['applied']>=old['applied'] and all(row['groups'].get(k,0)>=v for k,v in old['groups'].items())
 journal.write([old for old in rows if not superseded(old)]);context['tokens'].add(token)


def reconcile(session,profile):
 context=getattr(session,'_era_overcharge_context',None)
 if not context:return
 journal=_journal(session);_settle(journal,_status(session._initial))
 for report in context['reports']:
  report['verification'].update(pending=False,verified=True,source='final native account snapshot')
  for row in report['results']:
   if row.get('status')=='awaiting final account update':row['status']='verified'
 context['tokens'].clear()


def _unchanged_resources(before,after,materials,updated):
 wallet={c['type']:c['quantity'] for c in after.get('currencies',[])}
 if any(c['quantity']>wallet.get(c['type'],0) for c in before.get('currencies',[])):raise ValueError('Overcharge unexpectedly debited currency')
 if any(v>updated.get(k,0) for k,v in materials.items()):raise ValueError('Overcharge unexpectedly consumed owned materials')


def _coliseum_admission(session,owner):
 rows=coliseum_journal.for_session(session)._read()
 approved=set();held=getattr(session,'_coliseum_proper_pending',None)
 if (owner is not None and isinstance(held,dict) and held.get('snapshotOwner') is owner
     and not (held.get('report') or {}).get('error')):approved.update(held.get('tokens') or [])
 for held in getattr(session,'_coliseum_pending',None) or []:
  if (owner is not None and held.get('snapshotOwner') is owner
      and not (held.get('report') or {}).get('error')
      and ((held.get('report') or {}).get('scoreEntryVerified')
           or (held.get('score') or {}).get('verified') is True and (held.get('score') or {}).get('score',0)>0)
      and rows.get(held.get('token'),{}).get('state')=='submitted'):
   approved.add(held.get('token'))
 current=job_control.current();identities={current['id']} if current else set()
 if owner is not None:identities.add('smart-'+owner.revision)
 if any(token not in approved and row['state'] in coliseum_journal._PENDING and row['runId'] in identities
        for token,row in rows.items()):
  raise ValueError('The current Coliseum battle awaits confirmation; Overcharge changes are paused')
 # Prior quarantines still block Coliseum entry/finish replay. Independent
 # current-state stat updates do not replay or resolve those old battles.
 return any(row['state'] in coliseum_journal._PENDING for row in rows.values())


def _declined(failure):
 for _ in range(6):
  if failure is None:return None
  if (isinstance(failure,RpcError) and failure.code in (4,5,9,32,40)
      and getattr(failure,'rpc_service',None)=='SagaRpc'
      and getattr(failure,'rpc_method',None) in ('ClaimTotalEraLevelReward','UpdateOverchargeStatGroups')):return failure
  failure=failure.__cause__ if failure.__cause__ is not None else failure.__context__
 return None


@smart_snapshot.tracked(end_only=True)
def run(session,payload,progress):
 if set(payload)-{'apply'} or type(payload.get('apply',False)) is not bool:raise ValueError('Choose whether to apply earned Overcharge points')
 profile=account_snapshot(session);rows=[];totals=RewardTotals()
 report=dict(results=rows,error=None,running=False,crystalsSpent=0,claimed=0,unitsUpdated=0,
             verification=dict(pending=False,verified=True),eraOvercharge=True)
 definition_row=definition(session._initial,profile['serverTime'])
 if definition_row is None:return profile,report
 owner=getattr(session,'_smart_snapshot',None);context=getattr(session,'_era_overcharge_context',None)
 if context is None or context['owner'] is not owner:
  context=dict(owner=owner,session=session,tokens=set(),reports=[]);session._era_overcharge_context=context
 context['reports'].append(report)
 journal=_journal(session);code=str(profile.get('allyCode'))
 try:
  status=_status(session._initial);era=text(status,1);_settle(journal,status,context['tokens'])
  if _coliseum_admission(session,owner):report['coliseumHistoryPending']=True
  total=sum(row['level'] for row in _records(status,False).values())
  # TotalEraLevelRenderData.Factory picks the FIRST RankStart above the
  # saved claimed rank. The game accepts those milestone starts in order,
  # not the account's current total or a rank-range end.
  eligible=sorted({r['start'] for r in definition_row['rewards'] if _int(status,4)<r['start']<=total})
  operations=[dict(kind='claim',base='',loaned=False,rank=rank,groups={},applied=0,points=_int(status,7)) for rank in eligible]
  index=0;token=None
  for _ in range(len(operations)+82):
   job_control.checkpoint();status=_status(session._initial)
   if text(status,1)!=era:raise ValueError('The active Era changed during Overcharge automation')
   if operations:operation=operations.pop(0)
   elif payload.get('apply',False):
    candidates=targets(session._initial,definition_row,profile['serverTime']);operation=None
    while index<len(candidates):
     base,loaned=candidates[index];index+=1
     current=_records(status,loaned).get(base,dict(groups={},applied=0,level=0))
     planned=allocation(definition_row,base,current,_int(status,7))
     if planned:
      operation=dict(kind='allocate',base=base,loaned=loaned,rank=0,groups=planned['groups'],applied=planned['applied'],points=_int(status,7));break
    if operation is None:break
   else:break
   before=copy.deepcopy(profile);materials=traincraft.counts(decode(first(session._initial,5,b'')),5)
   token=_begin(journal,context,dict(operation,era=era));report['verification'].update(pending=True,verified=False)
   progress(dict(report,running=True,current='Claiming Era rewards' if operation['kind']=='claim' else 'Applying Overcharge to '+operation['base']+(' (loaned)' if operation['loaned'] else '')))
   if operation['kind']=='claim':
    response=session.rpc('SagaRpc','ClaimTotalEraLevelReward',field(1,operation['rank']));totals.receive(response)
   else:
    request=field(1,operation['base'])+b''.join(field(2,field(1,k)+field(3,v)) for k,v in sorted(operation['groups'].items()))
    response=session.rpc('SagaRpc','UpdateOverchargeStatGroups',request)
    returned=decode(first(response,1,b''))
    if not _proved(returned,dict(operation,era=era)):raise ValueError('Overcharge allocation was not confirmed by the native response')
   profile=account_snapshot(session)
   if str(profile.get('allyCode'))!=code:raise ValueError('Overcharge confirmation belongs to another account')
   _unchanged_resources(before,profile,materials,traincraft.counts(decode(first(session._initial,5,b'')),5))
   if not _proved(_status(session._initial),dict(operation,era=era)):raise ValueError('Overcharge state did not match the accepted request')
   _ack(journal,context,token)
   if operation['kind']=='claim':report['claimed']+=1
   else:report['unitsUpdated']+=1
   rows.append(dict(activity='Era level rewards' if operation['kind']=='claim' else 'Era Overcharge',status='awaiting final account update',
                    unit=operation['base'] or None,loaned=operation['loaned'],rank=operation['rank'],groups=operation['groups'],appliedPoints=operation['applied']))
  if owner is None:reconcile(session,profile)
 except job_control.JobCancelled:raise
 except Exception as failure:
  rejected=_declined(failure)
  if rejected is not None and token is not None:
   journal.write([row for row in journal.read() if row['token']!=token])
  report['error']='Era Overcharge stopped: '+('game declined the request (code '+str(rejected.code)+'); no retry sent' if rejected is not None
    else str(failure) if isinstance(failure,ValueError) else type(failure).__name__+'; no retry sent')
 report.update(totals.snapshot())
 return profile,report
