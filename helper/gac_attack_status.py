"""Read-only verification of official-client Grand Arena combat.

The queue owns Session access. Baselines bind to the exact account/round/target.
No BattleStart, BattleFinish, spending, join or quest counter writes occur here.
"""
import grand_arena as ga,grand_arena_quests as quests,gac_quest_reconcile as reconcile

def identity(account,match):
 return (account,match['eventId'],match['matchId'],match.get('round'),match['endsAt'],match['opponentId'])

def observation(result):
 match=next((m for m in result['matches'] if m['active'] and m['phaseCode']==2),None)
 if not match:return None
 return dict(identity=identity(result['accountId'],match),match=match,quests=result['questState'])

def compare(before,after):
 if not before or not after or before['identity']!=after['identity']:
  return dict(status='unverified',reason='A same-account, same-opponent attack-phase baseline is required',evidence=[],questDeltas=[])
 old=before['match'];new=after['match'];evidence=[];deltas=[]
 zones={z['id']:z for z in old['targets']}
 for zone in new['targets']:
  prior=zones.get(zone['id'])
  if not prior:continue
  # Current native status can omit the aggregate defeated count while the
  # returned squad explicitly becomes DEFEATED(3). Both describe one squad.
  defeated=max(zone['defeated'],zone.get('returnedSquadStatuses',{}).get('3',0))-max(prior['defeated'],prior.get('returnedSquadStatuses',{}).get('3',0))
  if defeated>0:evidence.append(dict(kind='defeated-squads',zoneId=zone['id'],delta=defeated))
  targets={t['id']:t for t in prior['remainingSquadRows']}
  for target in zone['remainingSquadRows']:
   previous=targets.get(target['id'])
   if previous and target.get('successfulDefends',0)>previous.get('successfulDefends',0):
    evidence.append(dict(kind='opponent-successful-defends',zoneId=zone['id'],targetId=target['id'],delta=target['successfulDefends']-previous.get('successfulDefends',0)))
 for key,prior in before['quests'].items():
  current=after['quests'].get(key)
  if prior and current:
   delta=current['current']-prior['current'];claimed=current['claimed'] and not prior['claimed']
   if delta>0 or claimed:deltas.append(dict(questId=key,before=prior,current=current,delta=max(0,delta),newlyClaimed=claimed))
 if type(old.get('score')) is int and type(new.get('score')) is int and new['score']>old['score']:
  evidence.append(dict(kind='player-score',before=old['score'],current=new['score'],delta=new['score']-old['score']))
 outcomes={e['kind'] for e in evidence if e['kind'] in ('defeated-squads','opponent-successful-defends')}
 outcome='win' if outcomes=={'defeated-squads'} else 'defeat' if outcomes=={'opponent-successful-defends'} else 'mixed' if outcomes else None
 return dict(status='attack verified' if evidence else 'unverified',outcome=outcome,reason='Native tournament results changed after official-client combat' if evidence else 'No changed native battle result; unchanged or missing targets do not confirm an attack',evidence=evidence,questDeltas=deltas)

def run(session,payload,progress):
 if payload and (set(payload)!={'verify'} or payload['verify'] is not True):raise ValueError('Grand Arena attack status accepts only verify=true or no options')
 verify=payload.get('verify') is True;before=getattr(session,'_gac_official_attack_baseline',None)
 profile=quests.fresh_account_snapshot(session)
 from objectives import overview
 ids=[r['id'] for r in overview(session._initial,profile['serverTime'],include_daily=True) if 'grand arena' in (r.get('description','')+' '+r.get('name','')).lower()]
 result=reconcile.inspect(session,profile,ids)
 after=observation(result);verification=compare(before,after) if verify else None
 if not verify:session._gac_official_attack_baseline=after
 result.update(officialClient=True,verification=verification,battles=0,running=False,error=None,
               results=[dict(activity='Grand Arena official-client attack',**verification)] if verify else [],
               baselineAvailable=bool(before if verify else after))
 if after and not verify:result['reason']='Play the attack in the official game, then verify saved battle and quest results'
 return ga.finish_snapshot(session,profile),result
