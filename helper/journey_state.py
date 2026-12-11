"""Decode native battle inputs without inventing computed stats or combat state."""
from protocol import decode,first,text
from decimal import Decimal
import struct

def signed64(value):return value-(1<<64) if value>=1<<63 else value

def signed32(value):
 # Proto UnitDef79 is an int32 (TwosComplement), including negative values
 # encoded in ten-byte varints. Match the native 32-bit destination width.
 value&=(1<<32)-1
 return value-(1<<32) if value>=1<<31 else value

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

def unit_state(raw):
 state=decode(raw)
 return dict(currentHealth=first(state,8) if 8 in state else None,maxHealth=first(state,11) if 11 in state else None,currentProtection=first(state,16) if 16 in state else None,maxProtection=first(state,13) if 13 in state else None,healthPercent=text(state,5) or None,protectionPercent=text(state,9) or None,turnPercent=text(state,10) or None,deployed=bool(first(state,15)) if 15 in state else None,fled=bool(first(state,12)),isCommander=bool(first(state,14)),unscathed=bool(first(state,20)),unscathedExplicit=20 in state,abilityStates=[dict(id=text(decode(row),1),cooldown=signed32(first(decode(row),2))) for row in state.get(6,[])],hasAbilityState=bool(state.get(6))) if state else None

def cell(raw):
 c=decode(raw);stats=decode(first(c,6,b''))
 # Preserve unsupported inputs rather than silently calculating ordinary roster
 # stats for event-scaled, Era or stat-table-controlled units.
 controls=dict(multiplier=struct.unpack('<d',first(stats,17))[0] if 17 in stats else None,multiplierStats=stat_rows(b''.join(field_stat(r) for r in stats.get(18,[]))),table=text(stats,22),skipOverwrite=bool(first(stats,19)),eraLevel=first(stats,23),statGroups=bool(stats.get(24)),equipment=bool(stats.get(10)),mods=bool(stats.get(12)),relicTier=first(stats,15) if 15 in stats else None)
 return dict(id=text(c,1),definition=text(c,2),slot=first(c,3),role=first(c,12,1),inheritedSource=text(c,18),selectable=bool(first(c,16,1)),deathRequiredForEncounter=bool(first(c,11)),overkillItem=bool(first(c,17)),battleStats=stat_rows(first(stats,7,b'')),statControls=controls if stats else None,level=first(stats,8) if 8 in stats else None,gear=first(stats,9) if 9 in stats else None,skills=[dict(id=text(decode(r),1),tier=first(decode(r),2)) for r in stats.get(11,[])],state=unit_state(first(c,15,b'')))

def field_stat(raw):
 from protocol import field
 return field(19,raw)

def targeting(raw):
 squad=decode(raw)
 # Retained separately from cell ordering. Player auto/manual tactics come
 # from the native battle-type module; do not apply this squad field to them.
 return dict(tactic=first(squad,3,1),weightSet=text(squad,5),squadType=first(squad,4,1))

def ability_reference(raw,kind):
 r=decode(raw)
 return dict(kind=kind,id=text(r,1),requiredTier=signed32(first(r,2,1)),requiredRarity=signed32(first(r,3,1)),requiredSkillTier=signed32(first(r,4)),requiredRelicTier=signed32(first(r,5,1)),unlockRecipeId=text(r,11),inheritMappingId=text(r,12))

def skill_reference(raw):
 r=decode(raw)
 return dict(id=text(r,1),requiredTier=signed32(first(r,3,1)),requiredRarity=signed32(first(r,4,8)),requiredRelicTier=signed32(first(r,5,1)))

def adapt(battle_data,player_squad=b'',*,battle_type=None):
 data=decode(battle_data);definitions=[];encounters=[]
 for raw in data.get(11,[]):
  d=decode(raw)
  definitions.append(dict(id=text(d,1),prefab=text(d,2),base=text(d,26),combatType=first(d,19,1),forceAlignment=first(d,13,1),unitClass=first(d,70,6),squadPositionPriority=signed32(first(d,79)),actionCountMin=signed64(first(d,17)),actionCountMax=signed64(first(d,18)),rarity=first(d,11,8),primaryStat=first(d,65,1),progression=text(d,33),categories=[v.decode('utf8') for v in d.get(34,[])],baseStats=stat_rows(first(d,50,b'')),tierStats=[dict(tier=first(decode(r),1,1),stats=stat_rows(first(decode(r),3,b''))) for r in d.get(52,[])],skillReferences=[skill_reference(r) for r in d.get(42,[])],abilityReferences=[ability_reference(r,kind) for tag,kind in ((59,'basic'),(60,'leader'),(61,'special'),(62,'unique')) for r in d.get(tag,[])]))
 for raw in data.get(4,[]):
  e=decode(raw);squad=decode(first(e,1,b''))
  encounters.append(dict(id=text(e,3),cells=[cell(r) for r in squad.get(1,[])],targeting=targeting(first(e,1,b'')),unitStates=[dict(id=text(decode(r),1),state=unit_state(r)) for r in e.get(2,[])]))
 return dict(seed=first(data,1),targetingSeed=first(data,9),encounterIndex=first(data,10),battleType=battle_type,definitions=definitions,playerCells=[cell(r) for r in decode(player_squad).get(1,[])],playerSquadTargeting=targeting(player_squad),encounters=encounters,grantedAbilities=[text(decode(r),1) for r in data.get(12,[])])

def summary(state):
 enemy=[c for e in state['encounters'] for c in e['cells']];cells=state['playerCells']+enemy
 return dict(encounters=len(state['encounters']),encounterIds=[e['id'] for e in state['encounters']],playerCells=len(state['playerCells']),encounterCells=len(enemy),returnedUnitDefinitions=len(state['definitions']),cellsWithExplicitBattleStats=sum(bool(c['battleStats']) for c in cells),explicitStatEntries=sum(len(c['battleStats']) for c in cells),cellsWithExplicitHealth=sum(c['state'] is not None and c['state']['currentHealth'] is not None for c in cells),grantedAbilityCount=len(state['grantedAbilities']),derivedPlayerStats=sum(r['supported'] for r in state.get('preCombat',{}).get('players',[])),computedStatsVerified=False,reason='Character progression and initial pools supported for verified owned inputs; complete event stats, combat effects and ability execution remain incomplete')

def example(state):
 """Only selected game definitions/state; omit owned unit instance identifiers."""
 return dict(definitions=state['definitions'],playerDefinitions=[c['definition'] for c in state['playerCells']],encounters=[dict(id=e['id'],cells=[{k:v for k,v in c.items() if k not in ('id','inheritedSource')} for c in e['cells']]) for e in state['encounters']],summary=summary(state),preCombat=state.get('preCombat'))
