"""Repeat admitted battles using server task counters as completion evidence.

The executor plays one battle per call. It must enforce the supplied crystal
allowance before each purchase and return after the game saves the result.
Its receipt must include gross crystalsSpent, even when the battle also grants
crystals. A net currency delta cannot establish gross budget consumption.
This controller does not require a desktop client. No executor is attached by
this module; native full-battle admission remains an independent requirement.
This module never submits a BattleFinish payload or invents objective counters.
"""
from protocol import account_snapshot
from objectives import overview,run as claim_objectives
from farming import balance
import energy_refills

QUESTS=('ANNIVERSARY_QUEST_5B_1','ANNIVERSARY_QUEST_4B_1','ANNIVERSARY_QUEST_4F_1')

def run(session,executor,crystal_limit,maximum,progress,quest_id=None):
 if type(crystal_limit)!=int or crystal_limit<0:raise ValueError('Invalid battle crystal limit')
 if type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose 1–100 battles')
 if quest_id is not None and quest_id not in QUESTS:raise ValueError('Unknown battle quest')
 profile=account_snapshot(session);account=profile.get('allyCode');spent=0;results=[];error=None;battles=0;spending_verified=True
 def objectives():
  rows={}
  for q in overview(session._initial,profile['serverTime'],include_daily=True):
   rows[q['id']]=q
   for task in q.get('tasks',[]):
    if task.get('id') and task.get('target',0)>0:
     rows[task['id']]=dict(q,id=task['id'],parentId=q['id'],description=task.get('description') or q['description'],current=task['current'],target=task['target'],claimed=q['claimed'],taskClaimed=task.get('claimed',False))
  return rows
 def report(current):
  progress(dict(current=current,results=list(results),crystalsSpent=spent,crystalLimit=crystal_limit,running=True))
 for identifier in ((quest_id,) if quest_id else QUESTS):
  while True:
   quest=objectives().get(identifier)
   if quest is None:
    results.append(dict(questId=identifier,status='not active',reason='This combat task is absent from the current server quest snapshot'))
    break
   if quest.get('passGated'):
    break
   if quest['claimed']:break
   if quest.get('claimBlocked'):
    results.append(dict(questId=identifier,activity=quest['description'],status='blocked',reason=quest['claimBlocked']))
    break
   before=balance(profile,2)
   if quest['current']>=quest['target']>0:
    report('Claim '+quest['description'])
    try:
     profile,receipt=claim_objectives(session,{},lambda value:None,enrich_result=False)
     if receipt.get('error'):raise RuntimeError(receipt['error'])
     profile=account_snapshot(session)
     claimed=objectives().get(identifier)
     if profile.get('allyCode')!=account:raise RuntimeError('Battle account changed')
     if balance(profile,2)<before:raise RuntimeError('Reward claim unexpectedly spent crystals')
     if not claimed or not claimed['claimed']:raise RuntimeError('Quest reward claim could not be confirmed')
     results.append(dict(questId=identifier,activity=quest['description'],status='claimed',current=claimed['current'],target=claimed['target']))
    except Exception as failure:error=str(failure) if isinstance(failure,RuntimeError) else 'Quest reward claim could not be confirmed'
    break
   if battles>=maximum:
    results.append(dict(questId=identifier,activity=quest['description'],status='battle limit reached',current=quest['current'],target=quest['target']))
    break
   report(f"{quest['description']} · {quest['current']}/{quest['target']}")
   if energy_refills.current() is not None:
    profile,funding=energy_refills.quest_energy(session,profile,identifier,max(0,crystal_limit-spent));spent+=funding['spent']
    if funding['error']:error=funding['error'];break
    if funding['reason']:
     results.append(dict(questId=identifier,activity=quest['description'],status='blocked',reason=funding['reason']));break
    before=balance(profile,2)
   failure=None;receipt=None
   try:
    # The capped native preflight owns energy purchases when policy is set.
    # An external executor gets no independent crystal allowance to bypass it.
    receipt=executor.play_battle(quest_id=identifier,crystal_limit=0 if energy_refills.current() is not None else max(0,crystal_limit-spent))
   except Exception as caught:
    failure=str(caught) if isinstance(caught,RuntimeError) else 'Battle outcome could not be confirmed'
   battles+=1
   # A failed desktop action may still have spent energy or crystals. Always
   # reconcile the account before any further action, including error handling.
   try:profile=account_snapshot(session)
   except Exception:
    spending_verified=False
    error='Battle account refresh failed; spending and progress are unverified'
    break
   observed_debit=max(0,before-balance(profile,2))
   gross=receipt.get('crystalsSpent') if isinstance(receipt,dict) else None
   if type(gross)!=int or gross<observed_debit or gross<0:
    spent+=observed_debit;spending_verified=False
    if not failure:failure='Battle gross-spending receipt could not be confirmed; stopped without retrying'
   else:spent+=gross
   after=objectives().get(identifier)
   if profile.get('allyCode')!=account:error='Battle account changed'
   elif spent>crystal_limit:error='Battle spending exceeded the remaining crystal limit'
   elif failure:error=failure
   elif not after:error='Battle objective disappeared before completion was verified'
   elif after['current']<=quest['current']:error='Battle produced no saved quest progress'
   elif after['target']!=quest['target']:error='Battle objective target changed'
   results.append(dict(questId=identifier,activity=quest['description'],status='unverified' if error else 'progress verified',before=quest['current'],current=after['current'] if after else None,target=quest['target'],reason=error))
   report(quest['description'])
   if error:break
  if error:break
 return profile,dict(results=results,crystalsSpent=spent,spendingVerified=spending_verified,crystalLimit=crystal_limit,battles=battles,running=False,error=error)
