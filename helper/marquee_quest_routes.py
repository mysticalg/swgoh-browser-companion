"""Free repeatable Marquee parties for ordinary squad-win objectives.

Only current native instances, saved three stars and pinned repeatability
metadata are admitted. The existing quest executor owns counters/quarantine.
"""
import gzip,json
from pathlib import Path
from protocol import decode,field,first,text
import events
from free_rewards import active

with gzip.open(Path(__file__).with_name('marquee-quest-tiers.json.gz'),'rt',encoding='utf8') as stream:
 TIERS=json.load(stream)['missions']


def _supported(key):
 mission=events.MISSIONS.get(key,{})
 return (mission.get('campaign')=='EVENTS' and mission.get('map')=='MARQUEE'
         and not mission.get('cost') and not mission.get('conditionalCost')
         and key in TIERS and all(mission.get(name)==value for name,value in TIERS[key].items()))


def candidate(initial,condition):
 return condition.get('kind') in ('squad-win','kills') and any(first(decode(raw),2)==7
     and _supported(events.mission_key(decode(first(decode(raw),1,b'')))) for raw in initial.get(62,[]))


def _party(squad):
 cells=[decode(raw) for raw in decode(squad).get(1,[])]
 bases=[text(cell,2).split(':')[0] for cell in cells]
 if not bases or len(set(bases))!=len(bases) or any(base not in events.UNITS for base in bases):return None
 return [(base,set(events.UNITS[base].get('categories',[]))) for base in bases]


def matches(condition,party):
 if not party:return False
 if condition.get('kind')=='kills':
  category=condition.get('category')
  tags={category} if isinstance(category,str) else set(category or ())
  return bool(tags) and all(bool(tags&categories) for _,categories in party)
 if condition.get('kind')!='squad-win':return False
 if condition.get('shapeRule')=='category-minimum' and condition.get('categoryRequirements'):
  for category,minimum in condition['categoryRequirements']:
   tags={category} if isinstance(category,str) else set(category)
   if sum(bool(tags&categories) for _,categories in party)<minimum:return False
  return True
 required=set(condition.get('requiredBases') or ([condition['base']] if condition.get('base') else []))
 return bool(required) and required<={base for base,_ in party}


def enemy_count(data,squad):
 # BattleData.encounter4 -> BattleEncounter.opponent1 -> Squad.cell1.
 # Never count allies or arbitrary unit definitions elsewhere in the packet.
 try:
  count=0;encounters=set()
  for raw in decode(data).get(4,[]):
   encounter=decode(raw);identity=text(encounter,3)
   if not identity or identity in encounters or len(encounter.get(1,[]))!=1:return 0
   encounters.add(identity);cells=decode(first(encounter,1)).get(1,[]);seen=set()
   if not cells:return 0
   for raw_cell in cells:
    cell=decode(raw_cell);instance=text(cell,1)
    if len(cell.get(2,[]))!=1 or not text(cell,2) or instance and instance in seen:return 0
    if instance:seen.add(instance)
    count+=1
  return count if 0<count<=256 else 0
 except (ValueError,TypeError,IndexError,UnicodeDecodeError):return 0


def criteria(initial,profile,squad,data):
 """Actual initial party facts and bounded, compatible client-reported kills."""
 party=_party(squad)
 if not party:return b'',[]
 from questcombat import conditions
 targets=[row for row in conditions(initial,profile) if matches(row,party)]
 counts={}
 for _,categories in party:
  for category in categories:counts[category]=counts.get(category,0)+1
 result=b''.join(field(6,field(1,category)+field(2,count)) for category,count in sorted(counts.items()))+field(9,len(party))
 victims=enemy_count(data,squad);reported=set()
 for row in targets:
  category=row.get('category')
  if (row['kind']=='kills' and isinstance(category,str) and victims and category not in reported
      and all(events.UNITS[base].get('type')==1 for base,_ in party)):
   result+=field(7,field(1,category)+field(2,victims));reported.add(category)
 return result,targets


def plan(session,profile,condition,companions=(),*,native_events):
 if not candidate(session._initial,condition):return None
 from journeys import TIERS as JOURNEYS
 saved={}
 for raw in session._initial.get(62,[]):
  state=decode(raw);key=events.mission_key(decode(first(state,1,b'')))
  saved[key]=None if key in saved else state
 options=[]
 for raw in native_events.get(1,[]):
  event=decode(raw);event_id=text(event,1)
  if not event_id or first(event,12)!=2:continue
  for raw_instance in event.get(10,[]):
   instance=decode(raw_instance);instance_id=text(instance,1);parent=decode(first(instance,7,b''))
   if not instance_id or not active(first(instance,2),first(instance,3),profile['serverTime']):continue
   if text(parent,1)!='EVENTS' or text(parent,2)!='MARQUEE':continue
   for key,state in saved.items():
    if state is None or first(state,2)!=7 or key in JOURNEYS or not _supported(key):continue
    mission=events.MISSIONS[key];entry=events.ENTRY.get(key,{})
    if entry.get('combat')!=1 or events.entry_limit(session._initial,mission,profile['serverTime']):continue
    if any((first(parent,tag) if tag==4 else text(parent,tag))!=mission[column]
           for tag,column in ((1,'campaign'),(2,'map'),(3,'node'),(4,'difficulty'))):continue
    squad=events.event_squad(session._initial,entry,first(event,14,4))
    if not squad:continue
    party=_party(squad)
    if not all(matches(target,party) for target in (condition,*companions)):continue
    options.append(dict(id=key,identifier=first(state,1),squad=squad,eventId=event_id,instanceId=instance_id,
        cost=0,energyType=None,costs=[],source='free repeatable native Marquee',freeMarquee=True))
 return min(options,key=lambda row:row['id']) if options else None
