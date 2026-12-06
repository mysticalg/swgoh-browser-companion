"""Decode native battle inputs without inventing computed stats or combat state."""
from protocol import decode,first,text
from decimal import Decimal

def signed64(value):return value-(1<<64) if value>=1<<63 else value

def normalized_stat(row):
 # Read-only GameConstants inspection in build 0.41.1: DecimalScale=4,
 # StatDecimalScale=8. Do not treat an unknown scalar override as this default.
 if row['scalar'] not in (None,0):return None,'Unsupported stat scalar override'
 modern=Decimal(row['unscaled'])/10**8 if row['unscaled'] is not None else None
 legacy=Decimal(row['legacyDecimal'])/10**4 if row['legacyDecimal'] is not None else None
 if modern is not None and legacy is not None and abs(modern-legacy)>Decimal('0.0001'):return None,'Native stat encodings disagree'
 value=modern if modern is not None else legacy
 return (format(value,'f'),None) if value is not None else (None,'Native numeric stat is absent')

def stat_rows(raw):
 rows=[]
 for item in decode(raw).get(19,[]):
  s=decode(item)
  rows.append(dict(id=first(s,3,1),legacyDecimal=signed64(first(s,5)) if 5 in s else None,unscaled=signed64(first(s,6)) if 6 in s else None,scalar=signed64(first(s,8)) if 8 in s else None))
  rows[-1]['value'],rows[-1]['normalizationIssue']=normalized_stat(rows[-1])
 return rows

def cell(raw):
 c=decode(raw);stats=decode(first(c,6,b''));state=decode(first(c,15,b''))
 return dict(id=text(c,1),definition=text(c,2),slot=first(c,3),role=first(c,12,1),inheritedSource=text(c,18),selectable=bool(first(c,16,1)),battleStats=stat_rows(first(stats,7,b'')),level=first(stats,8) if 8 in stats else None,gear=first(stats,9,1) if stats else None,skills=[dict(id=text(decode(r),1),tier=first(decode(r),2)) for r in stats.get(11,[])],state=dict(currentHealth=first(state,8) if 8 in state else None,maxHealth=first(state,11) if 11 in state else None,currentProtection=first(state,16) if 16 in state else None,maxProtection=first(state,13) if 13 in state else None,healthPercent=text(state,5) or None,protectionPercent=text(state,9) or None,turnPercent=text(state,10) or None,deployed=bool(first(state,15)) if 15 in state else None,fled=bool(first(state,12))) if state else None)

def adapt(battle_data,player_squad=b''):
 data=decode(battle_data);definitions=[];encounters=[]
 for raw in data.get(11,[]):
  d=decode(raw)
  definitions.append(dict(id=text(d,1),base=text(d,26),categories=[v.decode('utf8') for v in d.get(34,[])],baseStats=stat_rows(first(d,50,b'')),abilityReferences=[dict(kind=kind,id=text(decode(r),1),requiredSkillTier=first(decode(r),4)) for tag,kind in ((59,'basic'),(60,'leader'),(61,'special'),(62,'unique')) for r in d.get(tag,[])]))
 for raw in data.get(4,[]):
  e=decode(raw);squad=decode(first(e,1,b''))
  encounters.append(dict(id=text(e,3),cells=[cell(r) for r in squad.get(1,[])],unitStates=[decode(r) for r in e.get(2,[])]))
 return dict(seed=first(data,1),targetingSeed=first(data,9),encounterIndex=first(data,10),definitions=definitions,playerCells=[cell(r) for r in decode(player_squad).get(1,[])],encounters=encounters,grantedAbilities=[text(decode(r),1) for r in data.get(12,[])])

def summary(state):
 enemy=[c for e in state['encounters'] for c in e['cells']];cells=state['playerCells']+enemy
 return dict(encounters=len(state['encounters']),encounterIds=[e['id'] for e in state['encounters']],playerCells=len(state['playerCells']),encounterCells=len(enemy),returnedUnitDefinitions=len(state['definitions']),cellsWithExplicitBattleStats=sum(bool(c['battleStats']) for c in cells),explicitStatEntries=sum(len(c['battleStats']) for c in cells),cellsWithExplicitHealth=sum(c['state'] is not None and c['state']['currentHealth'] is not None for c in cells),grantedAbilityCount=len(state['grantedAbilities']),computedStatsVerified=False,reason='Explicit native fields decoded; derived stats, initial HP/protection and full ability execution are not reconstructed')

def example(state):
 """Only selected game definitions/state; omit owned unit instance identifiers."""
 return dict(definitions=state['definitions'],playerDefinitions=[c['definition'] for c in state['playerCells']],encounters=[dict(id=e['id'],cells=[{k:v for k,v in c.items() if k not in ('id','inheritedSource')} for c in e['cells']]) for e in state['encounters']],summary=summary(state))
