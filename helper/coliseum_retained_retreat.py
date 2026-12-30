"""Explicit, once-only cancellation of an exact archived Coliseum entry.

Never replay a score or quest result, enter a battle, or infer an outcome.
A native retreat acknowledgement and independent stable reads are required.
"""
import base64
from copy import deepcopy
from hashlib import sha256
import json
import re

import coliseum_journal as journals
import coliseum_roster as roster
from battles import retreat_payload
from protocol import account_snapshot,decode,field,first,text
from runtime_config import data_directory


def require(value, reason):
 if not value:raise ValueError(reason)


def fresh(session):
 session._account_read_cache=None;session._account_enriched_cache=None
 return account_snapshot(session)


def snapshot(session,profile,rows):
 initial=session._initial;current=roster.status(initial,profile['serverTime'])
 require(current.get('bossStatusKnown') is True and current.get('counterKnown') is True
         and current.get('reason') in (None,'All free Coliseum attempts are used')
         and current.get('bestScore',0)>0,'No explicit native Coliseum context for recovery')
 identity=dict(playerHash=sha256(text(initial,1).encode()).hexdigest(),
               **{k:current[k] for k in ('eraId','boss','dayIndex','closesAt')})
 require(rows and len({r['runId'] for r in rows.values()})==1
         and all(all(r[k]==v for k,v in identity.items()) and r['tier']<=current['tier']
                 and journals._valid_hash(r.get('fingerprint')) and journals._valid_hash(r.get('receiptHash'))
                 and 'responseCode' not in r for r in rows.values()),
         'Retained entries do not belong to one verifiable current batch')
 usage={}
 for tier in sorted({r['tier'] for r in rows.values()}):
  mission=roster.MISSIONS.get('ERA:COLISEUM:'+current['boss']+':4:DIFF%02d'%tier)
  require(mission is not None and not mission['cost'] and not mission['conditionalCost'], 'Retained mission is not verified as free')
  cap=roster.attempts(initial,mission,profile['serverTime'])
  require(cap.get('counterKnown') is True and cap.get('used',0)>=sum(r['tier']==tier for r in rows.values()),
          'Native attempt counters do not cover the retained batch')
  usage[tier]={k:cap.get(k) for k in ('used','maximum','resetAt')}
 crystals=next((r['quantity'] for r in profile['currencies'] if r['type']==2),None)
 require(type(crystals) is int and crystals>=0,'A confirmed crystal balance is required')
 return dict(identity=identity,usage=usage,tier=current['tier'],best=current['bestScore'],crystals=crystals)


def archive(row):
 path=data_directory()/'coliseum-combat-inputs'/(row['receiptHash']+'.json')
 record=json.loads(path.read_text(encoding='utf-8'))
 require(record.get('schema')==1 and record.get('kind')=='coliseum-combat-inputs','Unknown retained battle archive')
 mission=record['mission'];key='ERA:COLISEUM:'+row['boss']+':4:DIFF%02d'%row['tier']
 require(mission==roster.MISSIONS.get(key),'Retained mission differs from its native definition')
 data=base64.b64decode(record['battleData'],validate=True);squad=base64.b64decode(record['squad'],validate=True)
 identifier=b''.join(field(i+1,mission[k]) for i,k in enumerate(('campaign','map','node','difficulty','mission')))
 request=field(1,identifier)+field(4,squad)+field(7,11)
 require(sha256(data).hexdigest()==row['receiptHash'] and sha256(request).hexdigest()==row['requestHash']
         and sha256(request+b'proper-coliseum-combat-v1').hexdigest()==row['fingerprint'],
         'Retained receipt or original request does not match the durable journal')
 require(type(record.get('serverTime')) in (int,float) and 0<record['serverTime']<row['closesAt']
         and decode(data).get(4),'Retained native encounter is unavailable')
 payload=retreat_payload(data,11)
 require(set(decode(payload))=={2,3,7,13} and first(decode(payload),3)==3,
         'Recovery must be a score-free native retreat')
 return payload


def run(session,payload,progress):
 require(set(payload)=={'attemptId'} and re.fullmatch('[a-f0-9]{32}',payload.get('attemptId','')),
         'Choose the exact retained Coliseum attempt')
 require(getattr(session,'_smart_snapshot',None) is None,'Recovery requires independent account reads')
 profile=fresh(session);report=dict(results=[],error=None,running=False,battles=0,crystalsSpent=0,retreatsSent=0)
 journal=journals.for_session(session);all_rows=journal._read()
 rows={k:r for k,r in all_rows.items() if r['state'] in journals._PENDING};token=payload['attemptId']
 try:
  require(token in rows,'The selected retained entry is no longer pending')
  row=rows[token]
  require(row['state']=='finishing' and not row.get('finishAcknowledged') and not row.get('recoveryAttempted'),
          'This entry is not eligible for a once-only retained retreat')
  require(all(k==token or r['state'] in ('acknowledged','uncertain') and r.get('finishAcknowledged') is True
              for k,r in rows.items()),'Another unacknowledged attempt prevents recovery')
  before=snapshot(session,profile,rows);request=archive(row)
  profile=fresh(session)
  require(snapshot(session,profile,rows)==before and journal._read()==all_rows,
          'Account or retained history changed before recovery')
  # Durable dispatch flag precedes transport. Lost/rejected replies never retry.
  journal.update(token,'finishing',recoveryAttempted=True)
  report['retreatsSent']=1
  session.rpc('BattleRpc','BattleFinish',request)
  journal.update(token,'finished',finishAcknowledged=True,recoveryClosed=True)
  expected=journal._read()
  profile=fresh(session)
  require(snapshot(session,profile,rows)==before,'Native state changed unexpectedly after retreat')
  profile=fresh(session)
  require(snapshot(session,profile,rows)==before,'Independent final account read disagrees')
  with journals._lock:
   require(journal._read()==expected,'Retained history changed during final verification')
   for key in rows:
    expected[key].update(state='finished' if key==token else 'verified',savedAccountConfirmed=True,bestScore=before['best'])
   journal._write(expected)
  report.update(savedAccountConfirmed=True,acknowledgedResultsRecovered=len(rows)-1,
                characterQuestProgressVerified=False)
  report['results'].append(dict(activity='Retained Coliseum entry',status='native retreat verified',
      originalOutcome='unknown',scoreSubmitted=False,questCriteriaSubmitted=False,newBattlesStarted=0))
 except Exception as failure:
  report.update(error='Retained Coliseum recovery stopped: '+str(failure),reconciliationNeeded=True)
 return profile,report
