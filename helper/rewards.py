"""In-memory totals from purchase credits. Debits and conversions are not added twice."""
import gzip,json,copy
from pathlib import Path
from protocol import decode,first,text
from inbox import localize,reward as bucket_reward
with gzip.open(Path(__file__).with_name('reward-catalogue.json.gz'),'rt',encoding='utf8') as f:CATALOGUE=json.load(f)
CURRENCIES={1:'Credits',2:'Crystals',4:'Ally points',8:'Galactic Conquest keycards',9:'Episode keycards',10:'Squad Arena tokens',11:'Cantina tokens',12:'Fleet Arena tokens',14:'Galactic War tokens',15:'Sim tickets',16:'Shard Shop currency',17:'Guild tokens',18:'Guild bank currency',19:'Ship building materials',20:'Raid currency Mk I',21:'Raid currency Mk II',22:'Raid currency Mk III',23:'Raid currency Mk IV',24:'Raid currency Mk V',25:'Raid currency Mk VI',26:'Raid currency Mk VII',27:'Raid currency Mk VIII',28:'Raid currency Mk IX',29:'Raid currency Mk X',30:'Raid currency Mk XI',31:'Raid currency Mk XII',32:'Territory Battle currency',33:'Season currency',34:'Territory Battle currency II',35:'Galactic Bundle currency',36:'Light Side currency',37:'Dark Side currency',38:'Galactic Challenge currency',39:'Conquest credits',40:'Datacron currency',41:'Mod reroll currency',42:'Territory Battle currency III',43:'Raid currency Mk I',44:'Raid currency Mk II',45:'Raid currency Mk III',46:'Raid currency Mk IV',47:'Galactic Legend event currency',48:'Episode currency',49:'Era currency',50:'Era upgrade currency',51:'Arena currency'}
_TOKEN_DEFINITIONS=None

def token_name(id):
 global _TOKEN_DEFINITIONS
 if _TOKEN_DEFINITIONS is None:
  with gzip.open(Path(__file__).with_name('consumable-upgrade-catalogue.json.gz'),'rt',encoding='utf8') as f:_TOKEN_DEFINITIONS=json.load(f)['tokens']
 definition=_TOKEN_DEFINITIONS.get(id,{})
 name=localize(definition.get('nameKey','')) or id
 description=localize(definition.get('descriptionKey',''))
 return name+(f' · {description}' if description else '')

def item_name(kind,id):
 if kind=='character':return CATALOGUE['units'].get(id.split(':')[0],id)
 if kind=='currency':return CURRENCIES.get(int(id),f'Currency {id}')
 definition=CATALOGUE.get(kind,{}).get(id,{})
 return localize(definition.get('nameKey','')) or id

def repeated_int32(values):
 """Strict native repeated int32 decoding, including packed signed varints."""
 numbers=[]
 for value in values:
  if type(value)==int:raw=[value]
  elif isinstance(value,bytes):
   raw=[];number=shift=0
   for byte in value:
    if shift>=70 or shift==63 and byte>1:raise ValueError('Invalid int32 varint')
    number|=(byte&127)<<shift
    if byte<128:raw.append(number);number=shift=0
    else:shift+=7
   if shift:raise ValueError('Truncated packed int32')
  else:raise ValueError('Invalid int32 field')
  for number in raw:
   if not 0<=number<2**64:raise ValueError('Invalid int32 range')
   if number>2**32-1 and number<2**64-2**31:raise ValueError('Invalid int32 sign extension')
   signed=number&0xffffffff
   numbers.append(signed if signed<2**31 else signed-2**32)
 return numbers

def merge_logged_claims(row,proofs):
 by_id={p['id']:dict(p) for p in row.get('loggedClaims',[])}
 for proof in proofs or []:
  previous=by_id.setdefault(proof['id'],dict(id=proof['id'],quantity=0,bonus=0))
  previous['quantity']=max(previous['quantity'],proof.get('quantity',0));previous['bonus']=max(previous['bonus'],proof.get('bonus',0))
 if by_id:row['loggedClaims']=list(by_id.values())

class RewardTotals:
 def __init__(self,owned=()):
  self.rows={};self.conversions={};self.owned=set(owned);self.unknown=set();self.receipts=0;self.token_instances=set()
 def receive_token(self,raw):
  if not isinstance(raw,bytes):return False
  try:token=decode(raw);instance=text(token,1);definition=text(token,3)
  except (ValueError,TypeError,IndexError):return False
  if not instance or not definition:return False
  if instance not in self.token_instances:
   self.token_instances.add(instance);self.add('Lightspeed tokens',definition,token_name(definition),1)
  return True
 def restore(self,summary):
  self.receipts=summary.get('rewardReceipts',0)
  for r in summary.get('rewards',[]):self.add(r['category'],r['id'],r['name'],r['quantity'],r.get('bonus',0),icon=r.get('icon'),logged_claims=r.get('loggedClaims'))
  for c in summary.get('conversions',[]):
   source=c['source'];converted=c['converted'];key=(source['type'],source['id'],tuple((i['type'],i['id'],i['minimum'],i['maximum']) for i in converted))
   if key in self.conversions:self.conversions[key]['count']+=c['count']
   else:self.conversions[key]=dict(c)
  self.unknown.update(summary.get('unparsedRewardFields',[]))
 def add(self,category,id,name,quantity,bonus=0,icon=None,logged_claims=None):
  if quantity<=0 and bonus<=0:return
  key=(category,str(id));r=self.rows.setdefault(key,dict(category=category,id=str(id),name=name,quantity=0,bonus=0));r['quantity']+=quantity;r['bonus']+=bonus
  if icon:r['icon']=icon
  merge_logged_claims(r,logged_claims)
 def mark_logged(self,items,log_id):
  marked=[]
  for item in items:
   proof=dict(id=log_id,quantity=item['quantity'],bonus=item.get('bonus',0));row=dict(item)
   merge_logged_claims(row,[proof]);marked.append(row)
   total=self.rows.get((item['category'],str(item['id'])))
   if total is not None:merge_logged_claims(total,[proof])
  return marked
 def receive(self,response):
  self.receipts+=1
  for raw_delta in response.get(1,[]):
   credit=decode(first(decode(raw_delta),1,b''))
   self.unknown.update(k for k in set(credit)-{1,2,4,11,13,15,16,17,18,22,33,36,39} if any(v not in (0,b'',b'\0'*8) for v in credit[k]))
   energy_icons={1:('Regular','icon_energy_pve'),3:('Fleet','icon_energy_ship_pve'),4:('Ship challenge','icon_energy_ship_pve'),5:('Cantina','icon_energy_cantina'),6:('Mod','icon_energy_mod'),7:('Conquest','icon_energy_pathofconquest')}
   for raw in credit.get(15,[]):
    try:
     bonus=decode(raw);kind=first(bonus,1,1);amount=repeated_int32([first(bonus,2)])[0]
     if kind not in energy_icons:raise ValueError('Unknown energy type')
    except (ValueError,TypeError,IndexError):self.unknown.add(15);continue
    name,icon=energy_icons[kind];self.add('Energy',str(kind),name+' energy',max(0,amount),icon=icon)
   # Native InventoryDeltaSegment: repeated int32 episode_xp=33 and
   # overcharge_point=39. These are progress credits, not inventory items.
   for tag,id,name,icon in ((33,'episode_xp','Episode XP','icon_episode_xp'),(39,'overcharge_point','Overcharge points','icon_overcharge_point')):
    try:amount=sum(n for n in repeated_int32(credit.get(tag,[])) if n>0)
    except ValueError:self.unknown.add(tag);continue
    self.add('Progress',id,name,amount,icon=icon)
   # Native ProtoMember: InventoryDeltaSegment.LightspeedToken = 36;
   # each entry is one owned token instance, not a scalar quantity.
   for raw in credit.get(36,[]):
    if not self.receive_token(raw):self.unknown.add(36)
   for raw in credit.get(16,[])+credit.get(17,[]):
    from modfarm import mod_name
    mod=decode(raw);self.add('Mods',text(mod,2),mod_name(mod),1)
   from free_rewards import numbers
   self.add('Conquest keycards','keycards','Conquest keycards',sum(n for n in numbers(credit.get(22,[])) if n>0))
   for raw in credit.get(1,[]):
    c=decode(raw);id=first(c,1,1);self.add('Currencies',id,item_name('currency',id),first(c,2),first(c,3))
   for key,kind in ((4,'material'),(13,'equipment')):
    for raw in credit.get(key,[]):
     item=decode(raw);id=text(item,1);name=item_name(kind,id)
     category='Gear' if kind=='equipment' else 'Character shards' if CATALOGUE[kind].get(id,{}).get('type')==3 or id.startswith('unitshard_') else 'Materials'
     if category=='Character shards':name+=' shards'
     self.add(category,id,name,first(item,2),first(item,3))
   for raw in credit.get(2,[]):
    unit=decode(raw);definition=text(unit,2);base=definition.split(':')[0];new=base not in self.owned;self.owned.add(base)
    name=item_name('character',definition);stars=first(unit,8)
    self.add('Characters unlocked' if new else 'Character updates',base,name+(f' ({stars}★)' if 1<=stars<=7 else ''),1)
   for raw in credit.get(11,[]):
    conversion=decode(raw);source=bucket_reward(first(conversion,2,b''));converted=[bucket_reward(x) for x in conversion.get(3,[])]
    # Conversions describe credits already included above; retain explanatory counts only.
    key=(source['type'],source['id'],tuple((c['type'],c['id'],c['minimum'],c['maximum']) for c in converted))
    if key not in self.conversions:
     source['name']=item_name('character',source['id']) if source['type']==2 else source['name']
     for c in converted:
      if c['type']==7:c['name']=item_name('material',c['id'])
     self.conversions[key]=dict(source=source,converted=converted,count=0)
    self.conversions[key]['count']+=1
 def receive_inventory_delta(self,before,after):
  """Use the authoritative before/after account inventory when a receipt omits reward rows."""
  from protocol import decode,first,text
  def quantities(initial,bucket,id_field=1,quantity_field=2):
   inventory=decode(first(initial,5,b''));values={}
   for raw in inventory.get(bucket,[]):
    item=decode(raw);id=text(item,id_field) if bucket!=9 else str(first(item,id_field))
    if not id:continue
    values[id]=values.get(id,0)+first(item,quantity_field)+first(item,3)
   return values
  before_currencies=quantities(before,9);after_currencies=quantities(after,9)
  for id,total in after_currencies.items():
   delta=total-before_currencies.get(id,0)
   if delta>0:self.add('Currencies',id,item_name('currency',id),delta)
  before_materials=quantities(before,5);after_materials=quantities(after,5)
  for id,total in after_materials.items():
   delta=total-before_materials.get(id,0)
   if delta<=0:continue
   category='Character shards' if CATALOGUE['material'].get(id,{}).get('type')==3 or id.startswith('unitshard_') else 'Materials'
   name=item_name('material',id)+(' shards' if category=='Character shards' else '')
   self.add(category,id,name,delta)
  before_gear=quantities(before,10);after_gear=quantities(after,10)
  for id,total in after_gear.items():
   delta=total-before_gear.get(id,0)
   if delta>0:self.add('Gear',id,item_name('equipment',id),delta)
  before_units={text(decode(raw),2).split(':')[0] for raw in decode(first(before,5,b'')).get(1,[])}
  after_units={text(decode(raw),2).split(':')[0] for raw in decode(first(after,5,b'')).get(1,[])}
  for base in sorted(after_units-before_units):self.add('Characters unlocked',base,item_name('character',base),1)
  before_tokens={text(decode(raw),1) for raw in decode(first(before,5,b'')).get(14,[])}
  for raw in decode(first(after,5,b'')).get(14,[]):
   if text(decode(raw),1) not in before_tokens:self.receive_token(raw)
 def snapshot(self):
  return dict(rewards=[copy.deepcopy(r) for r in sorted(self.rows.values(),key=lambda r:(r['category'],r['name']))],conversions=[dict(c) for c in self.conversions.values()],rewardReceipts=self.receipts,unparsedRewardFields=sorted(self.unknown))
