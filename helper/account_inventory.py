"""Compact, named view of items already present in the account snapshot."""
from protocol import decode,first,text
from rewards import CATALOGUE,item_name
import unlocks

UNIT_TYPES={u['base']:u.get('type',1) for u in unlocks.UNITS}

def snapshot(initial,profile):
 inventory=decode(first(initial,5,b''));rows=[]
 def add(category,id,name,quantity,icon=None,detail=''):
  if quantity<=0:return
  rows.append(dict(category=category,id=str(id),name=name,quantity=quantity,icon=icon or str(id),detail=detail))
 for c in profile.get('currencies',[]):
  add('Currencies',c['type'],item_name('currency',c['type']),c['quantity'],f"currency_{c['type']}")
 for raw in inventory.get(5,[]):
  item=decode(raw);id=text(item,1);meta=CATALOGUE['material'].get(id,{})
  category='Character shards' if meta.get('type')==3 or id.startswith('unitshard_') else 'Materials'
  add(category,id,item_name('material',id),first(item,2),id)
 for raw in inventory.get(10,[]):
  item=decode(raw);id=text(item,1)
  add('Gear',id,item_name('equipment',id),first(item,2),id)
 for raw in inventory.get(1,[]):
  unit=decode(raw);base=text(unit,2).split(':')[0];kind='Ships' if UNIT_TYPES.get(base)==2 else 'Characters'
  name=item_name('character',base);stars=first(unit,8);level=first(unit,9);gear=first(unit,19,1)
  detail=f"{stars}★ · Level {level}"+(f" · Gear {gear}" if kind=='Characters' else '')
  add(kind,base,name,1,base,detail)
 mods=[]
 for raw in inventory.get(13,[]):mods.append((decode(raw),False))
 for raw in inventory.get(1,[]):
  for mod in decode(raw).get(21,[]):mods.append((decode(mod),True))
 seen=set()
 for mod,equipped in mods:
  id=text(mod,1) or text(mod,2) or f"mod-{len(seen)+1}"
  if id in seen:continue
  seen.add(id);definition=text(mod,2);level=first(mod,3,1);rarity=first(mod,4,0)
  add('Mods',id,definition.replace('_',' ').title() if definition else 'Stat mod',1,'icon_mods',f"{rarity} dots · Level {level}"+(' · Equipped' if equipped else ''))
 energy_names={1:'Regular energy',3:'Fleet energy',4:'Ship challenge energy',5:'Cantina energy',6:'Mod energy',7:'Conquest energy'}
 energy_icons={1:'icon_energy_pve',3:'icon_energy_ship_pve',4:'icon_energy_ship_pve',5:'icon_energy_cantina',6:'icon_energy_mod',7:'icon_energy_pathofconquest'}
 for energy in profile.get('energy',[]):
  add('Energy',energy['type'],energy_names.get(energy['type'],f"Energy {energy['type']}"),energy['current'],energy_icons.get(energy['type'],'icon_energy_pve'),f"Maximum {energy['maximum']}")
 return sorted(rows,key=lambda row:(row['category'],row['name'].casefold(),row['id']))
