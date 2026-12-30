"""Bounded Grand Arena quest attacks using the existing client-result path.

This is not a turn simulator. Only refreshed server quest counters establish
progress; neither a requested outcome nor an accepted receipt is completion.
"""
import re,time,hashlib,importlib
from protocol import decode,first,text,field,account_snapshot,RpcError,native_session
from operation_log import emit
from events import UNITS as ROSTER_UNITS
import gac_unique_buff_providers as rare_buffs
importlib.reload(rare_buffs)
import gac_buff_criteria as buff_criteria
importlib.reload(buff_criteria)
import gac_buff_counter_tags as buff_tags
importlib.reload(buff_tags)
import gac_frozen_abilities as frozen_abilities
importlib.reload(frozen_abilities)
import gac_effect_criteria as effect_criteria
importlib.reload(effect_criteria)
import gac_result_payload
importlib.reload(gac_result_payload)

SCALAR_EFFECT_KINDS={
 'turn_meter_removal':'turn-meter-removal',
 'critical_hits':'critical-hits',
 'critical_streak':'critical-streak',
 'out_of_turn':'out-of-turn',
 'evasion':'evasion',
 'multi_kill_turn':'multi-kill-turn',
}

def related_reward(row):
 return row.get('id')=='Achievement_Prestigious_TacticalGenius' or 'grand arena' in (row.get('description','')+' '+row.get('name','')).lower()

def requirement(description,owned):
 import questcombat as qc
 from gac_quest_requirements import offense_win_requirement,native_effect_requirement
 row=offense_win_requirement(description,owned,qc.resolve_unit)
 if row:
  row['supported']=bool(row['unitDefinition']);return row
 row=native_effect_requirement(description)
 if row:return row
 if re.fullmatch(r'Gain Protection Up [\d,]+ times in (?:the )?Grand Arena\.?',description,re.I):
  return dict(mode='grand-arena',outcome='win',effect='featcounter_shield_buff',supported=True)
 if re.fullmatch(r'Gain Retribution [\d,]+ times in (?:the )?Grand Arena\.?',description,re.I):
  return dict(mode='grand-arena',outcome='win',effect='featcounter_retribution',supported=True)
 if re.fullmatch(r'Gain Unique buffs [\d,]+ times in (?:the )?Grand Arena\.?',description,re.I):
  return dict(mode='grand-arena',outcome='win',uniqueBuffs=True,supported=True)
 for expression,tag in ((r'Inflict [\d,]+ debuffs','countable_debuff'),(r'Gain [\d,]+ bonus moves or assists','bonus_move'),(r'Stun enemies [\d,]+ times','paralysis_debuff'),(r'Dispel allies [\d,]+ times','dispel_ally'),(r'Daze enemies [\d,]+ times','daze_debuff')):
  if re.fullmatch(expression+r' in (?:the )?Grand Arena\.?',description,re.I):return dict(mode='grand-arena',outcome='win',nativeEffect=tag,supported=True)
 return None

def pending(session,profile,quest_id=None):
 import questcombat as qc
 owned={u['definition'] for u in profile.get('roster',[])}
 return [dict(row,gacRequirement=req) for row in qc.conditions(session._initial,profile)
         if (quest_id is None or row['id']==quest_id) and (req:=requirement(row['description'],owned)) and req['supported']]

def eligible_roster(match,excluded=()):
 import questcombat as qc
 used=set(match.get('usedUnitIds',[]))|set(excluded);result=[]
 for row in match.get('frozenRoster',[]):
  base=row['definition'].split(':')[0]
  if row['id'] in used or ROSTER_UNITS.get(base,{}).get('type')!=1:continue
  result.append(dict(row,base=base))
 return sorted(result,key=lambda row:(-row.get('level',0),-row.get('gear',0),row['id']))

def select_squad(match,rows,excluded=()):
 import grand_arena as ga,questcombat as qc
 if not match.get('defenses'):return None,'Current native friendly defense state is unavailable'
 identities=[r['id'] for r in match.get('frozenRoster',[])]
 if len(identities)!=len(set(identities)):return None,'Locked tournament roster contains duplicate unit identities'
 config=ga.DATA['maps'].get(match['mapId'],{}).get('configId')
 size={'3v3':3,'5v5':5}.get(config)
 if size is None:return None,'Native tournament squad-size configuration is unavailable'
 pool=eligible_roster(match,excluded);by_base={row['base']:row for row in pool};selected=[];targets=[]
 for row in rows:
  req=row['gacRequirement'];base=req.get('unitDefinition');selected_provider=None;native_proof=None
  if req.get('nativeEffect'):
   chosen,native_proof=effect_criteria.choose(pool,selected,req['nativeEffect'],qc.DATA['abilities'],qc.DATA['units'])
   if chosen:base=chosen['base']
   elif req['nativeEffect'] in SCALAR_EFFECT_KINDS and pool:
    # Turn-meter removal is represented by the admitted scalar criterion;
    # choose a valid locked-roster attacker even when no provider catalogue is
    # needed for the scalar itself.
    base=pool[0]['base']
   else:continue
  elif req.get('scoreOnly'):
   if not pool:continue
   base=pool[0]['base']
  elif req.get('participation'):
   if not pool:continue
   base=min(pool,key=lambda u:(u.get('level',0),u.get('gear',0),u['id']))['base']
  elif req.get('uniqueBuffs'):
   selected_provider=next((p for p in rare_buffs.PROVIDERS if p['unit'] in by_base and (admitted:=frozen_abilities.admitted(p,by_base[p['unit']])) and rare_buffs.eligible(p,admitted)),None)
   if not selected_provider:continue
   base=selected_provider['unit']
  elif req.get('effect'):
   providers=qc.EFFECT_ABILITIES.get(req['effect'],[])
   skills={a['ability']:a.get('skill') for values in qc.DATA['abilities'].values() for a in values}
   candidates=[dict(p,skill=skills.get(p['ability'])) for p in providers if p['unit'] in by_base and p.get('kind') in ('basic','special')]
   candidates=[p for p in candidates if (admitted:=frozen_abilities.admitted(p,by_base[p['unit']])) and buff_tags.resolve(req['effect'],p['ability'],admitted)]
   proven=[(p,buff_criteria.proof(p,frozen_abilities.admitted(p,by_base[p['unit']]),req['effect'],qc.DATA['units'].get(p['unit'],{}).get('categories',[]))) for p in candidates]
   owner,native_proof=next(((p,proof) for p,proof in proven if proof),(None,None))
   if owner is None:owner=next(iter(candidates),None)
   if not owner:continue
   if native_proof is None:
    native_proof=dict(buff_tags.resolve(req['effect'],owner['ability'],frozen_abilities.admitted(owner,by_base[owner['unit']])),criteriaRevision='native-full-effect-tags-v1',qualification='Client-reported conditional buff execution; native tags proven, cast conditions not simulated')
   base=owner['unit']
  unit=by_base.get(base)
  if not unit:continue
  needed=[unit]
  if req.get('nativeEffect')=='revive':
   ally=by_base.get((native_proof or {}).get('reviveTargetUnit'))
   if ally is None or ally['id']==unit['id']:continue
   needed.append(ally)
  additions=[candidate for candidate in needed if candidate not in selected]
  if len(selected)+len(additions)>size:continue
  selected.extend(additions)
  if selected_provider:
   admitted=frozen_abilities.admitted(selected_provider,unit);tier=admitted['abilityCatalogueTier'];tags=rare_buffs.tags_for(selected_provider,tier)
   provider=dict(unit=base,ability=selected_provider['ability'],skill=selected_provider['skill'],nativeTier=admitted['nativeRecordedSkillTier'],abilityCatalogueTier=tier,tierSource=admitted['abilityTierSource'],tags=list(tags),sourceVersion=rare_buffs.PROVENANCE['version'],criteriaRevision='native-full-effect-tags-v1')
   row=dict(row,gacRequirement=dict(req,effectTags=list(tags)),gacProvider=provider)
  elif native_proof:
   if req.get('effect'):
    admitted=frozen_abilities.admitted(native_proof,unit);actual=buff_tags.resolve(req['effect'],native_proof['ability'],admitted)
    native_proof.update(tags=list(actual['tags']),sourceVersion=buff_tags.PROVENANCE['version'],nativeTier=admitted['nativeRecordedSkillTier'],abilityCatalogueTier=admitted['abilityCatalogueTier'],tierSource=admitted['abilityTierSource'])
   row=dict(row,gacRequirement=dict(req,effectTags=native_proof['tags']),gacProvider=native_proof)
  targets.append(row)
 if not targets:return None,'Required quest characters or a native mapped effect ability owner are not available in the locked, unused tournament roster'
 reserved={unit['id'] for unit in pool if unit not in selected and any(p['unit']==unit['base'] and frozen_abilities.admitted(p,unit) for p in rare_buffs.PROVIDERS)} if any(r['gacRequirement'].get('uniqueBuffs') for r in targets) else set()
 if not any(r['gacRequirement'].get('participation') for r in targets):selected+= [unit for unit in pool if unit not in selected and unit['id'] not in reserved][:size-len(selected)]
 squad=b''.join(field(1,field(1,u['id'])+field(2,u['definition'])+field(3,i)+field(12,2 if i==0 else 1)) for i,u in enumerate(selected))+field(4,55)
 return dict(squad=squad,units=selected,targets=targets,maxSize=size),None

def character_target(target):
 import questcombat as qc
 cells=decode(target.get('squad') or b'').get(1,[])
 return bool(cells) and all(ROSTER_UNITS.get(text(decode(cell),2).split(':')[0],{}).get('type')==1 for cell in cells)

def criteria_route(row):
 req=row['gacRequirement'];provider=row.get('gacProvider',{})
 if not provider:return 'legacy-single-tag-v1'
 family=next((tag for tag in ('special_buff','countable_special_buff') if tag in req.get('effectTags',[])),'unknown') if req.get('uniqueBuffs') else req.get('nativeEffect',req.get('effect','squad-win'))
 # A special variant can have a different actual server predicate. Fingerprint
 # the native reported tag set, never the unit ID or merely its percentage.
 tags=[tag for tag in req.get('effectTags',[]) if not re.search(r'\d+pct',tag)]
 fingerprint=hashlib.sha256('\n'.join(sorted(tags)).encode()).hexdigest()[:12]
 return provider['criteriaRevision']+':'+family+':'+fingerprint

def criteria(targets,squad,max_size=5):
 import questcombat as qc
 ordinary=[]
 for row in targets:
  req=row['gacRequirement']
  tags=req.get('effectTags') or [req.get('effect')]
  for tag in tags:
   kind=SCALAR_EFFECT_KINDS.get(req.get('nativeEffect'),'effect-attempt') if req.get('nativeEffect') else 'buff-gain' if tag else 'squad-win'
   ordinary.append(dict(row,kind=kind,tag=tag,category=None))
 counters={};scalars={}
 for row in ordinary:
  if row['gacRequirement'].get('nativeEffect')=='bonus_move':scalars[21]=max(scalars.get(21,0),min(row['remaining'],20))
  for number,values in decode(qc.stats(row,squad)).items():
   for value in values:
    if isinstance(value,int):scalars[number]=max(scalars.get(number,0),value)
    else:
     item=decode(value);key=(number,text(item,1));count=first(item,2)
     # This remains the authorized client-reported policy, not simulated
     # casts. The old shared ten-count cap must not strand an 18/20 goal.
     if number==3 and row.get('gacProvider'):count=min(row['remaining'],100 if row['gacRequirement'].get('nativeEffect')=='countable_debuff' else 20)
     counters[key]=max(counters.get(key,0),count)
 scalars[10]=max_size
 return b''.join(field(n,field(1,tag)+field(2,count)) for (n,tag),count in sorted(counters.items()))+b''.join(field(n,count) for n,count in sorted(scalars.items()))

def fresh_account_snapshot(session):
 # The owning read cache may otherwise reuse a pre-battle planning snapshot.
 # Only invalidate read projections; do not inject manual commands here.
 session._account_read_cache=None;session._account_enriched_cache=None
 return account_snapshot(session)

def saved_progress(session,row):
 state=next((decode(raw) for raw in session._initial.get(21,[]) if text(decode(raw),1)==row['id']),None)
 if state is None:return None
 return dict(current=first(state,2),target=first(state,3),claimed=bool(first(state,4)))

def reconcile_smart_attacks(session,initial):
 """Use Smart's existing final full snapshot, never an extra mid-run read."""
 import grand_arena as ga
 pending=getattr(session,'_gac_pending_final_quests',[]);ready=set()
 states={text(decode(raw),1):decode(raw) for raw in initial.get(21,[])}
 for journal,key,attempt_id,before,rows,context in pending:
  account=text(initial,1)
  matches=ga.overview({4:initial.get(56,[])},account,getattr(session,'server_time',0)) if account==context['accountId'] else []
  valid=any(journal.key(account,m)==key and m['mapId']==context['mapId'] and m['opponentId']==context['opponentId'] for m in matches)
  if not valid:
   for row in rows:row.update(status='unverified',reason='Final account/event/match identity did not match the admitted attack; uncertainty retained')
   raise RuntimeError('Grand Arena final account/event/match identity changed; no attempt was reconciled')
  if context.get('participation') or context.get('scoreOnly'):
   updated=next(m for m in matches if journal.key(account,m)==key)
   from gac_attack_status import compare,identity
   proof=compare(dict(identity=identity(account,context['beforeMatch']),match=context['beforeMatch'],quests={}),dict(identity=identity(account,updated),match=updated,quests={}))
   confirmed=bool(proof['evidence']);scored=any(e['kind'] in ('player-score','defeated-squads') for e in proof['evidence'])
   for row in rows:row.update(status=('score verified' if scored else 'attack verified; no score') if context.get('scoreOnly') and confirmed else 'participation verified' if confirmed else 'unverified',pendingFinalSnapshot=False,battleProof=proof['evidence'],scoreBefore=context['beforeMatch'].get('score'),scoreAfter=updated.get('score'))
   if not confirmed:raise RuntimeError('Grand Arena result lacks changed final native battle proof; uncertainty retained')
   journal.update(key,attempt_id,'verified',nativeOutcome=(proof.get('outcome') or 'score-progress') if context.get('scoreOnly') else 'retreat',reportedOutcome='victory' if context.get('scoreOnly') else 'retreat',nativeOutcomeProof=proof['evidence']);continue
  advanced=False;proof={}
  updated=next(m for m in matches if journal.key(account,m)==key)
  battle_proof=[]
  if context.get('beforeMatch'):
   from gac_attack_status import compare,identity
   battle_proof=compare(dict(identity=identity(account,context['beforeMatch']),match=context['beforeMatch'],quests={}),dict(identity=identity(account,updated),match=updated,quests={}))['evidence']
  for row in rows:
   state=states.get(row['questId']);after=dict(current=first(state,2),target=first(state,3),claimed=bool(first(state,4))) if state is not None else None
   prior=before[row['questId']];verified=bool(prior and after and (after['current']>prior['current'] or after['claimed'] and not prior['claimed']))
   advanced|=verified;proof[row['questId']]=dict(before=prior,after=after)
   if verified and after and not after['claimed'] and after['target']>0 and after['current']>=after['target']:ready.add(row['questId'])
   row.update(status='progress verified' if verified else 'no quest progress',current=after['current'] if after else row['before'],claimed=bool(after and after['claimed']),savedAfter=after,pendingFinalSnapshot=False,battleProof=battle_proof,scoreBefore=context.get('beforeMatch',{}).get('score'),scoreAfter=updated.get('score'))
  journal.update(key,attempt_id,'verified' if advanced else 'no-progress',questState=proof,pendingFinalSnapshot=False,nativeOutcomeProof=battle_proof)
 session._gac_pending_final_quests=[];session._gac_final_ready_quests=ready

def claim_after_final_snapshot(session,local,profile):
 """Claim only just-verified ready GAC quests, using actual grant receipts.

 Readiness/identity came from snapshot 2. Accepted native inventory grants
 confirm this claim; no third full account read or speculative reward occurs.
 """
 import copy,free_rewards,account_updates,smart_reset_periods
 from rewards import RewardTotals
 ids=getattr(session,'_gac_final_ready_quests',set());session._gac_final_ready_quests=set()
 if not ids:return profile
 planned=[a for a in free_rewards.plan(session._initial,profile['serverTime']) if a['key'] in {'objective:'+q for q in ids}]
 totals=RewardTotals();results=[];error=None
 def defer(actions):
  results.extend(dict(questId=a['key'].removeprefix('objective:'),status='deferred',reason='Daily reset reached; ready reward remains for the next safe pickup') for a in actions)
 if local.daily_reset_reached or local.period_rollover:
  defer(planned);planned=[]
 for index,action in enumerate(planned):
  received=False
  try:
   local.check_daily_boundary()
   receipt=session.rpc(action['service'],action['method'],action['payload']);received=True
   single=RewardTotals();single.receive(free_rewards.reward_inventory_reply(action['service'],action['method'],receipt))
   if not local.valid or not single.snapshot()['rewards']:raise RuntimeError('Native GAC claim grant could not be confirmed')
   summary=single.snapshot();previous_receipts=totals.receipts;totals.restore(summary);totals.receipts+=previous_receipts
   results.append(dict(questId=action['key'].removeprefix('objective:'),status='claimed',confirmation='ready in final account snapshot; native inventory grant receipt',rewards=summary['rewards']))
   emit(action['title']+': native reward grant confirmed','success')
  except smart_reset_periods.DailyResetReached:
   local.daily_reset_reached=True;defer(planned[index:]);break
  except Exception:
   error='Grand Arena reward claim could not be confirmed; stopped without retrying'
   results.append(dict(questId=action['key'].removeprefix('objective:'),status='unverified',receiptReceived=received,reason=error));break
 session._gac_final_reward_claims=dict(results=results,claimed=sum(r['status']=='claimed' for r in results),error=error,**totals.snapshot())
 if any(r['status']=='claimed' for r in results) and not error:
  # Local apply validated each accepted inventory/player/dynamic update. The
  # source remains explicit: this is snapshot 2 plus verified native grants.
  profile=copy.deepcopy(local.profile)
  profile.update(snapshotSource='final-account-and-accepted-gac-claims',pendingReconciliation=False,balanceRevision=profile['snapshotRevision'])
  local.profile=copy.deepcopy(profile);local.confirmed_initial=copy.deepcopy(session._initial);local.dirty=False
  session._account_read_cache=(account_updates.operation_scope(),time.monotonic(),copy.deepcopy(profile))
  account_updates.publish_projection(session,profile)
 return profile

def failed_in_run(session):
 import job_control
 token=job_control.current();key=token.get('id') if token else 'direct'
 if getattr(session,'_gac_failed_run_key',None)!=key:session._gac_failed_run_key=key;session._gac_failed_quests=set()
 return session._gac_failed_quests

def entry_data(response,match=None):
 """BattleData has a numeric seed, not a standalone battle ID.

 Require native encounter/squad data before constructing any outcome. Proto
 field defaults permit an omitted zero seed/index; a string seed is invalid.
 """
 raw=first(response,1,b'')
 if not isinstance(raw,bytes) or not raw:raise RuntimeError('Grand Arena entry returned no native battle data; no outcome submitted')
 data=decode(raw)
 if type(first(data,1)) is not int or type(first(data,10)) is not int:
  raise RuntimeError('Grand Arena entry returned invalid native battle seed/index; no outcome submitted')
 encounters=[decode(r) for r in data.get(4,[]) if isinstance(r,bytes)]
 if not encounters or not all(decode(first(r,1,b'')).get(1) for r in encounters):
  raise RuntimeError('Grand Arena entry returned no native encounter squad; no outcome submitted')
 # BattleEncounter.encounter_id is optional (ProtoMember3, DefaultValue null).
 # The native PvP response legitimately omits it. Preserve that absence;
 # The PvP result builder preserves the returned index and optional ID.
 if any(3 in r and (len(r[3])!=1 or not isinstance(first(r,3),bytes)) for r in encounters):
  raise RuntimeError('Grand Arena entry returned an invalid optional encounter ID; no outcome submitted')
 if match and response.get(7):
  returned=decode(first(response,7,b''))
  if first(returned,8)!=match['matchId'] or text(returned,1)!=match['mapId']:
   raise RuntimeError('Grand Arena entry returned a different native match; no outcome submitted')
 return raw

def attack_target(zone,target,match):
 return not attack_target_reasons(zone,target,match)

def attack_target_reasons(zone,target,match):
 """Exact admission failures; inspection never relaxes the native guards."""
 reasons=[]
 if zone.get('state') not in (2,3):reasons.append('zone-not-reachable')
 # This flag belongs to the opponent participant on an AWAY target. It
 # records their attack, not exhaustion of this available defense squad.
 if not zone.get('id'):reasons.append('missing-zone-id')
 if not target.get('id'):reasons.append('missing-squad-id')
 if target.get('status')!=1:reasons.append('squad-not-available')
 if target.get('lockName'):reasons.append('squad-lock-present')
 if target.get('playerId')!=match.get('opponentId'):reasons.append('squad-owner-mismatch')
 if not target.get('squad'):reasons.append('squad-cells-not-returned')
 elif not character_target(target):reasons.append('squad-not-confirmed-character')
 return reasons

def diagnostic(session,match,zone,target,plan,phase,attempt_id,request,started,failure=None):
 import hashlib,time,job_control
 from rpc_diagnostics import failure_context
 token=job_control.current()
 row=dict(accountId=text(session._initial,1),runId=token['id'] if token else None,
          attemptId=attempt_id,observedAt=time.time(),requestPhase=phase,
          request='BattleRpc.BattleStart' if phase=='BattleStart' else 'BattleRpc.BattleFinish' if phase=='BattleFinish' else 'TerritoryRpc.GetTerritoryMapStatuses' if phase=='map-refresh' else 'PlayerRpc.GetInitialData',
          battleEntryConfirmed=started,eventId=match['eventId'],matchId=match['matchId'],round=match.get('round'),mapId=match['mapId'],
          phaseCode=match['phaseCode'],endsAt=match['endsAt'],zoneId=zone['id'],targetId=target['id'],
          opponentId=match.get('opponentId'),questIds=[r['id'] for r in plan['targets']],unitBases=[u['base'] for u in plan['units']],
          unitIds=[u['id'] for u in plan['units']],requestSha256=hashlib.sha256(request).hexdigest(),
          requestFieldTypes={str(n):'varint' if isinstance(v[0],int) else 'length-delimited' for n,v in decode(request).items()},
          squadType=55,squadSize=len(plan['units']),lockedRosterCount=len(match['frozenRoster']),usedUnitCount=len(match['usedUnitIds']))
 if failure:
  row.update(failure_context(failure));row['failureType']=type(failure).__name__ if type(failure).__module__ in ('builtins','protocol','job_control') else 'RpcOrTransportFailure'
 return row

def run(session,profile,maximum=20,quest_id=None,progress=lambda value:None,participation=False,*,score_only=False,_fresh_status=None):
 import grand_arena as ga,questcombat as qc,job_control,gac_quest_journal as ledger
 import gac_fresh_status as fresh_status
 from rewards import RewardTotals
 if type(maximum) is not int or not 0<=maximum<=100:raise ValueError('Choose 0-100 Grand Arena quest battles')
 if maximum==0:return profile,dict(results=[],battles=0,error=None)
 # These are already terminal skips for this Session/run, not admission from
 # an old snapshot. Battle paths still require current native map evidence.
 failed=failed_in_run(session);token=job_control.current();key=token.get('id') if token else None
 if key and getattr(session,'_gac_quest_no_phase_run',None)==key:return profile,dict(results=[],battles=0,error=None)
 if failed and not participation and not score_only:
  previous=pending(session,profile,quest_id)
  if previous and all(row['id'] in failed for row in previous):return profile,dict(results=[],battles=0,error=None)
 if native_session(session):profile=fresh_account_snapshot(session)
 rows=([dict(id='@score',description='Grand Arena score attack',current=0,target=1,remaining=1,gacRequirement=dict(scoreOnly=True))] if score_only else [dict(id='@participation',description='Record first Grand Arena attack',current=0,gacRequirement=dict(participation=True))] if participation else pending(session,profile,quest_id))
 results=[];totals=RewardTotals();battles=0;error=None;admission_changed=False
 if not rows:return profile,dict(results=[],battles=0,error=None)
 rows=[row for row in rows if row['id'] not in failed]
 unavailable=[row for row in rows if row['gacRequirement'].get('unitDefinition') and not row['gacRequirement'].get('owned')]
 for row in unavailable:
  failed.add(row['id']);results.append(dict(activity=row['description'],questId=row['id'],status='waiting',reason=f"Requires an unlocked {row['gacRequirement']['unitName']}; no Grand Arena request sent"))
 rows=[row for row in rows if row not in unavailable]
 if not rows:return profile,dict(results=results,battles=0,error=None)
 borrowed,match=fresh_status._take(_fresh_status,session,profile)
 if borrowed is None:
  try:response=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,10))
  except RpcError as failure:
   if failure.code!=9:raise
   response={}
  match,_=ga._find_match(response,session,profile)
 if not match:
  if key:session._gac_quest_no_phase_run=key
  return profile,dict(results=results+[dict(activity=r['description'],questId=r['id'],status='waiting',reason='No joined Grand Arena attack phase is open') for r in rows],battles=0,error=None)
 if participation and match.get('hasAttacked') is not False:return profile,dict(results=[dict(activity='Grand Arena participation',status='already recorded' if match.get('hasAttacked') else 'waiting',reason='Current native participation recheck does not admit a first attack')],battles=0,error=None)
 journal=ledger.for_session(session);journal_key=journal.key(text(session._initial,1),match);run_id=key or 'direct'
 state=journal.state(journal_key);blocked=ledger.blocked(state,maximum,run_id,{})
 if blocked:return profile,dict(results=results+[dict(activity='Grand Arena quest attack',status='waiting',reason=blocked)],battles=0,error=blocked if any(r['state'] in ('starting','started','finishing','finished') for r in state['attempts']) else None)
 attempted=set();used=set(state['used']);limit=maximum-sum(r.get('runId')==run_id for r in state['attempts'])
 while battles<limit and rows:
  job_control.checkpoint()
  state=journal.state(journal_key)
  plan,reason=select_squad(match,rows,used)
  if not plan:
   failed.update(row['id'] for row in rows);results.extend(dict(activity=row['description'],questId=row['id'],status='waiting',reason=reason) for row in rows);break
  paused=[r for r in plan['targets'] if (r['id'],criteria_route(r)) in ledger.paused_routes(state)]
  if paused:
   paused_ids={r['id'] for r in paused};failed.update(paused_ids)
   results.extend(dict(activity=r['description'],questId=r['id'],status='waiting',reason='This exact quest criteria route previously advanced no saved counter; paused without repeating',criteriaRoute=criteria_route(r)) for r in paused)
   rows=[r for r in rows if r['id'] not in paused_ids];continue
  choices=[(zone,target) for zone in match['targets'] if zone['state'] in (2,3) for target in zone.get('remainingSquadRows',[]) if target['id'] not in attempted and attack_target(zone,target,match)]
  if not choices:failed.update(row['id'] for row in rows);results.extend(dict(activity=row['description'],questId=row['id'],status='waiting',reason='No available character defense target remains in this match') for row in rows);break
  zone,target=min(choices,key=lambda pair:pair[1].get('power',0));attempted.add(target['id'])
  emit(('Grand Arena first participation retreat' if participation else 'Grand Arena quest attack')+' · '+', '.join(u['base'] for u in plan['units'])+(' · native participation will be checked' if participation else ' · client-reported result; quest counters will be checked'))
  started=False;request_phase='BattleStart';request=ga._attack_payload(match,zone,target,plan['squad'])
  before={r['id']:saved_progress(session,r) for r in plan['targets']}
  job_control.checkpoint()
  if borrowed is not None and not fresh_status._still_current(borrowed,session,profile,match):
   admission_changed=True;results.append(dict(activity='Grand Arena quest attack',status='waiting',reason='Native Grand Arena context changed or its attack deadline passed during planning; no entry sent'));break
  attempt_started_at=time.time()
  attempt_id=journal.begin(journal_key,[u['id'] for u in plan['units']],target['id'],run_id,maximum,{r['id']:criteria_route(r) for r in plan['targets']})
  try:
   if borrowed is not None and not fresh_status._still_current(borrowed,session,profile,match):
    journal.update(journal_key,attempt_id,'not-entered',entryDispatched=False)
    admission_changed=True;results.append(dict(activity='Grand Arena quest attack',status='waiting',reason='Native Grand Arena context changed or its attack deadline passed before dispatch; no entry sent'));break
   entry=session.rpc('BattleRpc','BattleStart',request);data=entry_data(entry,match)
   entry_evidence=dict(battleDataSha256=hashlib.sha256(data).hexdigest(),encounterIds=[text(decode(r),3) for r in decode(data).get(4,[])],returnedMatchStatus=bool(entry.get(7)))
   started=True;battles+=1;used.update(u['id'] for u in plan['units']);journal.update(journal_key,attempt_id,'started',entryEvidence=entry_evidence)
   # Reuse the user-requested client outcome path, with GAC type and no PvE stars.
   if participation:
    from battles import retreat_payload
    request=retreat_payload(data,battle_type=9)
   else:
    request=gac_result_payload.victory(data,target)+field(10,criteria(plan['targets'],plan['squad'],plan['maxSize']))
   job_control.checkpoint();request_phase='BattleFinish';journal.update(journal_key,attempt_id,'finishing')
   receipt=session.rpc('BattleRpc','BattleFinish',request);journal.update(journal_key,attempt_id,'finished');totals.receive(receipt)
   request_phase='quest-refresh';used.update(u['id'] for u in plan['units']);profile=fresh_account_snapshot(session)
   advanced=False;attempt_rows=[]
   local=getattr(session,'_smart_snapshot',None);deferred=bool(local is not None and getattr(local,'end_only',False))
   for row in plan['targets']:
    after=saved_progress(session,row);prior=before[row['id']]
    verified=bool(prior and after and (after['current']>prior['current'] or (after['claimed'] and not prior['claimed'])))
    advanced|=verified
    result_row=dict(activity=row['description'],questId=row['id'],status='pending final account verification' if deferred else 'progress verified' if verified else 'no quest progress',before=row['current'],current=row['current'] if deferred else after['current'] if after else row['current'],method='native entry and retreat' if participation else 'client-reported Grand Arena result',matchId=match['matchId'],targetId=target['id'],attemptId=attempt_id,savedBefore=prior,savedAfter=None if deferred else after,entryEvidence=entry_evidence,pendingFinalSnapshot=deferred)
    results.append(result_row);attempt_rows.append(result_row)
    if row.get('gacProvider'):result_row['provider']=row['gacProvider']
    if deferred:emit(row['description']+': native receipt accepted; saved quest verification waits for the final account update')
    else:emit(row['description']+f": {row['current']} → {after['current'] if after else row['current']}"+(' verified by saved quest state' if verified else ' (no progress); paused for this run'),'success' if verified else 'warning')
    if not verified and not deferred:failed.add(row['id'])
   if deferred:
    pending_final=getattr(session,'_gac_pending_final_quests',[])
    context=dict(accountId=text(session._initial,1),mapId=match['mapId'],opponentId=match['opponentId'],participation=participation,scoreOnly=score_only,beforeMatch=match)
    pending_final.append((journal,journal_key,attempt_id,before,attempt_rows,context));session._gac_pending_final_quests=pending_final
    progress(dict(results=list(results),battles=battles,running=True));break
   if participation or score_only:
    pending_final=[(journal,journal_key,attempt_id,before,attempt_rows,dict(accountId=text(session._initial,1),mapId=match['mapId'],opponentId=match['opponentId'],participation=participation,scoreOnly=score_only,beforeMatch=match))]
    session._gac_pending_final_quests=pending_final;reconcile_smart_attacks(session,session._initial);break
   journal.update(journal_key,attempt_id,'verified' if advanced else 'no-progress',questState={r['id']:dict(before=before[r['id']],after=saved_progress(session,r)) for r in plan['targets']})
   progress(dict(results=list(results),battles=battles,running=True))
   if not advanced:break
   rows=[row for row in pending(session,profile,quest_id) if row['id'] not in failed]
   if not rows:break
   request_phase='map-refresh';response=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,10));updated,_=ga._find_match(response,session,profile)
   if not updated or journal.key(text(session._initial,1),updated)!=journal_key:break
   match=updated
  except job_control.JobCancelled:
   # The RPC wrapper can cancel after the server applied a write. The durable
   # starting/finishing record remains unresolved, blocking reload replay.
   raise
  except Exception as failure:
   detail=diagnostic(session,match,zone,target,plan,request_phase,attempt_id,request,started,failure)
   detail['requestStartedAt']=attempt_started_at
   if not started and isinstance(failure,RpcError):journal.update(journal_key,attempt_id,'rejected',responseCode=failure.code)
   failed.update(row['id'] for row in plan['targets'])
   if not started and isinstance(failure,RpcError) and failure.code==9:
    results.append(dict(activity='Grand Arena quest attack',status='server-declined',reason='Battle entry rejected (code 9); no finish submitted and no repeat this round',**detail))
    break
   # A failed/ambiguous write is reconciled only with read RPCs by the owner;
   # do not invoke a queued planning command or replay an outcome here.
   if not started and request_phase=='BattleStart' and isinstance(failure,RpcError) and failure.code==3:
    error='Grand Arena battle entry returned a server error (code 3); no native battle entry data was confirmed and no finish was submitted; stopped without retrying'
   else:error=f'Grand Arena quest attack could not be confirmed at {request_phase}; stopped without retrying; authoritative reconciliation required'
   results.append(dict(activity='Grand Arena quest attack',status='unverified',reason=error,**detail));break
 # The caller's ordinary claim stage collects rewards after authoritative progress.
 result=dict(results=results,battles=battles,error=error,**totals.snapshot())
 if admission_changed:result['admissionChanged']=True
 return profile,result
