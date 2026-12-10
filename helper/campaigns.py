"""Three-star campaign progression, using current server unlocks and an explicit refill budget."""
import gzip,json
from pathlib import Path
from protocol import decode,first,text,field,RpcError
from activities import MISSIONS,mission_key,ENERGY_IDS
from events import event_squad,entry_limit
from farming import refill_quote,balance,energy
from rewards import RewardTotals
from battles import enter_and_report_win
from operation_log import emit
import job_control
with gzip.open(Path(__file__).with_name('campaign-entry.json.gz'),'rt',encoding='utf8') as f:ENTRY=json.load(f)
LEVEL_MISSION_CAMPAIGNS={'C01L','C01D','C01H','C01SP','C01MB'}
PLAYER_LEVEL_CAP=85

def options(session,profile):
 rows=[]
 for raw in session._initial.get(62,[]):
  job_control.checkpoint()
  status=decode(raw);identifier=first(status,1,b'');key=mission_key(decode(identifier));progress=first(status,2)
  if key not in ENTRY or not 3<=progress<7:continue
  m=MISSIONS.get(key)
  if not m or m['conditionalCost'] or len(m['cost'])!=1:continue
  c=m['cost'][0];kind=ENERGY_IDS.get(c.get('id'));cost=c.get('minQuantity',0)
  if c.get('type')!=8 or not kind or cost<=0 or cost!=c.get('maxQuantity'):continue
  entry=dict(ENTRY[key]);entry['requirements']=list(entry['requirements'])
  if m['campaign'] in ('C01L','C01D'):entry['requirements'].append(dict(categoryId=['alignment_light' if m['campaign']=='C01L' else 'alignment_dark'],matchType=2))
  limit=entry_limit(session._initial,m,profile['serverTime']);squad=event_squad(session._initial,entry,7 if entry['supplied'] else 31 if m['campaign']=='C01MB' else 2 if m['campaign']=='C01L' else 3 if m['campaign']=='C01D' else 1)
  rows.append(dict(id=key,identifier=identifier,squad=squad,energyType=kind,cost=cost,progress=progress,reason=limit['reason'] if limit else 'No eligible squad' if squad is None else None))
 return sorted(rows,key=lambda r:(r['progress']!=3,r['id']))

def stored_progress(session,identifier):
 """Read the server's current campaign rating for one exact mission id."""
 return max((first(decode(raw),2) for raw in session._initial.get(62,[]) if first(decode(raw),1)==identifier),default=0)

def run(session,payload,progress):
 if set(payload)-{'crystalLimit','maxBattles'}:raise ValueError('Unknown campaign option')
 budget=payload.get('crystalLimit',0);maximum=payload.get('maxBattles',100)
 if type(budget)!=int or not 0<=budget<=100000 or type(maximum)!=int or not 1<=maximum<=1000:raise ValueError('Set a valid crystal budget and battle limit')
 profile=session.account();seen=set();results=[];spent=0;totals=RewardTotals();error=None
 initial_options=options(session,profile);battleable=[r for r in initial_options if not r['reason']]
 if not initial_options:
  reason='No unlocked campaign mission currently needs a higher star rating'
  emit('Campaign scan · '+reason+'; no battles started','success')
  return profile,dict(results=[dict(activity='Campaign three-star clears',status='skipped',reason=reason)],remaining=[],crystalsSpent=spent,crystalLimit=budget,running=False,error=None,**totals.snapshot())
 emit(f"Campaign scan · {len(initial_options)} incomplete nodes · {len(battleable)} battleable · 3-starred nodes excluded")
 for _ in range(maximum):
  row=next((r for r in options(session,profile) if not r['reason'] and r['id'] not in seen),None)
  if not row:break
  seen.add(row['id']);kind=row['energyType'];available=energy(profile,kind)
  if available<row['cost']:
   quote=refill_quote(session._initial,kind,profile['serverTime'])
   if not quote or quote['price']>min(budget-spent,balance(profile,2)):results.append(dict(activity=row['id'],status='blocked',reason='Energy exhausted or next refill exceeds remaining crystal limit'));continue
   before=balance(profile,2)
   try:
    session.rpc('StoreRpc','RefreshEnergy',field(1,kind));profile=session.account();debit=before-balance(profile,2);spent+=max(0,debit)
    if debit!=quote['price'] or energy(profile,kind)<=available:error='Campaign refill cost or energy did not match the preview; stopped without retrying';break
   except Exception:error='Campaign refill could not be confirmed; stopped without retrying';break
  job_control.checkpoint()
  # RefreshEnergy also refreshes the complete server snapshot. Recheck that
  # exact mission after any wait/refill and immediately before starting a
  # battle, so another client cannot make us replay an already three-star node.
  before_progress=stored_progress(session,row['identifier'])
  if before_progress>=7:
   results.append(dict(activity=row['id'],status='already three stars',stars=3,serverProgress=before_progress))
   progress(dict(results=list(results),current=f"Skipped {row['id']} · already three stars",crystalsSpent=spent,crystalLimit=budget,running=True,**totals.snapshot()))
   continue
  emit(f"Campaign battle · {row['id']} · stored progress {before_progress}/7 · target 3 stars")
  try:
   start=field(1,row['identifier'])+field(7,1)
   if row['squad']:start+=field(4,row['squad'])
   profile,response=enter_and_report_win(session,start,1,3);totals.receive(response)
   after=stored_progress(session,row['identifier']);verified=after==7
   results.append(dict(activity=row['id'],status='three stars' if verified else 'unverified',stars=3 if verified else None,serverProgressBefore=before_progress,serverProgressAfter=after))
   if not verified:error='Three-star completion was not confirmed by the server; stopped without retrying';break
  except RpcError as failure:
   results.append(dict(activity=row['id'],status='server-declined',reason=f'Server code {failure.code}'))
   if failure.code in (4,5):error='The game session needs attention';break
  progress(dict(results=list(results),crystalsSpent=spent,crystalLimit=budget,running=True,**totals.snapshot()))
 remaining=[dict(id=r['id'],reason=r['reason'] or 'Awaiting energy or another run') for r in options(session,profile)]
 return profile,dict(results=results,remaining=remaining,crystalsSpent=spent,crystalLimit=budget,running=False,error=error,**totals.snapshot())

def level_mission_options(initial,profile):
 """Find already three-starred story missions which can award player XP via SIM."""
 balances={entry['type']:entry['current'] for entry in profile.get('energy',[])};rows=[]
 for raw in initial.get(62,[]):
  status=decode(raw);identifier=first(status,1,b'');mission=MISSIONS.get(mission_key(decode(identifier)))
  if first(status,2)!=7 or not mission or mission['campaign'] not in LEVEL_MISSION_CAMPAIGNS:continue
  if not mission['grind'] or mission['conditionalCost'] or mission['cap'] or mission['cooldown'] or len(mission['cost'])!=1:continue
  cost=mission['cost'][0];kind=ENERGY_IDS.get(cost.get('id'));amount=cost.get('minQuantity',0)
  if cost.get('type')!=8 or kind not in (1,3,5,6) or amount<=0 or amount!=cost.get('maxQuantity') or balances.get(kind,0)<amount:continue
  rows.append(dict(id=mission_key(decode(identifier)),identifier=identifier,mission=mission,energyType=kind,cost=amount))
 priority={1:0,5:1,3:2,6:3}
 return sorted(rows,key=lambda row:(-row['mission']['difficulty'],priority[row['energyType']],row['id']))

def level_player(session,profile,payload,progress):
 """Use current non-crystal mission energy to advance an under-levelled account."""
 if set(payload)-{'maxSims'}:raise ValueError('Unknown player-level mission option')
 maximum=payload.get('maxSims',1000)
 if type(maximum)!=int or not 1<=maximum<=1000:raise ValueError('Set a valid 1–1000 mission SIM limit')
 start_level=profile.get('level');start_xp=profile.get('xp',0);results=[];sims=0;totals=RewardTotals();error=None
 if type(start_level)!=int or start_level>=PLAYER_LEVEL_CAP:
  return profile,dict(results=[dict(activity='Player-level mission loop',status='skipped',reason='Account is already at the player level cap or its level is unavailable')],sims=0,running=False,error=None,**totals.snapshot())
 while profile.get('level',start_level)<PLAYER_LEVEL_CAP and sims<maximum:
  job_control.checkpoint();options_now=level_mission_options(session._initial,profile)
  if not options_now:break
  row=options_now[0];available=energy(profile,row['energyType']);count=min(20,available//row['cost'],maximum-sims)
  if count<=0:break
  before_level=profile.get('level',0);before_xp=profile.get('xp',0);before_energy=available
  request=field(1,field(1,row['identifier'])+field(2,count))+field(2,1)
  try:
   response=session.rpc('BattleRpc','RedeemGrindTicketsMulti',request)
   totals.receive({1:response.get(2,[])})
   refreshed=session.account()
  except RpcError as failure:
   error=f'Player-level mission SIM was rejected by the server (code {failure.code}); stopped without retrying'
   results.append(dict(activity=row['id'],status='server-declined',reason=error));break
  except Exception:
   error='Player-level mission SIM could not be confirmed; stopped without retrying'
   results.append(dict(activity=row['id'],status='unverified',reason=error));break
  old_code=str(profile.get('allyCode') or '');new_code=str(refreshed.get('allyCode') or '')
  if old_code and new_code!=old_code:
   error='Account identity changed after the mission SIM; stopped without retrying'
   results.append(dict(activity=row['id'],status='unverified',reason=error));break
  after_level=refreshed.get('level',before_level);after_xp=refreshed.get('xp',before_xp)
  expected_energy=count*row['cost'];used_energy=before_energy-energy(refreshed,row['energyType'])
  advanced=after_level>before_level or (after_level==before_level and after_xp>before_xp)
  if used_energy<expected_energy-1 or used_energy>expected_energy:
   error='Mission energy use did not match the SIM count; stopped without retrying'
   results.append(dict(activity=row['id'],status='unverified',reason=error,expectedEnergy=expected_energy,observedEnergy=used_energy));profile=refreshed;break
  if not advanced:
   error='The server accepted the SIMs but player XP did not advance; stopped without retrying'
   results.append(dict(activity=row['id'],status='unverified',reason=error,simCount=count,energy=expected_energy));profile=refreshed;break
  profile=refreshed;sims+=count
  row_result=dict(activity=row['id'],status='level progress',simCount=count,energy=expected_energy,energyType=row['energyType'],levelFrom=before_level,levelTo=after_level,xpFrom=before_xp,xpTo=after_xp)
  results.append(row_result);emit(f"⚔️ Mission leveling · Lv {before_level} → {after_level} · {count} SIMs · ⚡ {expected_energy} energy",'success')
  progress(dict(current='Player-level mission loop',level=after_level,xp=after_xp,sims=sims,results=list(results),running=True,**totals.snapshot()))
 if not error and profile.get('level',start_level)<PLAYER_LEVEL_CAP:
  results.append(dict(activity='Player-level mission loop',status='paused',reason='No currently cleared eligible mission or no energy left; resumes from the next available mission on a later run',level=profile.get('level',start_level),xp=profile.get('xp',start_xp)))
 elif not error:
  results.append(dict(activity='Player-level mission loop',status='complete',reason='Player level cap reached',level=profile.get('level',PLAYER_LEVEL_CAP),xp=profile.get('xp',start_xp)))
 return profile,dict(results=results,sims=sims,running=False,error=error,**totals.snapshot())
