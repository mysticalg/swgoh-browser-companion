"""Native float32 stat queries, before encounter effects. No connection or combat.

Protocol IDs are converted explicitly; internal enums must never be cast.
See docs/journey-stats.md and the retained MIT reference-calculator notice.
"""
from journey_damage import f32
import math

PROTOCOL_TO_INTERNAL={**{i:i for i in range(1,17)},17:18,18:19,19:26,20:27,21:28,22:29,23:30,24:31,25:32,26:33,27:24,28:25,29:34,30:35,31:36,32:37,33:38,34:39,35:40,36:41,37:20,38:21,39:22,40:23,41:46,42:47,43:48,44:49,45:50,46:51,47:52,48:53,49:54,50:55,51:57,52:58,53:59,54:60,55:43,56:44,57:45,58:42,59:62,60:56,61:61,62:17}
# Identical native round switches at 0x108C490 and 0x103DD90 (build 0.41.1).
DECIMAL_INTERNAL={16,17,18,19,24,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,53,54,55,56,57,58,59,60,61,62}
ALIASES={6:41,7:41,8:42,9:42,10:43,11:43,12:44,13:44,14:45,15:45,37:46,38:46,39:47,40:47,31:48,32:48,23:49,24:49,25:50,26:50,19:51,20:51,33:52,34:52,21:53,22:53,35:54,36:54}
PERCENT={1:55,28:56,5:57,6:31,7:32,8:23,9:24,10:25,11:26}

def _add(a,b):return f32(f32(a)+f32(b))
def _mul(a,b):return f32(f32(a)*f32(b))
def _round(id,value):return value if PROTOCOL_TO_INTERNAL[id] in DECIMAL_INTERNAL else float(int(value))
def _table(raw):return {int(k):f32(int(v)/10**8) for k,v in raw.items()}
def _append(target,key,value):target[key]=_add(target.get(key,0),value)
def _logical(table,key):return _add(table.get(key,0),table.get(ALIASES.get(key),0))

def character(unit,data):
 definition=data['unitData'][unit['base']]
 if definition['combatType']!=1:raise ValueError('Native ship crew stats are not implemented')
 base=_table(definition['gearLvl'][str(unit['gear'])]['stats']);growth=_table(definition['growthModifiers'][str(unit['rarity'])]);gear={}
 for id in unit['equipment']:
  for key,value in _table(data['gearData'][id]['stats']).items():_append(gear,key,value)
 if unit['relic']>2:
  relic=data['relicData'][definition['relic'][str(unit['relic'])]]
  for key,value in _table(relic['stats']).items():_append(base,key,value)
  for key,value in _table(relic['gms']).items():_append(growth,key,value)
 raw_mods={};sets={}
 for mod in unit['mods']:
  count=sets.setdefault(mod['set'],[0,0]);count[0]+=1;count[1]+=mod['level']==15
  for key,value in mod['stats']:_append(raw_mods,int(key),f32(value/10**8))
 for id,(count,max_count) in sets.items():
  s=data['modSetData'][str(id)];_append(raw_mods,s['id'],_mul(s['value']/10**8,count//s['count']+max_count//s['count']))
 progression={key:_round(key,_add(base.get(key,0),_mul(growth.get(key,0),unit['level']))) for key in PROTOCOL_TO_INTERNAL}
 overcharge=unit.get('overchargeStats',{})
 if not isinstance(overcharge,dict) or any(type(key) is not int or key not in PROTOCOL_TO_INTERNAL or type(value) not in (float,int) or not math.isfinite(value) for key,value in overcharge.items()):raise ValueError('Native Overcharge contribution is invalid')
 # UnitDO.GetNonCompoundableStatContribution10734B0 first adds actual
 # equipment/mod contribution, then Overcharge10738AA, then rounds10739EA.
 # StatCalculator103DC33 adds each queried stat/alias separately. In
 # particular, percentage aliases query Overcharge before multiplication;
 # adding it to the final display totals would change the native result.
 def noncompound(key):return _round(key,_add(_add(gear.get(key,0),raw_mods.get(key,0)),overcharge.get(key,0)))
 def noncompound_logical(key):return _add(noncompound(key),noncompound(ALIASES[key])) if key in ALIASES else noncompound(key)
 attributes={key:_round(key,_add(progression[key],noncompound_logical(key) if overcharge else _add(_logical(gear,key),_logical(raw_mods,key)))) for key in (2,3,4)}
 core={1:_mul(attributes[2],18),6:_mul(attributes[definition['primaryStat']],1.4),7:_mul(attributes[4],2.4),8:_add(_mul(attributes[2],.14),_mul(attributes[3],.07)),9:_mul(attributes[4],.1),14:_mul(attributes[3],.4)}
 if base.get(61):
  for key,multiplier in data['crTables'][definition['masteryModifierID']].items():_append(core,int(key),_mul(base[61],multiplier))
 # Native progression truncates after adding core contributions, not before.
 for key in core:progression[key]=_round(key,_add(core[key],_add(base.get(key,0),_mul(growth.get(key,0),unit['level']))))
 result={}
 for key in PROTOCOL_TO_INTERNAL:
  value=_logical(progression,key)
  if key in PERCENT:
   percent=PERCENT[key];amount=_add(_logical(progression,percent),noncompound_logical(percent) if overcharge else _logical(raw_mods,percent))
   value=_mul(value,_add(1,amount))
  if overcharge:
   value=_add(value,noncompound(key))
   if key in ALIASES:value=_add(value,noncompound(ALIASES[key]))
  else:value=_add(value,_add(_logical(gear,key),_logical(raw_mods,key)))
  if key in (1,6,7):value=max(1.0,value)
  if key==28:value=max(0.0,value)
  result[str(key)]=_round(key,value)
 return dict(stats=result,source='native float32 progression, alias queries and mod compounding; before combat effects',combatEffectsApplied=False,nativeDataVersion=data['version'])
