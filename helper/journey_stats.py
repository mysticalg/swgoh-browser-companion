"""Read-only pre-combat character stats. No RPCs and no battle outcome reporting.

Formula/table layout derived from MIT swgoh-utils/swgoh-stat-calc (see
third_party/swgoh-stat-calc.LICENSE). Native 0.41.1 constants and rounding were
checked separately. Protocol stat IDs are used throughout, never internal enums.
"""
import gzip,json,math
from decimal import Decimal,ROUND_FLOOR
from pathlib import Path
from protocol import decode,first,text,field
import journey_state
import journey_native_stats

DATA=json.loads(gzip.decompress(Path(__file__).with_name('stat-catalogue.json.gz').read_bytes()))
SCALE=10**8

class UnsupportedStats(ValueError):pass

def mod_input(raw):
 m=decode(raw);definition=text(m,2);rows=[]
 for r in m.get(12,[])+m.get(13,[]):
  stat=first(decode(r),2,b'');values=journey_state.stat_rows(field(19,stat))
  if not values or values[0]['value'] is None:raise UnsupportedStats('Mod stat value cannot be verified')
  row=values[0];rows.append((row['id'],int(Decimal(row['value'])*SCALE)))
 if not definition or not definition[0].isdigit() or not rows:raise UnsupportedStats('Mod definition or primary stat is absent')
 return dict(set=int(definition[0]),level=first(m,4),stats=rows,definition=definition)

def owned_input(raw):
 u=decode(raw);relic=decode(first(u,22,b''))
 if u.get(17):raise UnsupportedStats('Owned stat overwrite is not implemented')
 if u.get(20):raise UnsupportedStats('Obsolete mod inputs cannot be calculated')
 return dict(base=text(u,2).split(':')[0],level=first(u,9),rarity=first(u,8),gear=first(u,19,1),relic=first(relic,1,1),equipment=[text(decode(r),1) for r in u.get(18,[])],mods=[mod_input(r) for r in u.get(21,[])])

def _stats(values):return {int(k):Decimal(str(v)) for k,v in values.items()}
def _whole(value):return (value/SCALE).to_integral_value(rounding=ROUND_FLOOR)*SCALE
def _add(target,key,value):target[key]=target.get(key,Decimal(0))+value
def _number(value):return int(value) if value==int(value) else float(value)

def character(unit):
 """Base + current gear + mod contributions, before abilities/encounter effects."""
 base_id=unit['base'];definition=DATA['unitData'].get(base_id)
 if not definition or definition['combatType']!=1:raise UnsupportedStats('Character base definition is unavailable (ship crew stats are not implemented)')
 try:
  base=_stats(definition['gearLvl'][str(unit['gear'])]['stats']);growth=_stats(definition['growthModifiers'][str(unit['rarity'])])
 except KeyError:raise UnsupportedStats('Unknown character rarity or gear tier')
 if not 1<=unit['level']<=85:raise UnsupportedStats('Unknown character level')
 gear={}
 for id in unit['equipment']:
  piece=DATA['gearData'].get(id)
  if not piece:raise UnsupportedStats('Unknown equipped gear: '+id)
  for key,value in _stats(piece['stats']).items():_add(base if key in (2,3,4) else gear,key,value)
 if unit['relic']>2:
  id=definition.get('relic',{}).get(str(unit['relic']));relic=DATA['relicData'].get(id)
  if not relic:raise UnsupportedStats('Unknown relic progression')
  for key,value in _stats(relic['stats']).items():_add(base,key,value)
  for key,value in _stats(relic['gms']).items():_add(growth,key,value)
 for key in (2,3,4):_add(base,key,_whole(growth[key]*unit['level']))
 if base.get(61):
  mastery=DATA['crTables'].get(definition.get('masteryModifierID'))
  if mastery is None:raise UnsupportedStats('Unknown mastery conversion')
  for key,value in _stats(mastery).items():_add(base,key,base[61]*value)
 _add(base,1,base[2]*18)
 base[6]=_whole(base.get(6,0)+base[definition['primaryStat']]*Decimal('1.4'))
 base[7]=_whole(base.get(7,0)+base[4]*Decimal('2.4'))
 base[8]=_whole(base.get(8,0)+base[2]*Decimal('.14')+base[3]*Decimal('.07'))
 base[9]=_whole(base.get(9,0)+base[4]*Decimal('.1'))
 base[14]=_whole(base.get(14,0)+base[3]*Decimal('.4'))
 for key,value in ((12,24*SCALE),(13,24*SCALE),(15,0),(16,150000000),(18,15000000)):_add(base,key,Decimal(value))
 raw_mods={};sets={}
 for mod in unit['mods']:
  count=sets.setdefault(mod['set'],[0,0]);count[0]+=1;count[1]+=mod['level']==15
  for key,value in mod['stats']:_add(raw_mods,int(key),Decimal(value))
 for set_id,(count,max_count) in sets.items():
  definition_set=DATA['modSetData'].get(str(set_id))
  if not definition_set:raise UnsupportedStats('Unknown mod set')
  multiplier=count//definition_set['count']+max_count//definition_set['count']
  _add(raw_mods,definition_set['id'],Decimal(definition_set['value'])*multiplier)
 mods={}
 for key,value in raw_mods.items():
  if key in (41,42,53,54):
   for target in {41:(6,7),42:(8,9),53:(21,22),54:(35,36)}[key]:_add(mods,target,value)
  elif key in (48,49,55,56,57):
   for target in {48:(6,7),49:(8,9),55:(1,),56:(28,),57:(5,)}[key]:mods[target]=_whole(mods.get(target,0)+base.get(target,0)*value/SCALE)
  else:_add(mods,key,value)
 total={k:base.get(k,0)+gear.get(k,0)+mods.get(k,0) for k in base.keys()|gear.keys()|mods.keys()}
 native=journey_native_stats.character(unit,DATA)
 return dict(base=base_id,level=unit['level'],source='reference display baseline and native float32 queries before combat effects',stats={str(k):_number(v/SCALE) for k,v in total.items()},nativeStats=native['stats'],contributions={name:{str(k):_number(v/SCALE) for k,v in values.items()} for name,values in (('base',base),('gear',gear),('mods',mods))},nativeDataVersion=DATA['version'],combatEffectsApplied=False,nativeQueriesVerified=False,displayDefaults={'12':24,'13':24,'16':1.5,'18':.15})

def initialize(computed,state=None):
 """Fresh native display state starts at 100%; resume state never heals by default."""
 stats=computed.get('nativeStats',computed['stats']);maximum=stats.get('1');shield=stats.get('28',0)
 if maximum is None or maximum<=0 or shield<0:raise UnsupportedStats('Maximum health/protection cannot be initialized')
 if state is None:return dict(maxHealth=maximum,currentHealth=maximum,maxProtection=shield,currentProtection=shield,healthPercent=100,protectionPercent=100,turnPercent=0,alive=True,source='fresh native display-state defaults')
 def pool(current,max_key,percent,fallback):
  cap=state.get(max_key) if state.get(max_key) is not None else fallback
  value=state.get(current)
  if value is None:
   if state.get(percent) is None:raise UnsupportedStats('Resume '+current+' is absent; refusing to initialize full health')
   pct=Decimal(str(state[percent]))
   if not pct.is_finite() or not 0<=pct<=100:raise UnsupportedStats('Invalid resume pool percentage')
   value=float(Decimal(str(cap))*pct/100)
  if not math.isfinite(cap) or cap<0 or not math.isfinite(value) or not 0<=value<=cap:raise UnsupportedStats('Invalid resume pool value')
  return cap,value
 maximum,health=pool('currentHealth','maxHealth','healthPercent',maximum)
 shield,protection=pool('currentProtection','maxProtection','protectionPercent',shield)
 turn=state.get('turnPercent')
 if turn is None:raise UnsupportedStats('Resume turn meter is absent')
 if not math.isfinite(float(turn)) or float(turn)<0:raise UnsupportedStats('Invalid resume turn meter')
 return dict(maxHealth=maximum,currentHealth=health,maxProtection=shield,currentProtection=protection,turnPercent=float(turn),alive=health>0,deployed=state.get('deployed'),fled=state.get('fled',False),source='explicit native resume state')

def event_pools(cell,definition):
 """Verified empty additive progression + native replacement stat definition.

 UnitDO.ApplyUnitBattleStat 0x1071752..65 replaces (not merges) StatDefinition
 when SkipStatsOverwrite is false. Only initial HP/protection/speed are exposed;
 enemy abilities/default combat chances have not been reproduced.
 """
 controls=cell.get('statControls')
 if controls is None:raise UnsupportedStats('Event stat controls were not captured')
 tier=cell.get('gear') or 1
 if not 1<=tier<=20:raise UnsupportedStats('Unknown native event gear tier')
 if any(controls.get(k) for k in ('multiplier','multiplierStats','table','skipOverwrite','eraLevel','statGroups','equipment','mods')) or controls.get('relicTier',1) not in (None,1,2):raise UnsupportedStats('Event stat scaling/equipment/relic overrides are not implemented')
 if definition.get('progression') not in DATA['emptyAdditiveProgressions']:raise UnsupportedStats('Event progression is not a verified empty additive table')
 if definition.get('combatType')!=1 or not cell.get('battleStats'):raise UnsupportedStats('Event replacement character stats are absent')
 values={}
 for row in cell['battleStats']:
  value,error=journey_state.normalized_stat(row)
  if error:raise UnsupportedStats(error)
  if row['id'] in values:raise UnsupportedStats('Repeated event stat ID')
  values[row['id']]=Decimal(value)
 if any(values.get(id,0) for id in (55,56,57,61)):raise UnsupportedStats('Event percent/mastery stat interactions are not implemented')
 if 1 not in values or 5 not in values:raise UnsupportedStats('Event health or speed is absent')
 health=int(values[1]+values.get(2,0)*18);shield=int(values.get(28,0));speed=int(values[5])
 if health<=0 or shield<0 or speed<=0:raise UnsupportedStats('Invalid event survival stats')
 result=dict(stats={'1':health,'28':shield,'5':speed},source='native replacement stat definition and verified empty progression',combatEffectsApplied=False,partial=True,unresolved='Enemy ability and encounter effects remain unimplemented')
 if definition.get('primaryStat') in (2,3,4):
  # Reuse the native query interpreter with the actual returned definition and
  # replacement stats. Rarity8 is a real no-star NPC, not an invented promotion.
  id=definition['id'];rarity=definition.get('rarity',8)
  # The replacement StatDefinition supersedes accumulated gear-tier base stats.
  # An empty supplied equipment list adds no current-slot stats (native factory
  # allocates/copies that exact list at 0x1071C49..0x1071D80).
  virtual=dict(DATA,unitData={id:dict(combatType=1,primaryStat=definition['primaryStat'],gearLvl={str(tier):dict(stats={str(k):int(v*SCALE) for k,v in values.items()})},growthModifiers={str(rarity):{'2':0,'3':0,'4':0}})})
  unit=dict(base=id,level=cell.get('level') or 1,rarity=rarity,gear=tier,relic=1,equipment=[],mods=[])
  result['nativeStats']=journey_native_stats.character(unit,virtual)['stats']
  result['stats']={key:result['nativeStats'][key] for key in ('1','28','5')}
 else:result['unresolved']='Native primary stat is unknown; full enemy stat queries cannot be derived'
 return result

def resolve(state,initial):
 """Attach read-only player stat previews to a decoded native battle input."""
 units={text(decode(r),1):r for r in decode(first(initial,5,b'')).get(1,[])};rows=[]
 for cell in state['playerCells']:
  result=dict(definition=cell['definition'],supported=False)
  try:
   if state.get('battleType')==11:raise UnsupportedStats('Coliseum requires its Era-aware unit constructor; ordinary inventory stats cannot initialize this battle')
   controls=cell.get('statControls') or {}
   if cell.get('battleStats') or any(controls.get(k) for k in ('multiplier','multiplierStats','table','skipOverwrite','eraLevel','statGroups','equipment','mods')):raise UnsupportedStats('Event stat overwrite requires native factory validation')
   raw=units.get(cell['id'])
   if raw is None:raise UnsupportedStats('Owned input is absent; event/loaned unit derivation is not yet verified')
   unit=owned_input(raw)
   if cell['definition']!=text(decode(raw),2):raise UnsupportedStats('Player cell definition/rarity does not match its owned unit')
   if any(cell.get(key) is not None and cell[key]!=unit[key] for key in ('level','gear')) or controls.get('relicTier') is not None and controls['relicTier']!=unit['relic']:raise UnsupportedStats('Event progression differs from the owned character')
   resumes=[r['state'] for e in state['encounters'] for r in e.get('unitStates',[]) if r['id']==cell['id']]
   if len(resumes)>1:raise UnsupportedStats('Multiple native resume states require stage selection')
   resume=resumes[0] if resumes else cell.get('state')
   if state.get('encounterIndex',0)>0 and resume is None:raise UnsupportedStats('Later encounter has no verified player resume state')
   result['computed']=character(unit);result['initialState']=initialize(result['computed'],resume);result['supported']=True
  except (UnsupportedStats,ValueError,ArithmeticError) as error:result['reason']=str(error)
  rows.append(result)
 enemy=[];definitions={d['id']:d for d in state['definitions']}
 for encounter in state['encounters']:
  for cell in encounter['cells']:
   result=dict(definition=cell['definition'],encounter=encounter['id'],poolsSupported=False)
   try:
    definition=definitions.get(cell['definition'])
    if not definition:raise UnsupportedStats('Returned event definition is absent')
    result['computed']=event_pools(cell,definition)
    resumes=[r['state'] for r in encounter.get('unitStates',[]) if r['id']==cell['id']]
    if len(resumes)>1:raise UnsupportedStats('Multiple enemy resume states')
    resume=resumes[0] if resumes else cell.get('state')
    if state.get('encounterIndex',0)>0 and resume is None:raise UnsupportedStats('Later encounter has no verified enemy resume state')
    result['initialState']=initialize(result['computed'],resume);result['poolsSupported']=True
   except (UnsupportedStats,ValueError,ArithmeticError) as error:result['reason']=str(error)
   enemy.append(result)
 return dict(players=rows,enemies=enemy,playerStatsReady=bool(rows) and all(r['supported'] for r in rows),enemyPoolsReady=bool(enemy) and all(r['poolsSupported'] for r in enemy),fullCombatReady=False,reason='Pre-combat character stats and limited native event pools only; full enemy stats, combat effects and turn execution remain incomplete')
