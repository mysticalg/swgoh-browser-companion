"""Cleared native Marquee routes and saved-counter checks for character quests.

Uses the companion's client-reported result policy, not a combat simulator.
Reward shard gates remain owned by objectives/free_rewards.
"""
from protocol import decode,first,text,field,account_snapshot


def active_era_actor(initial,base):
 from activities import ERAS
 era=ERAS.get(text(decode(first(initial,84,b'')),1),{})
 return bool(base and base in era.get('units',[]))


def marquee_plan(session,profile,condition):
 """Only an open, already three-starred, repeatable Marquee with this actor."""
 if not condition.get('characterQuest') or not active_era_actor(session._initial,condition.get('base')):return None
 import events
 from free_rewards import active
 from farming import energy
 required=set(condition.get('requiredBases') or [condition['base']])
 owned={text(decode(raw),2).split(':')[0]:text(decode(raw),1)
        for raw in decode(first(session._initial,5,b'')).get(1,[])}
 if not required<=owned.keys():return None
 cleared={events.mission_key(decode(first(decode(raw),1,b''))):first(decode(raw),1,b'')
          for raw in session._initial.get(62,[]) if first(decode(raw),2)==7}
 options=[]
 for raw in session.rpc('BattleRpc','GetEvents').get(1,[]):
  event=decode(raw);event_id=text(event,1)
  if not event_id or first(event,12)!=2:continue
  for raw_instance in event.get(10,[]):
   instance=decode(raw_instance);instance_id=text(instance,1);parent=decode(first(instance,7,b''))
   if not instance_id or not active(first(instance,2),first(instance,3),profile['serverTime']):continue
   if text(parent,1)!='EVENTS' or text(parent,2)!='MARQUEE':continue
   for key,identifier in cleared.items():
    mission=events.MISSIONS.get(key,{});entry=events.ENTRY.get(key,{})
    if any((first(parent,n) if n==4 else text(parent,n))!=mission.get(k)
           for n,k in ((1,'campaign'),(2,'map'),(3,'node'),(4,'difficulty'))):continue
    if (not events.sim_enabled(mission) or mission.get('conditionalCost') or entry.get('combat')!=1
        or entry.get('supplied') or events.entry_limit(session._initial,mission,profile['serverTime'])):continue
    costs=[]
    for cost in mission.get('cost',[]):
     kind=events.ENERGY_IDS.get(cost.get('id'));amount=cost.get('minQuantity',0)
     if (cost.get('type')!=8 or not kind or amount<=0 or amount!=cost.get('maxQuantity')
         or energy(profile,kind)<amount):break
     costs.append(dict(type=kind,quantity=amount))
    else:
     rules=list(entry.get('requirements',[]))+[dict(mandatoryRosterUnit=[dict(id=base,slot=-1) for base in sorted(required)])]
     squad=events.event_squad(session._initial,dict(entry,requirements=rules),first(event,14,1))
     if not squad:continue
     cells=[decode(raw) for raw in decode(squad).get(1,[])]
     # A preset may inherit the actor from the actual owned unit. Pure loaned
     # versions never satisfy this route's owned-actor check.
     inherited={c.get('inheritFromDefinitionId','').split(':')[0]
                for c in entry.get('forcedSquad',{}).get('cell',[]) if c.get('inheritFromDefinitionId')}
     present={text(cell,2).split(':')[0] for cell in cells
              if text(cell,1)==owned.get(text(cell,2).split(':')[0]) or text(cell,2).split(':')[0] in inherited}
     if not required<=present:continue
     options.append(dict(id=key,identifier=identifier,squad=squad,eventId=event_id,instanceId=instance_id,
                         cost=sum(c['quantity'] for c in costs),costs=costs,source='cleared native Marquee'))
 return min(options,key=lambda row:(row['cost'],row['id'])) if options else None


def fresh_counter_snapshot(session,plan,targets):
 local=getattr(session,'_smart_snapshot',None)
 if local is not None and any(row.get('characterQuest') or row.get('enemyCategory') for row in targets):
  marker=(str(local.profile.get('allyCode') or ''),plan['identifier'],tuple(row['id'] for row in targets))
  session._character_quest_counter_check=marker
  try:return local.reconcile(quest_counter=marker)
  finally:session._character_quest_counter_check=None
 if local is None:
  session._account_read_cache=None;session._account_enriched_cache=None
 return account_snapshot(session)


def coliseum_actors(initial,profile,quest_id=None):
 import questcombat
 return tuple(sorted({row['base'] for row in questcombat.conditions(initial,profile)
    if row.get('characterQuest') and row['available'] and row['kind'] in ('ability-use','damage')
    and active_era_actor(initial,row.get('base')) and (quest_id is None or row['id']==quest_id)}))


def coliseum_criteria(initial,profile,plan,quest_id=None):
 """Share mapped actor criteria with an existing client-reported Era entry.

 No wins, victim identities, scores or simulated casts are inferred. Only an
 actually owned actor in this exact native party can contribute these rows.
 """
 import questcombat
 owned={text(decode(raw),1):text(decode(raw),2).split(':')[0]
        for raw in decode(first(initial,5,b'')).get(1,[])}
 cells=[decode(raw) for raw in decode(plan.get('squad') or b'').get(1,[])]
 actors={owned[text(cell,1)] for cell in cells if text(cell,1) in owned
         and text(cell,2).split(':')[0]==owned[text(cell,1)]}
 targets=[row for row in questcombat.conditions(initial,profile)
          if row.get('characterQuest') and row['available'] and row.get('base') in actors
          and active_era_actor(initial,row['base']) and row['kind'] in ('ability-use','damage')
          and (quest_id is None or row['id']==quest_id)]
 if not targets:return [],b''
 counters={};scalars={}
 for row in targets:
  for number,values in decode(questcombat.stats(row,plan['squad'])).items():
   for value in values:
    if isinstance(value,int):scalars[number]=max(scalars.get(number,0),value)
    else:
     stat=decode(value);key=(number,text(stat,1))
     counters[key]=max(counters.get(key,0),first(stat,2))
 criteria=b''.join(field(n,field(1,tag)+field(2,count)) for (n,tag),count in sorted(counters.items()))
 criteria+=b''.join(field(n,count) for n,count in sorted(scalars.items()))
 return targets,criteria


def coliseum_context(context,plan,targets,criteria):
 if not targets:return context
 import hashlib,json
 counters=json.dumps(sorted((row['id'],row['current'],row['target']) for row in targets),separators=(',',':')).encode()
 return dict(context,fingerprint=hashlib.sha256(plan['request']+criteria+counters+b'character-quest-criteria-v1').hexdigest())
