"""Verified-cost training, shard-only promotions and owned-component gear crafting."""
import gzip,json,math,struct
from pathlib import Path
from protocol import decode,first,text
with gzip.open(Path(__file__).with_name('training-crafting-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
STARS={1:'ONE_STAR',2:'TWO_STAR',3:'THREE_STAR',4:'FOUR_STAR',5:'FIVE_STAR',6:'SIX_STAR'}
def f32(value):return struct.unpack('<f',struct.pack('<f',value))[0]
def counts(inventory,tag):return {text(decode(r),1):first(decode(r),2) for r in inventory.get(tag,[])}

def promotion(unit,base,target,materials):
 stars=first(unit,8)
 if stars>=target or not 1<=stars<7:return None
 # PromoteUnit now advances to the highest affordable rarity, with no target in
 # its request. Quote the entire native chain, even when a quest asks for less.
 chain=DATA.get('promotionChains',{}).get(base,{});remaining=dict(materials);spent={};next_star=stars
 while next_star<7:
  step=chain.get(str(next_star))
  if not step:return None # an unknown later tier could invalidate the debit
  ingredients=step['materials']
  if not ingredients or any(type(c.get('quantity'))!=int or c['quantity']<=0 for c in ingredients):return None
  quantities={}
  for c in ingredients:quantities[c['id']]=quantities.get(c['id'],0)+c['quantity']
  if any(remaining.get(id,0)<qty for id,qty in quantities.items()):break
  for id,qty in quantities.items():remaining[id]=remaining.get(id,0)-qty;spent[id]=spent.get(id,0)+qty
  next_star+=1
 if next_star==stars:return None
 return dict(kind='star',target=next_star,requestedTarget=target,credits=0,materials=[dict(id=id,quantity=qty) for id,qty in sorted(spent.items())],equipment=[])

def training(unit,base,target,materials):
 level=first(unit,9);current_xp=first(unit,10);table=DATA['xpTables'].get(DATA['unitXpTables'].get(base,''),{})
 target=min(85,target)
 if level>=target or str(target-1) not in table:return None
 needed=table[str(target-1)]-current_xp
 if needed<=0:return None
 ship=DATA['unitXpTables'].get(base) in ('standard-ship-xp-table','standard-capital-xp-table')
 candidates=[]
 for id,m in DATA['trainingMaterials'].items():
  if m['type']!=(7 if ship else 2) or materials.get(id,0)<=0:continue
  cost=math.ceil(f32(f32(m['xp'])*DATA['trainingMultipliers']['ship' if ship else 'character']))
  candidates.append((id,m,cost))
 if not candidates:return None
 # Pack multiple owned material types into one native TrainUnit request.
 remaining=needed;gain=0;credits=0;selected=[];available={id:materials[id] for id,_,_ in candidates}
 while remaining>0:
  usable=[row for row in candidates if available[row[0]]>0]
  if not usable:break
  below=[row for row in usable if row[1]['xp']<=remaining]
  id,m,cost=max(below,key=lambda row:(row[1]['xp'],-row[2],row[0])) if below else min(usable,key=lambda row:(row[1]['xp'],row[2],row[0]))
  qty=min(available[id],max(1,remaining//m['xp']))
  selected.append(dict(id=id,quantity=qty));available[id]-=qty
  added=qty*m['xp'];gain+=added;credits+=qty*cost;remaining=max(0,remaining-added)
 expected_level=max(int(index)+1 for index,xp in table.items() if xp<=current_xp+gain)
 # One material can be selected in multiple greedy passes as the remaining XP
 # threshold changes. Send and verify one aggregate debit per material ID.
 merged={}
 for row in selected:merged[row['id']]=merged.get(row['id'],0)+row['quantity']
 selected=[dict(id=id,quantity=quantity) for id,quantity in merged.items()]
 only=next((row for row in candidates if selected and row[0]==selected[0]['id']),None)
 # Native TrainUnit consumes whole droids but caps stored XP at the final
 # level threshold. The debit still includes every quoted training item.
 return dict(kind='training',target=min(target,expected_level),expectedXp=min(current_xp+gain,max(table.values())),xpPerItem=only[1]['xp'] if only and len(selected)==1 else 0,costPerItem=only[2] if only and len(selected)==1 else 0,xpByMaterial={id:m['xp'] for id,m,_ in candidates},costByMaterial={id:cost for id,_,cost in candidates},credits=credits,materials=selected,equipment=[])

def craft_step(item,gear,materials,level,seen=()):
 if item in seen:return None
 recipe=DATA['recipes'].get(DATA['gearRecipes'].get(item,''))
 if not recipe or recipe.get('craftRequirement') or recipe.get('requiredEraLevel') or recipe.get('unlockLevel',0)>level:return None
 result=recipe['result']
 if result.get('minQuantity')!=1 or result.get('maxQuantity')!=1:return None
 credits=0;needed_materials=[];needed_gear=[]
 for c in recipe['ingredients']:
  quantity=c.get('minQuantity',0)
  if quantity<=0 or quantity!=c.get('maxQuantity'):return None
  if c['type']==11:
   if gear.get(c['id'],0)<quantity:return craft_step(c['id'],gear,materials,level,seen+(item,))
   needed_gear.append(dict(id=c['id'],quantity=quantity))
  elif c['type']==7:
   if materials.get(c['id'],0)<quantity:return None
   needed_materials.append(dict(id=c['id'],quantity=quantity))
  elif c['type']==3 and c['id']=='GRIND':credits+=quantity
  else:return None
 return dict(kind='craft',target=item,item=item,recipe=recipe['id'],credits=credits,materials=needed_materials,equipment=needed_gear)
