"""Native Grand Arena phase/defense inspection. No synthetic PvP win submission."""
from protocol import decode,first,text,field,ALLOWED_METHODS,account_snapshot,finish_snapshot
from free_rewards import seconds
from operation_log import emit
import gzip,json
from pathlib import Path
with gzip.open(Path(__file__).with_name('grand-arena-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
ALLOWED_METHODS.add(('TerritoryRpc','GetTerritoryMapStatuses'))
PHASES={1:'Defense setup',2:'Attack',3:'Complete',4:'Created',5:'Complete',6:'Complete',7:'Complete',8:'Complete',9:'Bye complete',10:'Complete without activity'}

def overview(response,player_id,now):
 rows=[]
 for raw in response.get(4,[]):
  event=decode(raw);current=first(event,3)
  for value in event.get(2,[]):
   match=decode(value)
   if first(match,8)!=current:continue
   state=first(match,11,1);ends=seconds(first(match,6));home=decode(first(match,2,b''));away=decode(first(match,3,b''))
   own,opponent=(home,away) if text(home,1)==player_id else (away,home) if text(away,1)==player_id else ({},{})
   defenses=[];targets=[]
   for participant,destination in ((own,defenses),(opponent,targets)):
    for zone_raw in participant.get(3,[]):
     duel=decode(zone_raw);zone=decode(first(duel,1,b''));squads=[decode(r) for r in duel.get(3,[])]
     destination.append(dict(id=text(zone,1),state=first(zone,2,1),capacity=first(duel,2),count=first(duel,4),missing=max(0,first(duel,2)-first(duel,4)),remainingSquads=[text(s,5) for s in squads if first(s,6,1)==1],defeated=first(duel,5)))
   active=bool(first(event,5)) and bool(own) and state in (1,2) and ends>now
   rows.append(dict(eventId=text(event,1),mapId=text(match,1),matchId=current,phase=PHASES.get(state,'Unknown'),phaseCode=state,endsAt=ends,joined=bool(first(event,5)),active=active,defenses=defenses,missingDefenses=sum(z['missing'] for z in defenses),targets=targets))
 return rows

def assess_defenses(initial,match):
 """During setup native persistent layouts can exist before match deployment."""
 definition=DATA['maps'].get(match['mapId']);zones=match['defenses']
 if not zones:return dict(known=False,reason='Current defense zones were not returned')
 if match['phaseCode']!=1:return dict(known=True,missing=sum(z['missing'] for z in zones),source='current match')
 if not definition or not definition.get('configId'):return dict(known=False,reason='Native saved-defense configuration for this map is not available')
 layout=next((decode(raw) for raw in initial.get(76,[]) if text(decode(raw),1)==definition['configId']),{})
 saved={first(decode(raw),1):sum(bool(decode(s).get(1)) and first(decode(s),3,1)!=4 for s in decode(raw).get(2,[])) for raw in layout.get(2,[])}
 missing=0;counts=[]
 for zone in zones:
  number=definition['zones'].get(zone['id'])
  if number is None:return dict(known=False,reason='Native saved-defense zone mapping is missing')
  count=max(zone['count'],saved.get(number,0));missing+=max(0,zone['capacity']-count)
  counts.append(dict(zoneId=zone['id'],savedZone=number,capacity=zone['capacity'],savedSquads=saved.get(number,0),matchSquads=zone['count']))
 return dict(known=True,missing=missing,source='saved defense layout and current match',configId=definition['configId'],zones=counts)

def run(session,payload,progress):
 if payload:raise ValueError('Grand Arena does not accept spending or phase overrides')
 profile=account_snapshot(session);response=session.rpc('TerritoryRpc','GetTerritoryMapStatuses',field(1,10))
 matches=overview(response,text(session._initial,1),profile['serverTime']);results=[]
 for match in matches:
  if not match['active']:
   results.append(dict(activity='Grand Arena',status='skipped',reason=f"{match['phase']}: not joined, no active phase, or phase deadline passed"));continue
  assessment=assess_defenses(session._initial,match);match['defenseAssessment']=assessment
  if not assessment['known']:
   results.append(dict(activity='Grand Arena defenses',status='blocked',reason=assessment['reason']+'; existing defenses preserved'))
  elif assessment['missing']==0:
   results.append(dict(activity='Grand Arena defenses',status='complete',reason='All returned defense slots are filled; existing defenses preserved'))
  else:
   results.append(dict(activity='Grand Arena defenses',status='blocked',reason=f"{assessment['missing']} empty slots after checking {assessment['source']}; native saved-defense repair is not yet implemented. Existing defenses preserved"))
  if match['phaseCode']==2:
   remaining=sum(len(z['remainingSquads']) for z in match['targets'] if z['state'] in (2,3))
   results.append(dict(activity='Grand Arena attacks',status='blocked',reason=f'{remaining} available enemy squads; native PvP battle execution is not yet implemented' if remaining else 'No available enemy squads returned; opponent-map refresh and native PvP execution are not yet implemented'))
  else:results.append(dict(activity='Grand Arena attacks',status='skipped',reason='Attack phase is not open'))
 if not results:results.append(dict(activity='Grand Arena',status='skipped',reason='No current match returned'))
 for row in results:emit(f"{row['activity']}: {row['status']} · {row['reason']}",'warning' if row['status']=='blocked' else 'success' if row['status']=='complete' else 'info')
 return finish_snapshot(session,profile),dict(results=results,matches=matches,running=False,error=None)
