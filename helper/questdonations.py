"""Bounded donations to existing Guild requests for active gear-donation tasks."""
import re
import objectives,objective_resources,traincraft,job_control
from protocol import decode,first,text,field,account_snapshot,ALLOWED_METHODS,RpcError
from free_rewards import seconds
from operation_log import emit
from rewards import RewardTotals
from quest_donation_diagnostics import failure_details

class DonationQuestError(RuntimeError):
 def __init__(self,diagnostic):
  self.diagnostic=diagnostic
  super().__init__('Surplus-gear donation planning failed during '+diagnostic['requestPhase']+'; no Guild donation request sent; stopped without retrying')

def failure_row(session,failure,phase,mutation_possible=False,**facts):
 context=failure_details(failure,phase,mutation_possible)
 token=job_control.current()
 context.update(runId=token.get('id') if token else None,**facts)
 session._last_quest_donation_failure=context
 return dict(activity='Surplus-gear donation quests',status='unverified',diagnostic=context)

ALLOWED_METHODS.update({('GuildRpc','GetExchangeDonationRequests'),('GuildRpc','DonateToExchangeDonationRequest')})
DONATE=re.compile(r'Donate \d+ Gear to (?:a Guild member|Guild Members)\.?',re.I)

def plans(initial,profile):
 if not initial.get(21):return []
 rows=[]
 for parent in objectives.overview(initial,profile['serverTime']):
  if any(parent.get(k) for k in ('claimed','ready','passGated','claimBlocked','shardRequirements')):continue
  for task in parent.get('tasks') or [parent]:
   if task.get('claimed') or task.get('target',0)<=task.get('current',0) or not DONATE.fullmatch(task.get('description','')):continue
   rows.append(dict(parentId=parent['id'],id=task['id'],activity=task['description'],current=task.get('current',0),target=task['target']))
 return sorted(rows,key=lambda r:(r['target']-r['current'],r['id']))

def options(initial,profile,status,remaining,reserved):
 owned=traincraft.counts(decode(first(initial,5,b'')),10);player=text(initial,1);rows=[]
 for raw in status.get(1,[]):
  request=decode(raw);id=text(request,1);recipient=text(request,2);item=decode(first(request,4,b''));gear=text(item,1)
  if not id or not player or not recipient or recipient==player or first(item,2)!=11 or not gear or seconds(first(request,3))<=profile['serverTime']:continue
  requested=first(request,6);received=first(request,5);donated=first(request,7);maximum=first(request,8);available=first(request,9)
  quantity=min(remaining,requested-received,maximum-donated,available,max(0,owned.get(gear,0)-reserved.get(gear,0)))
  if quantity<=0:continue
  rows.append(dict(requestId=id,gear=gear,name=objectives.item_name('equipment',gear),quantity=quantity,donated=donated,expiresAt=seconds(first(request,3))))
 return sorted(rows,key=lambda r:(-r['quantity'],r['expiresAt'],r['requestId']))

def task_counter(initial,profile,row):
 parent=next((q for q in objectives.overview(initial,profile['serverTime']) if q['id']==row['parentId']),{})
 task=next((t for t in parent.get('tasks',[]) if t['id']==row['id']),{}) if parent.get('tasks') else parent
 return task,parent

def run(session,payload,progress):
 if set(payload)-{'maxDonations','inspectOnly'}:raise ValueError('Unknown donation quest option')
 maximum=payload.get('maxDonations',10);inspect=payload.get('inspectOnly',False)
 if type(maximum)!=int or not 1<=maximum<=50 or type(inspect)!=bool:raise ValueError('Choose valid donation quest options')
 try:profile=account_snapshot(session)
 except Exception as failure:
  row=failure_row(session,failure,'planning-account-refresh',False,donationRequestSubmitted=False)
  raise DonationQuestError(row['diagnostic']) from None
 results=[];donated=0;requests=0;error=None;totals=RewardTotals();status={};spent={}
 if not plans(session._initial,profile):return profile,dict(results=[],donated=0,requests=0,error=None,running=False,readOnly=inspect)
 paused=getattr(session,'_quest_donations_paused',set());session._quest_donations_paused=paused
 if not any((r['id'],r['current']) not in paused for r in plans(session._initial,profile)):
  return profile,dict(results=[dict(status='blocked',reason='A previous donation for this saved quest state was unconfirmed; no replay attempted')],donated=0,requests=0,error=None,running=False,readOnly=inspect)
 guild=decode(first(session._initial,40,b''));guild_profile=decode(first(guild,1,b''))
 if not text(guild_profile,1):return profile,dict(results=[dict(status='blocked',reason='An existing Guild membership is required for gear donations')],donated=0,requests=0,error=None,running=False,readOnly=inspect)
 request_phase='donation-request-list'
 try:
  status=decode(first(session.rpc('GuildRpc','GetExchangeDonationRequests',b''),1,b''))
  if first(status,5,b''):
   totals.receive({1:[first(status,5)]});request_phase='request-list-account-refresh';profile=account_snapshot(session)
 except Exception as failure:
  row=failure_row(session,failure,request_phase,False,donationRequestSubmitted=False)
  row.update(status='blocked',reason='Guild donation request inspection failed; no donation submitted')
  unavailable=isinstance(failure,RpcError) and failure.code not in (4,5)
  return profile,dict(results=[row],donated=0,requests=0,error=None if unavailable else 'Surplus-gear donation request inspection could not be confirmed; stopped without retrying',running=False,readOnly=inspect)
 attempted=getattr(session,'_quest_donation_attempts',set());session._quest_donation_attempts=attempted
 for _ in range(maximum):
  job_control.checkpoint();pending=[r for r in plans(session._initial,profile) if (r['id'],r['current']) not in paused]
  if not pending:break
  row=pending[0];reserved=objective_resources.needs(session._initial,profile,'',include_quests=True)
  eligible=[o for o in options(session._initial,profile,status,row['target']-row['current'],reserved) if (o['requestId'],o['donated']) not in attempted]
  if inspect:
   results.append(dict(activity=row['activity'],questId=row['id'],status='inspected',current=row['current'],target=row['target'],requestCount=len(status.get(1,[])),eligible=eligible,reason=None if eligible else 'No active other-member request fits native caps and surplus owned gear after quest reservations'));break
  if not eligible:
   results.append(dict(activity=row['activity'],questId=row['id'],status='blocked',reason='No active other-member request fits the remaining quest count, native donation cap and surplus owned gear after quest reservations'));break
  choice=eligible[0];attempted.add((choice['requestId'],choice['donated']));before_items=traincraft.counts(decode(first(session._initial,5,b'')),10);before_wallet={c['type']:c['quantity'] for c in profile.get('currencies',[])}
  emit('Guild donation quest: '+row['activity']+' · '+choice['name']+' × '+str(choice['quantity']))
  paused.add((row['id'],row['current']))
  request_phase='donation-submit';submitted=True;receipt_confirmed=False
  try:
   response=session.rpc('GuildRpc','DonateToExchangeDonationRequest',field(1,choice['requestId'])+field(2,choice['quantity']));requests+=1;receipt_confirmed=True
   status=decode(first(response,1,b''));delta=first(status,5,b'')
   if delta:totals.receive({1:[delta]})
   request_phase='donation-verification-refresh';profile=account_snapshot(session)
  except job_control.JobCancelled:raise
  except Exception as failure:
   results.append(failure_row(session,failure,request_phase,True,donationRequestSubmitted=submitted,donationReceiptConfirmed=receipt_confirmed,questId=row['id'],requestId=choice['requestId'],gear=choice['gear'],quantity=choice['quantity'],beforeGear=before_items.get(choice['gear'],0),beforeCounter=row['current'],beforeWallet=before_wallet))
   error='Guild donation could not be confirmed during '+request_phase+'; stopped without retrying';break
  after_items=traincraft.counts(decode(first(session._initial,5,b'')),10);task,parent=task_counter(session._initial,profile,row)
  exact=all(before_items.get(id,0)-after_items.get(id,0)==(choice['quantity'] if id==choice['gear'] else 0) for id in set(before_items)|set(after_items))
  after_wallet={c['type']:c['quantity'] for c in profile.get('currencies',[])}
  for kind,quantity in before_wallet.items():
   debit=max(0,quantity-after_wallet.get(kind,0))
   if debit:spent[kind]=spent.get(kind,0)+debit
  no_currency_debit=not spent
  advanced=bool(parent.get('claimed')) or task.get('current',0)>=min(row['target'],row['current']+choice['quantity'])
  if not exact or not no_currency_debit or not advanced:
   error='Guild donation inventory, currency or saved quest counter did not match; stopped without retrying'
  else:
   donated+=choice['quantity'];paused.discard((row['id'],row['current']))
  results.append(dict(activity=row['activity'],questId=row['id'],status='unverified' if error else 'progress verified',before=row['current'],current=task.get('current'),target=row['target'],gear=choice['gear'],quantity=choice['quantity']))
  progress(dict(results=list(results),donated=donated,requests=requests,running=True,**totals.snapshot()))
  if error:break
 return profile,dict(results=results,donated=donated,requests=requests,error=error,running=False,readOnly=inspect,spent=spent,creditsSpent=spent.get(1,0),crystalsSpent=spent.get(2,0),**totals.snapshot())
