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
 candidates=[(id,m) for id,m in DATA['trainingMaterials'].items() if m['type']==(7 if ship else 2) and materials.get(id,0)>0]
 if not candidates:return None
 below=[(id,m) for id,m in candidates if m['xp']<=needed]
 id,m=max(below,key=lambda pair:pair[1]['xp']) if below else min(candidates,key=lambda pair:pair[1]['xp'])
 qty=min(materials[id],max(1,needed//m['xp']));unit_cost=math.ceil(f32(f32(m['xp'])*DATA['trainingMultipliers']['ship' if ship else 'character']))
 gain=qty*m['xp'];expected_level=max(int(index)+1 for index,xp in table.items() if xp<=current_xp+gain)
 return dict(kind='training',target=min(target,expected_level),expectedXp=current_xp+gain,xpPerItem=m['xp'],costPerItem=unit_cost,credits=qty*unit_cost,materials=[dict(id=id,quantity=qty)],equipment=[])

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
