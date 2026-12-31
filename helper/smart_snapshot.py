"""Run-local account state from native replies and deterministic accepted actions.

Wire tags come from the recovered 0.41.1 ProtoOutput declarations. No state is
published as a full snapshot until reconciliation. Smart uses one initial read
and one final read, with bounded checkpoints for newly unlocked content and
post-final Episode reward claims. Uninterpretable writes end that run before more mutations.
The older bounded-refresh scope remains available to standalone callers.
"""
import copy,functools,time,uuid,sys,importlib,json,math
from pathlib import Path
import snapshot_policy
importlib.reload(snapshot_policy)
from snapshot_policy import expected_final_snapshots
from protocol import decode,first,text,field,profile_from_initial,account_snapshot,native_session,finish_snapshot
from receipt_state import has_unknown,verify_resources
import smart_conquest_updates as conquest_updates
import smart_territory_updates as territory_updates
import smart_dynamic_updates as misc_updates
import smart_episode_updates as episode_updates
import smart_calendar_updates as calendar_updates
import smart_daily_finalization as daily_finalization
import smart_episode_finalization as episode_finalization
import cantina_event_records
import energy_bonus_projection as energy_bonus
import smart_reset_periods as reset_periods
import smart_inventory_entry as inventory_entry
# The idle feature loader refreshes this owner module; refresh its adapters
# too so an existing linked Session gets the same implementation as new ones.
importlib.reload(conquest_updates);importlib.reload(territory_updates);importlib.reload(misc_updates);importlib.reload(energy_bonus);importlib.reload(reset_periods)
importlib.reload(episode_updates)
importlib.reload(calendar_updates)
importlib.reload(daily_finalization)
importlib.reload(episode_finalization)
importlib.reload(cantina_event_records)
importlib.reload(inventory_entry)

# service, method -> inventory delta fields, Player field, allowed reply fields
REPLIES={
 ('SagaRpc','ClaimTotalEraLevelReward'):((1,),None,{1}),
 ('SagaRpc','UpdateOverchargeStatGroups'):((),None,{1}),
 ('StoreRpc','ResetDailyActionCap'):((2,),None,{2}),
 ('StoreRpc','RefreshEnergy'):((3,),2,{2,3}),
 ('StoreRpc','BuyItem'):((1,),8,{1,2,5,6,7,8,9,10,11,12,14}),
 ('StoreRpc','BuyShipmentItem'):((1,),None,{1}),
 ('ChallengeRpc','ClaimChallenge'):((1,),2,{1,2}),
 ('SagaRpc','ClaimQuestsAndHeadlines'):((1,),2,{1,2}),
 ('PlayerRpc','ClaimEnergyReward'):((),1,{1}),
 ('BattleRpc','BattleStart'):((2,),5,{1,2,5,7}),
 ('BattleRpc','BattleFinish'):((1,),4,{1,2,4,7,8,9,12,13,14,15,16,17,22,23,24,25,26,27}),
 ('CraftingRpc','Craft'):((1,),None,{1}),
 ('CraftingRpc','CraftConversionItem'):((1,),None,{1}),
}
for _method in ('SlotEquipment','TierUpUnit','PromoteRelic','PromoteUnit'):
 REPLIES['UnitRpc',_method]=((1,),None,{1})
REPLIES['UnitRpc','TrainUnit']=((24,),None,{24})
REPLIES['CraftingRpc','CraftSkill']=((1,),None,{1})
REPLIES.update(territory_updates.REPLIES)
for _pair,_allowed in conquest_updates.ALLOWED_FIELDS.items():
 REPLIES[_pair]=((1,) if _pair[1]=='ClaimImmediateReward' else (3,) if _pair[1]=='UpdateArtifact' else (),4 if _pair[1]=='UpdateArtifact' else None,_allowed)
REPLIES.update({
 ('BattleRpc','RedeemGrindTicketsMulti'):((2,),3,{2,3,4}),
 ('PlayerRpc','UpdateInbox'):((1,),5,{1,5}),
 ('PlayerRpc','ClaimDailyReward'):((1,3),2,{1,2,3}),
 ('SagaRpc','ClaimEpisodeTrackReward'):((1,),None,{1}),
 ('BattleRpc','ClaimWarChest'):((2,),3,{2,3,4}),
 ('BattleRpc','ResetWar'):((1,),None,{1,2}),
 ('GuildRpc','ClaimImmediateReward'):((1,),None,{1}),
 ('DatacronRpc','UpgradeDatacron'):((1,),None,{1}),
 ('LightspeedTokenRpc','ApplyLightspeedToken'):((1,),None,{1}),
 ('SagaRpc','LevelUpEraUnit'):((1,),None,{1,2}),
 ('SagaRpc','EraArenaDailyReward'):((1,),None,{1,2,3}),
 ('GuildRpc','GetExchangeDonationRequests'):((1,),None,{1}),
 ('GuildRpc','DonateToExchangeDonationRequest'):((1,),None,{1}),
})
for _method in ('CraftSkill','PurchaseAbilityUnlock'):
 REPLIES['UnitRpc',_method]=((1,),None,{1})
for _method in ('UpdateMods','SellMod','LevelMod','BatchLevelMod','PromoteMod','TierMod','OverclockMod','RevealAllSecondaries'):
 REPLIES['StatModRpc',_method]=((1,),None,{1})

class LocalStateUnavailable(RuntimeError):pass

with Path(__file__).with_name('loaned-era-level-catalogue.json').open(encoding='utf8') as _era_source:
 LOANED_ERA_LEVELS=json.load(_era_source)['eras']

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

def encode(record):return b''.join(field(k,v) for k,values in record.items() for v in values)

def refill_count(initial,kind,now):
 from farming import REFILL_CAPS
 from free_rewards import seconds
 rows=[decode(r) for r in initial.get(33,[]) if text(decode(r),1)==REFILL_CAPS[kind]]
 if len(rows)>1:raise ValueError('Daily refill count is ambiguous')
 row=rows[0] if rows else {}
 count=first(row,3);expiry=first(row,4);flag=first(row,5,1)
 if any(type(v) is not int or v<0 for v in (count,expiry,flag)) or flag not in (0,1):raise ValueError('Daily refill count is malformed')
 return count if not flag or seconds(expiry)>now else 0


def mission_cost(identifier,count):
 from activities import MISSIONS,ENERGY_IDS,mission_key
 mission=MISSIONS.get(mission_key(decode(identifier)),{})
 costs=mission.get('cost',[])
 if mission.get('conditionalCost') or len(costs)!=1:return None
 row=costs[0];kind=ENERGY_IDS.get(row.get('id'));amount=row.get('minQuantity',0)
 if not kind or row.get('type')!=8 or amount<=0 or amount!=row.get('maxQuantity') or type(count)!=int or count<1:return None
 return kind,amount*count

def reserve_mission_energy(initial,identifier,count,now):
 cost=mission_cost(identifier,count)
 if cost is None:raise ValueError('Mission energy cost is unavailable locally')
 reserve_energy(initial,*cost,now)

def reserve_energy(initial,kind,amount,now):
 from protocol import energy_snapshot
 player=decode(first(initial,2,b''));rows=player.get(4,[])
 energy=next((decode(r) for r in rows if first(decode(r),1,1)==kind),None)
 if energy is None:raise ValueError('Mission energy record is missing')
 remaining=energy_snapshot(encode(energy),now)['current']-amount
 if remaining<0:raise ValueError('Mission energy would become negative')
 maximum=first(energy,3);energy[6]=[max(0,remaining-maximum)]
 energy[2]=[int(now)+max(0,maximum-remaining)*first(energy,4)]
 player[4]=upsert(rows,[encode(energy)],key=lambda r:first(r,1,1));initial[2]=[encode(player)]


def levelup_energy_debits(pair,request,initial):
 """Fixed energy costs for reconciling explicit level-up bonus receipts."""
 costs={}
 if pair==('BattleRpc','RedeemGrindTicketsMulti'):
  for raw in request.get(1,[]):
   entry=decode(raw);identifier=first(entry,1,b'');cost=mission_cost(identifier,first(entry,2,1)) if identifier else None
   if cost is None:raise ValueError('Level-up mission energy debit is unavailable')
   costs[cost[0]]=costs.get(cost[0],0)+cost[1]
 elif pair==('BattleRpc','BattleStart') and first(request,7,1) not in (2,3,9,11,12):
  identifier=first(request,1,b'');cost=mission_cost(identifier,1) if identifier else None
  if cost is None and first(request,7,1)==10:cost=conquest_updates.cost(initial,request)
  if cost is None:raise ValueError('Level-up battle energy debit is unavailable')
  costs[cost[0]]=cost[1]
 return costs

def merge_war_status(initial,updates):
 rows=initial.get(35,[])
 for raw in updates:
  update=decode(raw);identity=text(update,1)
  war=next((decode(r) for r in rows if text(decode(r),1)==identity),None)
  if war is None:raise ValueError('Unknown Galactic War state')
  if update.get(3):
   nodes=[]
   for value in update[3]:
    status=decode(value);node_id=text(status,1)
    if not node_id or has_unknown(status,{1,2,3}):raise ValueError('Unsupported Galactic War node update')
    node=next((decode(r) for r in war.get(2,[]) if text(decode(r),1)==node_id),{1:[node_id.encode()]})
    # WarStatus contains WarNodeStatusUpdate, not full WarNode records:
    # status is update2 -> node3; new_opponent is update3 -> node6.
    state=first(status,2,1)
    if type(state) is not int or not 1<=state<=5:raise ValueError('Invalid Galactic War node status')
    node[3]=[state]
    if 3 in status:node[6]=status[3]
    nodes.append(encode(node))
   war[2]=upsert(war.get(2,[]),nodes)
  if update.get(2):war[3]=upsert(war.get(3,[]),update[2])
  if 4 in update:war[7]=update[4]
  rows=upsert(rows,[encode(war)])
 initial[35]=rows

def upsert(rows,updates,key=lambda row:text(row,1),removed=()):
 # Native snapshots may retain historical/default records with duplicate or
 # empty keys. An update for one ID does not authorize rewriting that table.
 # Preserve unrelated bytes; collapse only a specifically replaced identity.
 replacements={}
 for raw in updates:
  identity=key(decode(raw))
  if identity in ('',b''):raise ValueError('Missing native update identity')
  if identity in replacements:
   if replacements[identity]==raw:continue # Repeated identical native snapshots are idempotent.
   raise ValueError('Conflicting duplicate native update identity')
  replacements[identity]=raw
 removed=set(removed);seen=set();result=[]
 for raw in rows:
  identity=key(decode(raw))
  if identity in removed:continue
  if identity not in replacements:result.append(raw)
  elif identity not in seen:result.append(replacements[identity]);seen.add(identity)
 result.extend(raw for identity,raw in replacements.items() if identity not in seen and identity not in removed)
 return result

def player_update(initial,raw,allow_level_change=False):
 old=decode(first(initial,2,b''));new=decode(raw)
 if 19 in new and first(new,19)!=first(old,19):raise ValueError('Account identity changed')
 if not allow_level_change and first(new,3) and first(new,3)!=first(old,3):raise ValueError('Player level changed')
 for tag,values in new.items():
  if tag in (4,34):old[tag]=upsert(old.get(tag,[]),values,key=lambda row:first(row,1,1))
  else:old[tag]=values
 initial[2]=[encode(old)]

def _unpack_rolls(data):
 # A repeated int64 can be encoded as one packed stream or separate varints.
 # Keep every value including zero, and reject truncation and uint64 overflow.
 value=shift=0
 for byte in data:
  if shift>63 or shift==63 and byte>1:raise ValueError('Invalid overflow mod roll')
  value|=(byte&127)<<shift
  if byte<128:
   yield value
   value=shift=0
  else:shift+=7
 if shift:raise ValueError('Truncated overflow mod roll')

def _mod_signature(raw):
 """Validate and compare every native StatMod field, independent of tag order."""
 schemas={
  'mod':({1,2,4,5,9,10,11,12,13,14,15,16,17,18},{9:'currency',10:'currency',12:'modstat',13:'modstat',15:'currency',17:'bucket'}),
  'currency':({1,2,3},{}),
  'modstat':({2,3,4,5,6,7},{2:'stat'}),
  'stat':({3,5,6,7,8},{}),
  'bucket':({1,2,4,5,6,7,8,9,10,11},{7:'mod'}),
 }
 # Recovered DefaultValue attributes. Signed int64 -1 is decoded from its
 # ten-byte protobuf varint as uint64 max; explicit 0 remains meaningful.
 defaults={'mod':{5:1},'currency':{1:1},'modstat':{},'stat':{3:1,7:2**64-1},'bucket':{2:1,6:1}}
 repeated={'mod':{13},'modstat':{3,7}}
 strings={'mod':{1,2},'modstat':{3},'bucket':{1}}
 def signature(data,kind,depth=0):
  if depth>8:raise ValueError('Nested overflow mod exceeds native shape')
  row=decode(data);allowed,nested=schemas[kind]
  if has_unknown(row,allowed):raise ValueError('Unsupported overflow mod '+kind+' fields')
  if kind=='mod':
   if not text(row,1) or not text(row,2):raise ValueError('Missing overflow mod identity or definition')
   if not 1<=first(row,4)<=15 or first(row,5,1) not in (1,2,3,4,5):raise ValueError('Invalid overflow mod level or tier')
  values=[]
  for tag,entries in sorted(row.items()):
   if tag not in allowed:continue # Explicit native unknown defaults have no value.
   many=tag in repeated.get(kind,set())
   if not many and len(entries)!=1:raise ValueError('Duplicate overflow mod scalar field')
   normalized=[]
   for value in entries:
    if tag in nested:
     normalized.append(signature(value,nested[tag],depth+1));continue
    if tag in strings.get(kind,set()):
     if not isinstance(value,bytes):raise ValueError('Invalid overflow mod string field')
     if not many and value==b'':continue
    else:
     if kind=='modstat' and tag==7 and isinstance(value,bytes):
      normalized.extend(_unpack_rolls(value));continue
     if type(value) is not int:raise ValueError('Invalid overflow mod numeric field')
     if not many and value==defaults.get(kind,{}).get(tag,0):continue
    normalized.append(value)
   # Secondary stats are keyed by stat type. Order can differ between the
   # grant and mail. Preserve duplicates and the roll sequence of each stat.
   if kind=='mod' and tag==13:normalized.sort(key=repr)
   if normalized:values.append((tag,tuple(normalized)))
  return tuple(values)
 return signature(raw,'mod')

def _owned_mod_records(initial):
 inventory=decode(first(initial,5,b''));rows=list(inventory.get(13,[]))
 for raw in inventory.get(1,[]):rows.extend(decode(raw).get(21,[]))
 return rows

def _held_and_mail_mods(initial):
 """Read native owned and inbox containers; overflow itself is not inventory."""
 rows=_owned_mod_records(initial)
 for raw in decode(first(initial,16,b'')).get(1,[]):
  message=decode(raw);rows.extend(message.get(20,[]))
  for attachment in message.get(7,[]):
   bucket=decode(attachment)
   if first(bucket,2)==15 and first(bucket,7,b''):rows.append(first(bucket,7))
 return rows

def mod_storage(initial):
 """Inventory and mailbox totals for the current account, without mod IDs."""
 inventory=decode(first(initial,5,b''))
 stored=len(inventory.get(13,[]))
 mail=[]
 for raw in decode(first(initial,16,b'')).get(1,[]):
  message=decode(raw);mail.extend(message.get(20,[]))
  for raw_bucket in message.get(7,[]):
   bucket=decode(raw_bucket)
   if first(bucket,2)==15 and first(bucket,7,b''):mail.append(first(bucket,7))
 ids=[text(decode(raw),1) for raw in mail]
 return dict(stored=stored,mailbox=len(set(ids)-{''})+ids.count(''))

def _delivery_differences(expected,candidates):
 try:wanted=dict(_mod_signature(expected))
 except (ValueError,TypeError,KeyError,IndexError):return ['invalid receipt']
 best=['invalid delivery']
 for raw in candidates:
  try:actual=dict(_mod_signature(raw))
  except (ValueError,TypeError,KeyError,IndexError):continue
  differences=[str(tag) for tag in sorted(wanted.keys()|actual.keys()) if wanted.get(tag)!=actual.get(tag)]
  if not differences:return []
  if best==['invalid delivery'] or len(differences)<len(best):best=differences
 return best

def apply_loaned_era_level_credit(initial,values,now):
 """Native0.41.1 InventoryDeltaHelper0x1884BF0 / EraStatusDO0x1AC1070.

 Credit38 sums signed int32 levels only for the current active Era, then adds
 and upper-clamps EraStatus5 to its definition's max. There is no lower clamp.
 No current status / an inactive Era is a native no-op; debit38 is not applied.
 """
 amounts=repeated_int32(values)
 if not amounts:return
 records=initial.get(84,[])
 if not records:return
 if len(records)!=1:raise ValueError('Ambiguous current Era status')
 status=decode(records[0])
 if not status:return
 identity=text(status,1);definition=LOANED_ERA_LEVELS.get(identity)
 if len(status.get(1,[]))!=1 or definition is None:raise ValueError('Loaned Era level credit has no known Era definition')
 if type(now) not in (int,float) or not math.isfinite(now):raise ValueError('Loaned Era level credit needs the native server time')
 start=definition['startTimeMs']/1000;end=definition['endTimeMs']/1000;maximum=definition['maxLoanedUnitEraLevel']
 if not start<=now<end:return
 levels=repeated_int32(status.get(5,[0]))
 if len(levels)!=1:raise ValueError('Ambiguous loaned Era level')
 amount=0
 for value in amounts:
  amount+=value
  if not -2**31<=amount<2**31:raise ValueError('Loaned Era level credit sum exceeds int32')
 level=levels[0]+amount
 if not -2**31<=level<2**31:raise ValueError('Loaned Era level addition exceeds int32')
 # protocol.decode retains two's-complement varints as unsigned wire values.
 status[5]=[min(level,maximum)&(2**64-1)];initial[84]=[encode(status)]


def inventory_delta(initial,raw,allow_unlocks=False,mod_overflow=None,now=None):
 delta=decode(raw)
 if has_unknown(delta,{1,2,4,6}):raise ValueError('Unknown inventory delta')
 inventory=decode(first(initial,5,b''));bonuses={};owned={text(decode(r),1) for r in inventory.get(1,[])}
 # Debit old instances before replacing them with updated unit records.
 for tag,sign in ((2,-1),(1,1)):
  for raw_part in delta.get(tag,[]):
   part=decode(raw_part)
   allowed={1,2,4,11,13,15,16,17,18,19,20,22,23,24,26,30,33,36,38,39}
   if has_unknown(part,allowed):raise ValueError('Unsupported inventory segment fields '+str([k for k,v in part.items() if has_unknown({k:v},allowed)]))
   if 22 in part:
    if sign<0:raise ValueError('Unsupported Conquest keycard removal')
    conquest_updates.point_credit(initial,part[22])
   for source in (23,24):
    if part.get(source):
     if sign<0:raise ValueError('Unsupported Conquest reward item removal')
     conquest_updates.item_credit(initial,source,part[source])
   if 38 in part:
    if sign>0:apply_loaned_era_level_credit(initial,part[38],now)
    else:repeated_int32(part[38]) # Native ProcessDebit never applies this field.
   for source,target in ((19,54),(20,59),(30,77)):
    if sign<0 and part.get(source):raise ValueError('Unsupported account item removal')
    if part.get(source):initial[target]=upsert(initial.get(target,[]),part[source])
   for source,target,amount_tag in ((33,83,2),(39,84,7)):
    if part.get(source):
     amounts=repeated_int32(part[source])
     if any(amount<0 for amount in amounts):raise ValueError('Negative progress credit')
     status=decode(first(initial,target,b''))
     if not text(status,1):raise ValueError('Progress credit has no matching active status')
     amount=first(status,amount_tag)+sign*sum(amounts)
     if amount<0:raise ValueError('Negative local progress balance')
     status[amount_tag]=[amount];initial[target]=[encode(status)]
   for value in part.get(26,[]):
    if sign<0:raise ValueError('Unsupported calendar removal')
    update=decode(value);rows=initial.get(20,[]);identity=text(update,1)
    calendar=next((decode(r) for r in rows if text(decode(r),9)==identity),None)
    if calendar is None:calendar=calendar_updates.create(update)
    for source,target in ((2,3),(3,4),(4,5),(5,6),(6,8),(7,19)):
     if source in update:calendar[target]=update[source]
    initial[20]=upsert(rows,[encode(calendar)],key=lambda r:text(r,9))
   for source,target,currency in ((1,9,True),(4,5,False),(13,10,False)):
    key=(lambda row:first(row,1,1)) if currency else (lambda row:text(row,1))
    rows={key(decode(r)):decode(r) for r in inventory.get(target,[])}
    for value in part.get(source,[]):
     item=decode(value);identity=key(item)
     if identity in ('',b'') or has_unknown(item,{1,2,3}):raise ValueError('Unsupported inventory item')
     amounts={tag:first(item,tag) for tag in (2,3)}
     if any(type(amount)!=int or not 0<=amount<2**53 for amount in amounts.values()):raise ValueError('Invalid resource amount')
     # A free purchase can explicitly debit FREE currency with quantity 0.
     # Such a no-op must not invent a wallet/material/gear row that the final
     # native account omits. Preserve any existing zero-balance records.
     if identity not in rows and not amounts[2]:continue
     row=rows.setdefault(identity,{1:[identity if currency else identity.encode()]})
     # Quantity already includes any event bonus. Field 3 annotates the
     # receipt for reward presentation; native held inventory does not accrue
     # it as another persistent balance. Keep the actual starting row intact.
     for amount_tag,amount in ((2,amounts[2]),):
      total=first(row,amount_tag)+sign*amount
      if total<0:raise ValueError('Negative local resource balance')
      if amount or amount_tag in row:row[amount_tag]=[total]
    inventory[target]=[encode(row) for row in rows.values()]
   for source,target in ((2,1),(16,13),(36,14)):
    rows={text(decode(r),1):r for r in inventory.get(target,[])}
    for value in part.get(source,[]):
     item=decode(value);identity=text(item,1)
     if not identity:raise ValueError('Missing instance identity')
     if source==16 and sign>0:
      # StatMod credits also update an already-equipped mod (LevelMod,
      # slicing, etc.). Retain its owner instead of manufacturing a second
      # unequipped copy of the same identity in Inventory.statMod.
      owners=[]
      for unit_index,raw_unit in enumerate(inventory.get(1,[])):
       unit=decode(raw_unit)
       for mod_index,raw_mod in enumerate(unit.get(21,[])):
        if text(decode(raw_mod),1)==identity:owners.append((unit_index,unit,mod_index,raw_mod))
      if owners:
       if len(owners)!=1 or identity in rows:raise ValueError('Ambiguous credited mod ownership')
       unit_index,unit,mod_index,old=owners[0]
       _mod_signature(value);unit[21][mod_index]=value
       inventory[1][unit_index]=encode(unit)
       if mod_overflow is not None and identity in mod_overflow:mod_overflow[identity]=value
       continue
     if target==1 and sign>0:
      if not allow_unlocks and identity not in owned:raise ValueError('New unit unlock needs a full snapshot')
      if not text(item,2) or not first(item,9):raise ValueError('Incomplete unit update')
      if mod_overflow is not None:
       for returned_mod in item.get(21,[]):
        mod_id=text(decode(returned_mod),1)
        if mod_id in mod_overflow:
         _mod_signature(returned_mod);mod_overflow[mod_id]=returned_mod
     if sign<0:rows.pop(identity,None)
     else:rows[identity]=value
     if target==13 and sign>0 and mod_overflow is not None and identity in mod_overflow:
      _mod_signature(value);mod_overflow[identity]=value
    inventory[target]=list(rows.values())
   if part.get(17):
    if sign<0:raise ValueError('Unsupported overflow mod debit')
    if mod_overflow is None:raise ValueError('Overflow mods require a tracked delivery ledger')
    owned_mods={text(decode(value),1) for value in inventory.get(13,[])}
    for unit in inventory.get(1,[]):owned_mods.update(text(decode(value),1) for value in decode(unit).get(21,[]))
    for value in part[17]:
     _mod_signature(value);identity=text(decode(value),1)
     if identity in mod_overflow or identity in owned_mods:raise ValueError('Duplicate overflow mod identity')
     # Native field17 is mailbox overflow. Do not invent a mail identifier,
     # make the mod equippable, or consume a regular inventory storage slot.
     mod_overflow[identity]=value
   for value in part.get(15,[]):
    bonus=decode(value);kind=first(bonus,1,1);amount=first(bonus,2)
    if type(amount)!=int or not 0<=amount<=100000:raise ValueError('Unsupported energy bonus')
    bonuses[kind]=bonuses.get(kind,0)+sign*amount
 initial[5]=[encode(inventory)]
 return bonuses

def merge_era_status(initial,returned):
 status=decode(first(initial,84,b''))
 if text(status,1) and text(returned,1) and text(status,1)!=text(returned,1):raise ValueError('Active Era changed')
 returned=copy.deepcopy(returned)
 for tag in (3,8):
  if tag in returned:returned[tag]=upsert(status.get(tag,[]),returned[tag])
 status.update(returned);initial[84]=[encode(status)]

def campaign_status_message_shape(raw):
 """Distinguish a status's nested identifier from an identifier's plain ID.

 A default-HIDDEN status may contain only field1, just like a message-set
 wrapper. Its child is a CampaignElementIdentifier; a wrapper's child is a
 CampaignStatusUpdateMessage with one more protobuf nesting level.
 """
 try:
  status=decode(raw);identifier=decode(first(status,1,b''))
  if not text(identifier,1) or has_unknown(identifier,{1,2,3,4,5}):return False
  return all(len(values)==1 and all(isinstance(value,bytes) if tag!=4 else type(value) is int for value in values) for tag,values in identifier.items())
 except (ValueError,TypeError,IndexError,UnicodeError):return False

def contextual_message_groups(initial,update):
 """ContextualMessageInterceptor1584770: append groups, then remove IDs.

 InitialDataResponse17 is the same active-message table populated by
 PlayerService19863D0. These records schedule dialogs/tutorial presentation;
 nested message bytes are retained without executing their UI actions.
 """
 if has_unknown(update,{1,2}):raise ValueError('Unsupported contextual-message group-set fields')
 def identity(raw):
  if not isinstance(raw,bytes) or not raw:raise ValueError('Missing contextual-message group identity')
  try:return raw.decode('utf8')
  except UnicodeError:raise ValueError('Invalid contextual-message group identity') from None
 added=[]
 for raw in update.get(1,[]):
  if not isinstance(raw,bytes):raise ValueError('Invalid contextual-message group record')
  group=decode(raw)
  if has_unknown(group,{1,2,3,4,5,6,7,8}):raise ValueError('Unsupported contextual-message group fields')
  for tag,values in group.items():
   if tag not in {1,2,3,4,5,6,7,8}:continue
   if tag!=3 and len(values)!=1:raise ValueError('Ambiguous contextual-message group field')
   if tag in {1,2,3}:
    if any(not isinstance(value,bytes) for value in values):raise ValueError('Invalid contextual-message group text or message')
   elif any(type(value) is not int or not 0<=value<2**64 for value in values):raise ValueError('Invalid contextual-message group scalar')
   if tag in {5,8} and values[0] not in (0,1):raise ValueError('Invalid contextual-message group flag')
  identity(first(group,1,b''));added.append(raw)
 removed={identity(raw) for raw in update.get(2,[])}
 # The native domain uses AddRange, not replacement by group ID. Removing
 # a group afterwards removes every matching entry, including a new one.
 if added or removed:
  rows=list(initial.get(17,[]))+added
  initial[17]=[raw for raw in rows if text(decode(raw),1) not in removed]

def dynamic_updates(initial,messages):
 """Apply native push records in order, after the RPC's inventory receipt."""
 kinds=set()
 for raw in messages:
  message=decode(raw);kind=first(message,2,1);data=first(message,3,b'')
  campaign_set=False
  if isinstance(kind,bytes):
   kind=kind.decode().replace('_','').upper()
   campaign_set=kind=='CAMPAIGNSTATUSUPDATEMESSAGESET'
   # Native enum names and the live service's corresponding update-message
   # aliases identify the same wire handlers. Keep this list explicit so a
   # newly introduced state update cannot silently fall into another handler.
   kind={'CONTEXTUALMESSAGE':1,'CONTEXTUALMESSAGEGROUPSET':1,'CAMPAIGNSTATUSUPDATE':2,'CAMPAIGNSTATUSUPDATEMESSAGESET':2,'STOREUPDATE':3,'STOREDYNAMICUPDATE':3,'INBOXUPDATE':4,
         'CHALLENGEUPDATE':7,'DAILYACTIONCAPSTATUS':9,'DAILYACTIONCAPSTATUSUPDATE':9,
         'COOLDOWNSTATUS':10,'COOLDOWNSTATUSUPDATE':10,'CONQUESTPREVIEWINFO':13,'CONQUESTDYNAMICPREVIEW':13,
         'GAMEEVENTUPDATE':5,'GAMEEVENTUPDATEMESSAGESET':5,'SEASONSTATUSUPDATE':12,
         'PLAYERRATING':14,'TERRITORYDEFENSESUPDATE':15,'DEFENSESZONECAPACITYUPDATE':15,
         'DATACRONSETEXPIRED':16,'DATACRONSETEXPIRATIONUPDATE':16,
         'PLAYERUPDATE':11,'EPISODESTATUS':17,'EPISODESTATUSUPDATE':17,'ERASTATUSUPDATE':19,'OVERVIEWDATA':20}.get(kind,int(kind) if kind.isdigit() else kind)
  kinds.add(kind);update=decode(data)
  if kind==13:continue # Presentation-only encounter preview.
  if kind==1:contextual_message_groups(initial,update)
  elif kind==7:
   initial[21]=upsert(initial.get(21,[]),update.get(1,[]),removed=[r.decode() for r in update.get(3,[])])
   if 2 in update:initial[22]=update[2]
  elif kind in (9,10):
   target=33 if kind==9 else 31
   initial[target]=upsert(initial.get(target,[]),update.get(1,[]))
  elif kind==2:
   campaign_set=campaign_set or set(update)<={1} and (not update or all(campaign_status_message_shape(raw) for raw in update.get(1,[])))
   updates=update.get(1,[]) if campaign_set else [data]
   if campaign_set and has_unknown(update,{1}):raise ValueError('Unsupported campaign update set fields')
   initial[62]=upsert(initial.get(62,[]),updates,key=lambda r:first(r,1,b''))
  elif kind==11:
   # PlayerUpdate is Guild membership metadata, distinct from native Player.
   # An unchanged membership has no resource/quest effect. A changed Guild
   # requires a fresh full Guild roster and therefore ends this run.
   if has_unknown(update,{1,2,3}):raise ValueError('Unsupported player membership update fields '+str([k for k,v in update.items() if has_unknown({k:v},{1,2,3})]))
   guild=decode(first(initial,40,b''));profile=decode(first(guild,1,b''))
   if 1 in update and text(update,1)!=text(profile,1):raise ValueError('Guild membership changed')
   if 3 in update:profile[21]=update[3];guild[1]=[encode(profile)];initial[40]=[encode(guild)]
  elif kind==20:
   if has_unknown(update,{1,2,3,4,5,6}):raise ValueError('Unsupported overview update fields')
   overview=decode(first(initial,87,b''));overview.update(update);initial[87]=[encode(overview)]
  elif kind==4:
   inbox=decode(first(initial,16,b''));inbox[1]=upsert(inbox.get(1,[]),update.get(1,[]),removed=[r.decode() for r in update.get(2,[])])
   initial[16]=[encode(inbox)]
  elif kind==3:
   if has_unknown(update,{1,2,10,11,13}):raise ValueError('Unsupported store update')
   store=decode(first(initial,18,b''));store[1]=upsert(store.get(1,[]),update.get(1,[]),removed=[r.decode() for r in update.get(2,[])])
   store[10]=upsert(store.get(10,[]),update.get(13,[]),key=lambda r:first(r,1,2))
   initial[18]=[encode(store)]
   if update.get(10) or update.get(11):initial[36]=upsert(initial.get(36,[]),update.get(10,[]),removed=[r.decode() for r in update.get(11,[])])
  elif kind==17:episode_updates.apply(initial,data)
  elif kind==19:merge_era_status(initial,update)
  elif misc_updates.apply(initial,kind,update):pass
  else:raise ValueError('Unsupported dynamic state update '+str(kind))
 return kinds

def track_mods(session,identities):
 local=getattr(session,'_smart_snapshot',None)
 if local is not None and hasattr(local,'reviewed_mod_ids'):
  local.reviewed_mod_ids.update(identities)


def _check_reviewed_mods(expected,actual,identities,issue):
 """Project only receipt-backed changes. Recheck every touched owner and record."""
 from modmanage import inventory
 try:
  before=inventory(expected);after=inventory(actual);valid=True
  for identity in identities:
   if (identity in before)!=(identity in after):
    issue('modReview','presence',identity in before,identity in after);valid=False
   elif identity in before:
    old,old_owner=before[identity];new,new_owner=after[identity]
    if old_owner!=new_owner:
     issue('modReview','ownerMatches',True,False);valid=False
    if _mod_signature(encode(old))!=_mod_signature(encode(new)):
     issue('modReview','recordMatches',True,False);valid=False
  return valid
 except (ValueError,TypeError,KeyError,IndexError):
  issue('modReview','recordReadable',True,False)
  return False


def report_mods(session,local,profile,result,reconciled):
 if not getattr(local,'mod_cleanup_requested',False):return
 stages=[result.get('details',{}).get(label,{}) for label in ('Stored and mailbox mods','New mods and newly eligible slots')]
 summary={key:sum(row.get(key,0) for row in stages) for key in
          ('modsEquipped','sold','fiveDotSold','statsRevealed','revealSteps','creditsSpent','creditsGained','mailClaimed','keptAfterReview')}
 summary['verified']=bool(reconciled and local.valid and not local.dirty and not profile.get('pendingReconciliation')
                          and not result.get('reconciliationNeeded') and not result.get('accountUnavailable')
                          and not any(row.get('error') or row.get('skipped') for row in stages) and 'stored' in stages[0])
 if summary['verified']:
  import inbox,modmanage
  counts=modmanage.storage_summary(session._initial,profile)
  profile['modStorage']=counts
  summary.update(stored=counts['stored'],mailbox=counts['mailbox'],storageTarget=inbox.MOD_TARGET,
                 spaceNeeded=max(0,counts['stored']+counts['mailbox']-inbox.MOD_TARGET))
 result['modSummary']=summary


class LocalSnapshot:
 def __init__(self,session,end_only=False):
  self.session=session;self.profile=None;self.valid=False;self.dirty=False;self.serial=0;self.started=0;self.revision=uuid.uuid4().hex
  self.stats=dict(remoteSnapshots=0,localUpdates=0,localReads=0,fallbacks=0)
  self.quest_expectation={};self.write_attempted=False
  self.end_only=end_only;self.stop_reason=None;self.battle_identifier=None
  self.crystals_spent=0;self._mod_overflow={};self.reviewed_mod_ids=set()
  self.daily_period=None;self.daily_reset_reached=False;self.period_rollover=None;self.run_report=None;self.daily_reset_partial=None;self._resynced_final=False
 def overflow_mods(self):
  """Receipt-backed pending deliveries, separate from owned/equippable mods."""
  owned={text(decode(raw),1) for raw in _owned_mod_records(self.session._initial)}
  return [decode(raw) for identity,raw in self._mod_overflow.items() if identity not in owned]
 def unavailable(self,reason):
  self.valid=False;self.stop_reason=reason
  if getattr(self,'continue_after_attention',False) and self.profile is not None:
   self.profile=dict(self.profile,pendingReconciliation=True,snapshotSource='last-known-state-awaiting-final-update')
  from operation_log import emit
  emit('Local account update could not be applied: '+reason,'warning')
  return LocalStateUnavailable(reason+('; task skipped; waiting for the final account update' if getattr(self,'continue_after_attention',False) else '; ending Smart Complete for its final account update'))
 def before_rpc(self,service,method):
  if self.end_only and self.profile is None and (service,method)==('PlayerRpc','GetInitialData'):
   from operation_log import emit
   emit('Smart Complete initial account snapshot (1/2)')
  if self.end_only and self.profile is not None:
   if not self.valid:
    import account_updates
    if getattr(self,'continue_after_attention',False) and account_updates.read_only_rpc((service,method),b''):return
    raise self.unavailable(self.stop_reason or 'An action could not be confirmed locally')
   self.check_daily_boundary()
   if (service,method)==('PlayerRpc','GetInitialData'):raise self.unavailable('Intermediate account downloads are disabled')
 def check_daily_boundary(self):
  if not self.end_only or self.daily_period is None or self.daily_period.started_at is None:return
  # Server timestamps advance on every reply. Monotonic projection also
  # prevents long local planning from dispatching stale work after reset.
  now=max(getattr(self.session,'server_time',0),self.daily_period.started_at+max(0,time.monotonic()-self.started))
  if self.daily_period.reached(now):
   self.daily_reset_reached=True
   frames=getattr(getattr(self.session,'_smart_task_failure_run',None),'frames',[])
   frame=next((row for row in frames if str(row.get('key','')).startswith('smart:')),None)
   if frame and frame.get('progress'):self.daily_reset_partial=copy.deepcopy(frame['progress'])
   raise reset_periods.DailyResetReached('Native daily reset reached; finish with the final account snapshot')
 def expect_quest_progress(self,targets,plan,yields):
  if self.end_only:
   # Combat checkpoints read the actual saved counters after every result.
   # A locally predicted win must not turn a known zero increment into an
   # uncertain result or conceal an unsupported quest route.
   self.quest_expectation={}
   return
  amounts={t['id']:yields.get((t['id'],plan['id'],plan['squad']),0) for t in targets}
  self.quest_expectation=amounts if amounts and all(n>0 for n in amounts.values()) else {}
 def observe(self,profile):
  failure=None
  if self.dirty and self.valid:
   try:self.check(profile)
   except RuntimeError as error:failure=error
  self.profile=copy.deepcopy(profile);self.valid=True;self.dirty=False;self.started=time.monotonic();self.stats['remoteSnapshots']+=1
  self.confirmed_initial=copy.deepcopy(self.session._initial)
  if self.daily_period is None or not self.end_only:self.daily_period=reset_periods.NativeDailyPeriod(self.confirmed_initial,profile.get('serverTime'))
  self.write_attempted=False
  if failure:raise failure
 def check(self,fresh):
  from shop import inventory_counts
  self.reconciliation_issues=[]
  period=self.daily_period
  period_details=period.diagnostics(self.session._initial,fresh.get('serverTime')) if period is not None else {}
  renewed_challenges=[];renewed_refills=[]
  def issue(domain,field,expected,actual,**details):
   if len(self.reconciliation_issues)<30:self.reconciliation_issues.append(dict(domain=domain,field=field,expected=expected,actual=actual,**details))
  wallet=lambda profile:{c['type']:(c['quantity'],c.get('bonus',0)) for c in profile.get('currencies',[])}
  kinds={e['type'] for e in self.profile.get('energy',[])}
  same_identity=self.profile.get('allyCode')==fresh.get('allyCode')
  if not same_identity:issue('identity','account','unchanged','different')
  expected_wallet=wallet(self.profile);actual_wallet=wallet(fresh)
  for kind in sorted(set(expected_wallet)|set(actual_wallet)):
   before=expected_wallet.get(kind);after=actual_wallet.get(kind)
   if before is None or after is None:
    issue('currency','presence',before is not None,after is not None,currencyType=kind)
   else:
    for index,label in ((0,'quantity'),(1,'bonus')):
     if before[index]!=after[index]:issue('currency',label,before[index],after[index],currencyType=kind)
  valid=same_identity and expected_wallet==actual_wallet
  expected_items=inventory_counts(self.initial);actual_items=inventory_counts(self.session._initial)
  valid=valid and all(verify_resources(self.profile,fresh,expected_items,self.session._initial,k) for k in kinds)
  elapsed=max(0,fresh.get('serverTime',0)-self.profile.get('serverTime',0))
  for kind in sorted(kinds):
   before=next((row for row in self.profile.get('energy',[]) if row['type']==kind),{})
   after=next((row for row in fresh.get('energy',[]) if row['type']==kind),{})
   expected=before.get('current',0);actual=after.get('current',0);rate=before.get('regenSeconds',0)
   allowed=int(elapsed/rate)+1 if rate and rate>0 else 1
   if not 0<=actual-expected<=allowed:
    issue('energy','current',expected,actual,energyType=kind,allowedRegeneration=allowed,elapsedSeconds=elapsed,regenSeconds=rate,
          expectedMaximum=before.get('maximum'),actualMaximum=after.get('maximum'),expectedOverflow=before.get('overflow'),actualOverflow=after.get('overflow'),expectedFullAt=before.get('fullAt'),actualFullAt=after.get('fullAt'))
  # Keep the original resource verifier's strength: inventory is checked as
  # part of the energy-kind verification, not when the profile has no kinds.
  if kinds:
   for (tag,identity),quantity in sorted(expected_items.items()):
    actual=actual_items.get((tag,identity),0)
    if actual<quantity:issue('inventory','quantity',quantity,actual,inventoryField=tag,itemId=identity)
  actual={text(decode(r),1):decode(r) for r in self.session._initial.get(21,[])}
  for raw in self.initial.get(21,[]):
   expected=decode(raw);row=actual.get(text(expected,1),{})
   if row:
    if period is not None and period.renewed_challenge(expected,row,self.session._initial,fresh.get('serverTime')):
     if len(renewed_challenges)<20:renewed_challenges.append(dict(challengeId=text(expected,1),previousExpireAt=first(expected,5),expireAt=first(row,5)))
     continue
    if first(row,2)<first(expected,2):
     valid=False;issue('challenge','progress',first(expected,2),first(row,2),challengeId=text(expected,1),expectedExpireAt=first(expected,5),actualExpireAt=first(row,5),period=period_details)
    if first(expected,4) and not first(row,4):
     valid=False;issue('challenge','claimed',True,False,challengeId=text(expected,1),expectedExpireAt=first(expected,5),actualExpireAt=first(row,5),period=period_details)
  expected_units={text(decode(r),1):r for r in decode(first(self.initial,5,b'')).get(1,[])}
  actual_units={text(decode(r),1):r for r in decode(first(self.session._initial,5,b'')).get(1,[])}
  for index,(identity,raw) in enumerate(expected_units.items(),1):
   expected=decode(raw);actual_unit=decode(actual_units.get(identity,b''))
   name=text(expected,2).split(':')[0] or 'unit '+str(index)
   if not actual_unit:valid=False;issue('unit','presence',True,False,unit=name)
   for tag,label in ((8,'stars'),(9,'level'),(19,'gearTier')):
    if first(actual_unit,tag)<first(expected,tag):
     valid=False;issue('unit',label,first(expected,tag),first(actual_unit,tag),unit=name)
   expected_relic=first(decode(first(expected,22,b'')),1);actual_relic=first(decode(first(actual_unit,22,b'')),1)
   if actual_relic<expected_relic:
    valid=False;issue('unit','relicProtocolTier',expected_relic,actual_relic,unit=name)
   actual_slots={first(decode(r),2):text(decode(r),1) for r in actual_unit.get(18,[])}
   for raw_slot in expected.get(18,[]):
    slot=decode(raw_slot);number=first(slot,2);gear=text(slot,1)
    if actual_slots.get(number)!=gear:
     valid=False;issue('unit','gearSlot',gear,actual_slots.get(number),unit=name,slot=number)
   actual_skills={text(decode(r),1):first(decode(r),2) for r in actual_unit.get(16,[])}
   for raw_skill in expected.get(16,[]):
    skill=decode(raw_skill);identity=text(skill,1);level=first(skill,2)
    if actual_skills.get(identity,-1)<level:
     valid=False;issue('unit','skillLevel',level,actual_skills.get(identity,-1),unit=name,skillId=identity)
  if self.reviewed_mod_ids:
   valid=_check_reviewed_mods(self.initial,self.session._initial,self.reviewed_mod_ids,issue) and valid
  if self._mod_overflow:
   delivered={}
   for raw in _held_and_mail_mods(self.session._initial):delivered.setdefault(text(decode(raw),1),[]).append(raw)
   for identity,expected in self._mod_overflow.items():
    candidates=delivered.get(identity,[])
    if not candidates:
     valid=False;issue('modOverflow','delivery',True,False,modId=identity)
    else:
     differences=_delivery_differences(expected,candidates)
     if differences:valid=False;issue('modOverflow','recordMatches',True,False,modId=identity,differentFields=differences)
  import farming
  for kind in farming.REFILL_CAPS:
   expected=refill_count(self.initial,kind,fresh['serverTime']);actual=refill_count(self.session._initial,kind,fresh['serverTime'])
   cap_id=farming.REFILL_CAPS[kind]
   before=next((decode(raw) for raw in self.initial.get(33,[]) if text(decode(raw),1)==cap_id),{})
   after=next((decode(raw) for raw in self.session._initial.get(33,[]) if text(decode(raw),1)==cap_id),{})
   if expected!=actual and period is not None and period.renewed_refill(before,after,self.session._initial,fresh['serverTime']):
    expected=0;renewed_refills.append(kind)
   if expected!=actual:
    valid=False;issue('refill','purchaseCount',expected,actual,energyType=kind,expectedExpireAt=first(before,4),actualExpireAt=first(after,4),expectedExpires=bool(first(before,5,1)),actualExpires=bool(first(after,5,1)),period=period_details)
  if period_details.get('nativePeriodAdvanced'):
   self.period_rollover=dict(**period_details,renewedChallenges=renewed_challenges,renewedRefillTypes=renewed_refills)
  if not territory_updates.verify(self.initial,self.session._initial):
   valid=False;issue('territory','defenseLayoutMatches',True,False)
  if not conquest_updates.matches(self.initial,self.session._initial):
   valid=False;issue('conquest','stateMatches',True,False)
  if getattr(self,'_daily_training_rejected_bases',None):
   import daily_training_recovery
   valid=daily_training_recovery.verify(self.initial,self.session._initial,issue,_mod_signature) and valid
  expected_era=decode(first(self.initial,84,b''))
  upgraded_era=getattr(self.session,'_coliseum_expected_levels',{})
  if upgraded_era:
   actual_era=decode(first(self.session._initial,84,b''))
   actual_levels={text(decode(raw),1):first(decode(raw),2) for raw in actual_era.get(3,[])}
   if text(expected_era,1)!=text(actual_era,1) or any(actual_levels.get(base)!=level for base,level in upgraded_era.items()):
    valid=False;issue('era','ownedLevelsMatch',True,False)
  if 5 in expected_era:
   actual_era=decode(first(self.session._initial,84,b''))
   if text(expected_era,1)!=text(actual_era,1):
    valid=False;issue('era','identityMatches',True,False)
   expected_level=repeated_int32(expected_era[5]);actual_level=repeated_int32(actual_era.get(5,[0]))
   if expected_level!=actual_level:
    valid=False;issue('era','loanedUnitEraLevel',expected_level[0] if len(expected_level)==1 else expected_level,actual_level[0] if len(actual_level)==1 else actual_level)
  if getattr(self,'raid_expected',None):
   try:__import__('guild_raid_battles').reconcile(self.session,self.raid_expected)
   except ValueError:
    valid=False;issue('raid','savedPersonalScoreMatches',True,False)
  if not valid:
   if not self.reconciliation_issues:issue('resources','matches',True,False)
   summary='; '.join(list(dict.fromkeys(f"{row['domain']}.{row['field']}: expected {row['expected']}, actual {row['actual']}" for row in self.reconciliation_issues))[:3])
   if all(row['domain']=='modOverflow' for row in self.reconciliation_issues):
    fields=sorted({tag for row in self.reconciliation_issues for tag in row.get('differentFields',[])})
    summary+=f" ({len(self.reconciliation_issues)} inbox mods"+(", fields "+", ".join(fields) if fields else "")+")"
   raise RuntimeError('Local account state did not match the reconciliation snapshot: '+summary+'; stopped without retrying')
 def read(self,compact):
  if self.end_only and self.profile is not None:
   if not self.valid:
    if getattr(self,'continue_after_attention',False):
     self.stats['localReads']+=1
     return dict(copy.deepcopy(self.profile),pendingReconciliation=True,snapshotSource='last-known-state-awaiting-final-update')
    raise self.unavailable(self.stop_reason or 'An action could not be interpreted locally')
   self.check_daily_boundary()
   if (self.daily_period is None or self.daily_period.reset_at is None) and self.profile.get('dailyResetAt',0) and getattr(self.session,'server_time',0)>=self.profile['dailyResetAt']:raise self.unavailable('The server daily reset was reached')
   self.stats['localReads']+=1
   profile=copy.deepcopy(self.profile)
   if compact:return profile
   import account_updates
   return account_updates.enriched_snapshot(self.session,profile,account_updates.operation_scope())
  if not self.valid or not self.dirty:return None
  if time.monotonic()-self.started>=300 or self.profile.get('dailyResetAt',0) and getattr(self.session,'server_time',0)>=self.profile['dailyResetAt']:
   self.valid=False;return None
  self.stats['localReads']+=1
  profile=copy.deepcopy(self.profile)
  if compact:return profile
  import account_updates
  return account_updates.enriched_snapshot(self.session,profile,account_updates.operation_scope())
 def apply_push(self):
  messages=getattr(self.session,'_last_rpc_updates',[])
  if not self.valid or not messages:return
  initial=copy.deepcopy(self.session._initial)
  try:
   dynamic_updates(initial,messages);profile=profile_from_initial(self.session,initial)
  except (ValueError,TypeError,KeyError,IndexError,UnicodeError) as failure:
   self.unavailable('Native lookup update: '+str(failure));self.stats['fallbacks']+=1;return
  if initial==self.session._initial:return
  confirmed_push=(self.end_only and self.stats['remoteSnapshots']==expected_final_snapshots(self.stats)
   and not self.daily_reset_reached and not self.period_rollover
   and profile.get('dailyResetVerified') is True
   and profile.get('dailyResetAt')==self.profile.get('dailyResetAt')
   and text(initial,1)==text(self.confirmed_initial,1))
  self.commit(initial,profile)
  if confirmed_push:
   import account_updates
   profile=dict(self.profile,snapshotSource='final-account-and-native-updates',pendingReconciliation=False,
                balanceRevision=self.profile['snapshotRevision'])
   self.profile=profile;self.confirmed_initial=copy.deepcopy(initial);self.dirty=False
   self.session._account_read_cache=(account_updates.operation_scope(),time.monotonic(),copy.deepcopy(profile))
   account_updates.publish_projection(self.session,profile)
 def apply(self,service,method,payload,response):
  if not self.valid:return
  pair=(service,method);spec=REPLIES.get(pair)
  if pair==('BattleRpc','RedeemGrindTicketsMulti') and not self.end_only:spec=None
  # Existing SIM resource batches maintain their own projection and mandatory
  # batch reconciliation. Never apply their deltas twice.
  if spec is None:
   self.unavailable(f'{service}.{method} has no local state adapter');self.stats['fallbacks']+=1;return
  initial=copy.deepcopy(self.session._initial)
  overflow_mods=dict(self._mod_overflow)
  try:
   inventory_entry_plan=inventory_entry.prepare(self,pair,payload,response,getattr(self.session,'_last_rpc_updates',[]))
   delta_tags,player_tag,allowed=spec
   if not isinstance(response,dict):raise ValueError('Unsupported action response')
   if has_unknown(response,allowed):raise ValueError('Unsupported action response fields '+str([k for k,v in response.items() if has_unknown({k:v},allowed)]))
   state_receipt=False
   if pair in conquest_updates.PAIRS:state_receipt=conquest_updates.apply(initial,pair,payload,response)
   if pair in territory_updates.REPLIES:
    territory_updates.apply(initial,pair,payload,response);state_receipt=True
   if (self.end_only and pair==('ChallengeRpc','ClaimChallenge') and self.stats['remoteSnapshots']==expected_final_snapshots(self.stats)
       and getattr(self,'daily_final_pickup',None) is not None):
    state_receipt=daily_finalization.ordinary_claim_push_receipt(initial,payload,
        getattr(self.session,'_last_rpc_updates',[]),getattr(self.session,'server_time',self.profile['serverTime']))
   if pair==('BattleRpc','BattleFinish'):
    request=decode(payload)
    if first(request,7,1)==4 or any(response.get(k) for k in (12,13,14,15)):
     import guild_raid_battles
     state_receipt=guild_raid_battles.apply_finish(self.session,initial,payload,response)
    if response.get(24) or response.get(25):
     if not conquest_updates.apply_battle_finish(initial,request,response,self.battle_identifier):raise ValueError('Conquest state returned for another battle type')
     state_receipt=True
    if response.get(26):
     if first(request,7,1)!=11:raise ValueError('Coliseum status returned for another battle type')
     for raw in response[26]:
      boss=decode(raw)
      if not text(boss,1) or has_unknown(boss,{1,2,6}):raise ValueError('Unsupported Coliseum boss status')
     era=decode(first(initial,84,b''));coliseum=decode(first(era,2,b''))
     coliseum[1]=upsert(coliseum.get(1,[]),response[26]);era[2]=[encode(coliseum)];initial[84]=[encode(era)]
     state_receipt=True
   if pair in (('GuildRpc','GetExchangeDonationRequests'),('GuildRpc','DonateToExchangeDonationRequest')):
    status=decode(first(response,1,b''))
    if has_unknown(status,{1,2,3,4,5}):raise ValueError('Unsupported donation status fields')
    delta=first(status,5,b'')
    if method=='DonateToExchangeDonationRequest' and not delta:raise ValueError('Missing donation inventory receipt')
    # The listing can collect delivered gear. Its optional nested delta must
    # be applied once even though the method is otherwise a status query.
    response={1:[delta]}
   receipt=any(response.get(tag) for tag in (*delta_tags,player_tag) if tag is not None)
   if service=='BattleRpc' and method in ('BattleStart','BattleFinish'):
    request=decode(payload);battle_type=first(request,7,1)
    if method=='BattleStart':
     if not first(response,1,b''):raise ValueError('Missing battle entry data')
     # Free battle entry need not change inventory. PVE still requires a
     # known mission debit or returned energy; a battle seed alone is not
     # proof of an unknown energy cost.
     known_cost=mission_cost(first(request,1,b''),1) if first(request,1,b'') else None
     if not known_cost and battle_type==10:known_cost=conquest_updates.cost(initial,request)
     receipt=receipt or self.end_only and (battle_type in (2,3,9,11,12) or battle_type in (1,10) and known_cost is not None)
     if battle_type==4:receipt=receipt or __import__('guild_raid_battles').entry_context(self.session,payload)
    elif self.end_only:
     receipt=receipt or bool(response.get(2)) or battle_type in (2,3,9,11,12) and bool(response.get(16) or response.get(17))
     receipt=receipt or battle_type==9 and bool(response.get(22))
     if response.get(27):
      if battle_type!=12:raise ValueError('Era Arena banners returned for another battle type')
      banners=decode(first(response,27,b''))
      if has_unknown(banners,set(range(1,10))) or any(type(v) is not int or v<0 for values in banners.values() for v in values):raise ValueError('Unsupported Era Arena banners')
      receipt=receipt or bool(banners)
   if pair==('SagaRpc','UpdateOverchargeStatGroups') and response.get(1):
    returned=decode(first(response,1,b''))
    if text(returned,1)!=text(decode(first(initial,84,b'')),1):raise ValueError('Overcharge reply belongs to another Era')
    state_receipt=True
   if not receipt and not state_receipt:raise ValueError('Missing action receipt')
   bonuses={};crystal_debits=0;energy_costs={};before_player=decode(first(initial,2,b''))
   for tag in delta_tags:
    for raw in response.get(tag,[]):
     for kind,amount in inventory_delta(initial,raw,allow_unlocks=self.end_only,mod_overflow=overflow_mods,now=getattr(self.session,'server_time',self.profile['serverTime'])).items():bonuses[kind]=bonuses.get(kind,0)+amount
     for raw_debit in decode(raw).get(2,[]):
      for coin in decode(raw_debit).get(1,[]):
       if first(decode(coin),1,1)==2:crystal_debits+=first(decode(coin),2)
   returned_player=decode(first(response,player_tag,b'')) if player_tag is not None else {}
   if returned_player:player_update(initial,encode(returned_player),allow_level_change=self.end_only)
   player=decode(first(initial,2,b''));returned_kinds={first(decode(r),1,1) for r in returned_player.get(4,[])}
   level_up=self.end_only and type(first(returned_player,3)) is int and first(returned_player,3)>first(before_player,3)
   if level_up:
    from operation_log import emit
    credits=', '.join(f'{kind}: +{amount}' for kind,amount in bonuses.items() if type(kind) is int and amount>0) or 'none'
    emit(f'Player level {first(before_player,3)} → {first(returned_player,3)} · explicit energy bonus receipts: {credits}')
   bonus_debits=levelup_energy_debits(pair,decode(payload),initial) if level_up and any(kind in returned_kinds and amount>0 for kind,amount in bonuses.items()) else {}
   for kind,amount in bonuses.items():
    if kind in returned_kinds:
     if not level_up or amount<=0:continue
     state=energy_bonus.disposition(before_player,returned_player,kind,amount,bonus_debits.get(kind,0),self.profile['serverTime'],getattr(self.session,'server_time',self.profile['serverTime']))
     emit(f'Level-up energy receipt · type {kind} · +{amount} '+('already included in returned values' if state=='included' else 'applied once to returned pre-bonus values'))
     if state=='included':continue
    if amount<0:
     rows=player.get(4,[]);energy=next((decode(r) for r in rows if first(decode(r),1,1)==kind),None)
     if energy is None:raise ValueError('Missing energy record')
     overflow=first(energy,6)+amount
     if overflow<0:raise ValueError('Unsupported energy debit')
     energy[6]=[overflow];player[4]=upsert(rows,[encode(energy)],key=lambda r:first(r,1,1))
    else:energy_bonus.credit(player,kind,amount,getattr(self.session,'server_time',self.profile['serverTime']))
   initial[2]=[encode(player)]
   if pair==('BattleRpc','BattleFinish') and response.get(2):
    roster=decode(first(response,2,b''));inventory=decode(first(initial,5,b''))
    owned={text(decode(r),1) for r in inventory.get(1,[])}
    if not self.end_only and any(text(decode(r),1) not in owned for r in roster.get(1,[])):raise ValueError('New unit unlock needs a full snapshot')
    inventory[1]=upsert(inventory.get(1,[]),roster.get(1,[]));initial[5]=[encode(inventory)]
   request=decode(payload)
   if pair==('StatModRpc','SellMod'):
    for identity in request.get(1,[]):overflow_mods.pop(identity.decode('utf8'),None)
   if pair in (('SagaRpc','LevelUpEraUnit'),('SagaRpc','EraArenaDailyReward')) and response.get(2):
    merge_era_status(initial,decode(first(response,2,b'')))
   if pair==('SagaRpc','UpdateOverchargeStatGroups'):
    if not response.get(1):raise ValueError('Missing native Overcharge status reply')
    merge_era_status(initial,decode(first(response,1,b'')))
   if pair==('SagaRpc','ClaimTotalEraLevelReward'):
    status=decode(first(initial,84,b''));rank=first(request,1)
    if not text(status,1) or type(rank) is not int or rank<=0:raise ValueError('Invalid earned Era reward rank')
    status[4]=[max(first(status,4),rank)];initial[84]=[encode(status)]
   if pair==('SagaRpc','EraArenaDailyReward'):
    pvp=decode(first(initial,87,b''));arena=decode(first(pvp,4,b''));arena[12]=[0]
    if response.get(3):arena[7]=response[3]
    pvp[4]=[encode(arena)];initial[87]=[encode(pvp)]
   if pair==('GuildRpc','ClaimImmediateReward'):
    guild=decode(first(initial,40,b''));raids=[]
    for raw in guild.get(4,[]):
     raid=decode(raw)
     if text(raid,1)==text(request,1):
      ranks=repeated_int32(raid.get(30,[]));rank=first(request,2)
      if rank not in ranks:ranks.append(rank)
      raid[30]=ranks
     raids.append(encode(raid))
    guild[4]=raids;initial[40]=[encode(guild)]
   if method=='BattleStart':
    identifier=first(request,1,b'')
    self.battle_identifier=identifier or None;self.battle_type=first(request,7,1);self.battle_combat=None
    self.coliseum_cap_aliases=None
    if self.battle_type==9:
     value=text(request,11)
     if not value.isdigit() or int(value)<=0 or not text(request,6):raise ValueError('Missing native tournament battle context')
     self.gac_battle_context=(text(request,6),int(value))
     if response.get(7):territory_updates.tournament_battle(initial,first(response,7,b''),event_id=self.gac_battle_context[0],match_id=self.gac_battle_context[1])
    elif response.get(7):raise ValueError('Tournament match returned for another battle type')
    if self.end_only and self.battle_type==11:
     import coliseum_roster
     import activities
     mission=activities.MISSIONS.get(activities.mission_key(decode(identifier)))
     if mission is not None:
      now=getattr(self.session,'server_time',self.profile['serverTime'])
      usage=coliseum_roster.attempts(initial,mission,now)
      if usage['reason']:raise ValueError(usage['reason'])
      aliases={usage['scope'],usage['scope'].rsplit(':',1)[0],usage['capId']}
      self.coliseum_cap_aliases=aliases
      caps=initial.get(33,[]);matching=[decode(raw) for raw in caps if text(decode(raw),1) in aliases]
      from free_rewards import seconds
      active=[cap for cap in matching if not first(cap,5,1) or seconds(first(cap,4))>now]
      cap=active[0] if active else {1:[usage['scope'].encode()],5:[0]}
      cap[2]=[usage['used']+1]
      # Normalize equivalent aliases once. Native push updates below take
      # precedence, including the authoritative reset/expiry record.
      initial[33]=[raw for raw in caps if text(decode(raw),1) not in aliases]+[encode(cap)]
    state=next((decode(r) for r in initial.get(62,[]) if first(decode(r),1,b'')==identifier),{})
    if not self.end_only and (first(state,2)!=7 or not returned_player.get(4)):raise ValueError('New mission or missing battle energy needs reconciliation')
    cost=mission_cost(identifier,1) if identifier else None
    if not cost and self.battle_type==10:cost=conquest_updates.cost(initial,request)
    free_type=self.battle_type in (2,3,9,11,12)
    if self.battle_type==4:
     import guild_raid_battles
     if not guild_raid_battles.entry_context(self.session,payload):raise ValueError('Free raid entry requires an owned current native plan')
     free_type=True
    if self.end_only and not free_type and not cost and not returned_kinds:raise ValueError('Battle energy costs and returned energy are unavailable')
    if cost and not free_type:energy_costs[cost[0]]=cost[1]
    if self.end_only and cost and not free_type and cost[0] not in returned_kinds:
     reserve_energy(initial,*cost,getattr(self.session,'server_time',self.profile['serverTime']))
    if self.end_only and self.battle_type==2:
     from events import UNITS
     squad=decode(first(request,4,b''));types={UNITS.get(text(decode(r),2).split(':')[0],{}).get('type') for r in squad.get(1,[])}
     if len(types)==1 and types.issubset({1,2}):
      self.battle_combat=next(iter(types));kind=2 if self.battle_combat==1 else 4
      if kind not in returned_kinds:
       from protocol import energy_snapshot
       player=decode(first(initial,2,b''));rows=player.get(4,[])
       attempt=next((decode(r) for r in rows if first(decode(r),1,1)==kind),None)
       if attempt is not None:
        now=getattr(self.session,'server_time',self.profile['serverTime']);remaining=energy_snapshot(encode(attempt),now)['current']-1
        if remaining<0:raise ValueError('Arena attempts would become negative')
        maximum=first(attempt,3)
        if remaining<maximum and first(attempt,4)<=0:raise ValueError('Arena attempt energy needs a returned native record')
        attempt[6]=[max(0,remaining-maximum)];attempt[2]=[int(now)+max(0,maximum-remaining)*first(attempt,4)]
        player[4]=upsert(rows,[encode(attempt)],key=lambda r:first(r,1,1));initial[2]=[encode(player)]
    if self.end_only and self.battle_type==12:
     from free_rewards import seconds
     caps=initial.get(33,[]);matches=[decode(r) for r in caps if 'ERAARENA' in text(decode(r),1).replace('_','').upper()]
     if len(matches)>1:raise ValueError('Era Arena attempt count is ambiguous')
     cap=matches[0] if matches else {1:[b'ERA_ARENA_BATTLE_CAP'],5:[0]}
     now=getattr(self.session,'server_time',self.profile['serverTime']);used=first(cap,2) if not first(cap,5,1) or seconds(first(cap,4))>now else 0
     cap[2]=[used+1]
     if first(cap,5,1) and seconds(first(cap,4))<=now:cap[5]=[0]
     initial[33]=upsert(caps,[encode(cap)])
   if method=='RedeemGrindTicketsMulti':
    for raw in request.get(1,[]):
     entry=decode(raw);identifier=first(entry,1,b'');count=first(entry,2,1)
     cost=mission_cost(identifier,count) if identifier else None
     if cost:energy_costs[cost[0]]=energy_costs.get(cost[0],0)+cost[1]
     if cost and cost[0] not in returned_kinds:reserve_mission_energy(initial,identifier,count,getattr(self.session,'server_time',self.profile['serverTime']))
     elif not cost and identifier and not returned_kinds:raise ValueError('SIM energy costs and returned energy are unavailable')
    if response.get(4):merge_war_status(initial,response[4])
   if method=='ClaimWarChest' and response.get(4):merge_war_status(initial,response[4])
   if method=='BattleFinish' and response.get(17):merge_war_status(initial,response[17])
   if method=='BattleFinish' and self.end_only:
    battle_type=first(request,7,1);rank=first(decode(first(response,16,b'')),1)
    if response.get(22) or response.get(23):
     context=getattr(self,'gac_battle_context',None)
     if battle_type!=9 or not context or response.get(23) and text(response,23)!=context[0]:raise ValueError('Tournament finish returned for another battle context')
     if response.get(22):territory_updates.tournament_battle(initial,first(response,22,b''),event_id=context[0],match_id=context[1])
    if battle_type==12:
     pvp=decode(first(initial,87,b''));arena=decode(first(pvp,4,b''));arena[10]=[1]
     if rank>0:arena[7]=[rank]
     pvp[4]=[encode(arena)];initial[87]=[encode(pvp)]
    elif battle_type==2 and rank>0 and getattr(self,'battle_combat',None) in (1,2):
     pvp=decode(first(initial,87,b''));arena=decode(first(pvp,4,b''));arena[self.battle_combat]=[rank]
     pvp[4]=[encode(arena)];initial[87]=[encode(pvp)]
   if method=='ResetWar' and response.get(2):initial[35]=upsert(initial.get(35,[]),response[2])
   if method=='UpdateInbox':
    inbox=decode(first(initial,16,b''));inbox[1]=upsert(inbox.get(1,[]),[],removed=[text(request,1)]);initial[16]=[encode(inbox)]
   if method=='ClaimDailyReward':
    rows=[]
    for raw in initial.get(20,[]):
     row=decode(raw)
     if text(row,9)==text(request,2):row[8]=[1];row[6]=[int(getattr(self.session,'server_time',self.profile['serverTime']))]
     rows.append(encode(row))
    initial[20]=rows
   if method=='ClaimEpisodeTrackReward':
    episode=decode(first(initial,83,b''))
    episode.setdefault(3,[]).extend(request.get(1,[]));episode.setdefault(6,[]).extend(request.get(2,[]))
    initial[83]=[encode(episode)]
   # Predict deterministic flags/counters only after the server accepted the
   # action. Native push updates below take precedence over these predictions.
   if method=='RefreshEnergy':
    import farming
    from free_rewards import seconds
    kind=first(request,1,1);cap_id=farming.REFILL_CAPS[kind]
    count=refill_count(initial,kind,self.profile['serverTime'])
    caps=initial.get(33,[]);cap=next((decode(r) for r in caps if text(decode(r),1)==cap_id),{1:[cap_id.encode()]})
    cap[3]=[count+1]
    if first(cap,5,1)!=1 or seconds(first(cap,4))<=getattr(self.session,'server_time',self.profile['serverTime']):cap[5]=[0]
    initial[33]=upsert(caps,[encode(cap)])
    if kind not in returned_kinds:raise ValueError('Refill energy is absent from reply')
   if method in ('ClaimChallenge','ClaimQuestsAndHeadlines'):
    claimed={v.decode() for v in request.get(1,[])}
    rows=[]
    for raw in initial.get(21,[]):
     row=decode(raw)
     if text(row,1) in claimed:row[4]=[1]
     rows.append(encode(row))
    initial[21]=rows
    if request.get(2):
     if not self.end_only:raise ValueError('Headline claim needs episode reconciliation')
     episode=decode(first(initial,83,b''));episode.setdefault(8,[]).extend(request[2]);initial[83]=[encode(episode)]
   if method=='ClaimEnergyReward':
    kind=first(request,1,1)
    if kind not in returned_kinds:raise ValueError('Claimed energy is absent from reply')
    if not any(first(decode(r),1,1)==kind for r in returned_player.get(34,[])):
     player=decode(first(initial,2,b''))
     player[34]=upsert(player.get(34,[]),[field(1,kind)+field(2,int(getattr(self.session,'server_time',self.profile['serverTime'])))],key=lambda r:first(r,1,1))
     initial[2]=[encode(player)]
   if method=='BuyItem':
    # Native purchase stats use item IDs; associated limit IDs share the count.
    item_id=text(request,1);quantity=first(request,9,1)
    if type(quantity)!=int or not 1<=quantity<=100:raise ValueError('Unsupported purchase quantity')
    item=next((decode(r) for r in decode(first(initial,18,b'')).get(1,[]) if text(decode(r),1)==item_id),{})
    stats=decode(first(initial,19,b''));rows=stats.get(1,[])
    for identity in {item_id,text(item,63)}-{''}:
     row=next((decode(r) for r in rows if text(decode(r),1)==identity),{1:[identity.encode()]})
     row[2]=[first(row,2)+quantity];rows=upsert(rows,[encode(row)])
    stats[1]=rows;initial[19]=[encode(stats)]
   if method=='BuyShipmentItem':
    store=decode(first(initial,18,b''));shipments=[]
    for raw in store.get(10,[]):
     shipment=decode(raw)
     if first(shipment,1,2)==first(request,1,2):
      items=[]
      for value in shipment.get(2,[]):
       row=decode(value)
       if text(row,12)==text(request,2):row[17]=[1]
       items.append(encode(row))
      shipment[2]=items
     shipments.append(encode(shipment))
    store[10]=shipments;initial[18]=[encode(store)]
   kinds=dynamic_updates(initial,inventory_entry_plan['other'] if inventory_entry_plan is not None else getattr(self.session,'_last_rpc_updates',[]))
   if method=='BattleStart' and self.end_only and self.battle_type==11 and 9 in kinds and self.coliseum_cap_aliases:
    # An authoritative alias replaces the predicted record, even when its
    # native key/expiry differs from the key held before this entry.
    supplied=[]
    for raw in getattr(self.session,'_last_rpc_updates',[]):
     message=decode(raw);kind=first(message,2)
     if kind in (9,b'DAILY_ACTION_CAP_STATUS',b'DAILY_ACTION_CAP_STATUS_UPDATE'):
      supplied.extend(r for r in decode(first(message,3,b'')).get(1,[]) if text(decode(r),1) in self.coliseum_cap_aliases)
    if supplied:initial[33]=[r for r in initial.get(33,[]) if text(decode(r),1) not in self.coliseum_cap_aliases]+supplied
   if self.end_only and 7 not in kinds:
    import activities
    rows=[]
    for raw in initial.get(21,[]):
     row=decode(raw);identity=text(row,1);amount=0
     if identity in activities.DAILY_ENERGY_TYPES:amount=sum(energy_costs.get(k,0) for k in activities.DAILY_ENERGY_TYPES[identity])
     if method=='BuyShipmentItem' and 'purchase_shipments' in identity:amount=1
     if method=='RedeemGrindTicketsMulti':amount+=self.quest_expectation.get(identity,0)
     if amount and not first(row,4):row[2]=[min(first(row,3),first(row,2)+amount)]
     rows.append(encode(row))
    initial[21]=rows
   if method=='BuyItem' and first(request,2)==13 and not kinds.intersection({3,9,10}):
    if not self.end_only:raise ValueError('Free offer cooldown requires reconciliation')
    # A successful free claim is consumed for this run even if its native
    # cooldown record was omitted. The final read restores the actual timer.
    cooldown='STORE:'+text(request,1)+':FREE'
    initial[31]=upsert(initial.get(31,[]),[field(1,cooldown)+field(2,int(self.profile['serverTime'])+86400)])
   # Battle progress is server-owned. If no quest update accompanies a battle,
   # retain its bounded verification path rather than inventing a success.
   if method=='BattleFinish' and 7 not in kinds:
    if not self.quest_expectation and not self.end_only:raise ValueError('First battle on this route requires reconciliation')
    rows=[]
    for raw in initial.get(21,[]):
     row=decode(raw);amount=self.quest_expectation.get(text(row,1),0)
     if amount and not first(row,4):row[2]=[min(first(row,3),first(row,2)+amount)]
     rows.append(encode(row))
    initial[21]=rows
   if method=='BattleFinish' and self.end_only and self.battle_identifier and first(request,3)==1 and 2 not in kinds:
    identifier=self.battle_identifier;rows=initial.get(62,[])
    state=next((decode(r) for r in rows if first(decode(r),1,b'')==identifier),{1:[identifier]})
    state[2]=[max(first(state,2),first(request,11,5))]
    initial[62]=upsert(rows,[encode(state)],key=lambda r:first(r,1,b''))
   profile=profile_from_initial(self.session,initial)
   if profile.get('allyCode')!=self.profile.get('allyCode') or not self.end_only and profile.get('level')!=self.profile.get('level'):raise ValueError('Account identity or level changed')
  except (ValueError,TypeError,KeyError,IndexError,UnicodeError) as failure:
   self.unavailable(f'{service}.{method}: {failure}');self.stats['fallbacks']+=1;return
  self.crystals_spent+=crystal_debits
  if inventory_entry_plan is not None:
   try:inventory_entry.confirm(self,inventory_entry_plan,initial,profile,overflow_mods,crystal_debits)
   except (ValueError,TypeError,KeyError,IndexError,UnicodeError) as failure:
    self.unavailable(f'{service}.{method}: {failure}');self.stats['fallbacks']+=1
   return
  self._mod_overflow=overflow_mods
  self.commit(initial,profile)
  if method=='RedeemGrindTicketsMulti':self.quest_expectation={}
 def commit(self,initial,profile):
  self.serial+=1;self.stats['localUpdates']+=1;self.dirty=True;self._resynced_final=False
  profile.update(snapshotRevision=f'smart-local:{self.revision}:{self.serial}',snapshotSource='action-updates',pendingReconciliation=True)
  self.profile=profile;self.initial=initial;self.session._initial=initial
  if self.end_only:
   import account_updates
   account_updates.publish_projection(self.session,profile)
 def reconcile(self,final=False,*,fleet_frontier=None,quest_counter=None,campaign_stars=None,daily_unlocks=None,event_frontier=None,episode_rewards=False):
  if event_frontier is not None:
   from event_first_clears import _roster_signature,_supported
   owner,role,argument=event_frontier
   if (final or fleet_frontier is not None or quest_counter is not None or campaign_stars is not None or daily_unlocks is not None or not getattr(self,'event_clear_selected',False)
       or owner!=str(self.profile.get('allyCode') or '')
       or getattr(self.session,'_event_frontier_check',None)!=event_frontier):
    raise ValueError('An owned Smart event checkpoint is required')
   if role=='battle':
    from activities import mission_key
    if self.battle_identifier!=argument or self.battle_type!=1 or not _supported(mission_key(decode(argument))):
     raise ValueError('A just-finished free event battle is required')
   elif role=='roster':
    if argument!=_roster_signature(self.session._initial) or argument==_roster_signature(self.confirmed_initial):
     raise ValueError('New roster progress is required for event eligibility')
   else:raise ValueError('Unknown event checkpoint')
   if not self.valid:raise self.unavailable(self.stop_reason or 'Event result requires reconciliation')
   self.check_daily_boundary()
  if daily_unlocks is not None:
   owner,before,after=daily_unlocks
   if (final or fleet_frontier is not None or quest_counter is not None or campaign_stars is not None
       or owner!=str(self.profile.get('allyCode') or '')
       or type(before) is not int or type(after) is not int or not 1<=before<after<=85
       or after!=self.profile.get('level') or after in getattr(self,'daily_unlock_levels',set())
       or getattr(self.session,'_daily_unlock_check',None)!=daily_unlocks):
    raise ValueError('New player-level progress is required for a daily unlock check')
   if not self.valid:raise self.unavailable(self.stop_reason or 'Daily unlocks require reconciliation')
   self.check_daily_boundary()
  if quest_counter is not None:
   owner,identifier,ids=quest_counter
   known={text(decode(raw),1) for raw in self.session._initial.get(21,[])}
   if (final or fleet_frontier is not None or campaign_stars is not None or daily_unlocks is not None or not ids or not set(ids)<=known
       or owner!=str(self.profile.get('allyCode') or '') or self.battle_identifier!=identifier
       or getattr(self,'battle_type',None)!=1 or getattr(self.session,'_character_quest_counter_check',None)!=quest_counter):
    raise ValueError('A just-finished character quest battle is required for a saved-counter check')
   if not self.valid:raise self.unavailable(self.stop_reason or 'Character quest receipt requires reconciliation')
   self.check_daily_boundary()
  if fleet_frontier is not None:
   from activities import MISSIONS,mission_key
   mission=MISSIONS.get(mission_key(decode(fleet_frontier)),{})
   pending=getattr(self.session,'_fleet_clear_pending',{})
   identity=(str((self.profile or {}).get('allyCode') or ''),mission_key(decode(fleet_frontier)))
   if (final or daily_unlocks is not None or quest_counter is not None or campaign_stars is not None or mission.get('campaign')!='C01SP' or self.battle_identifier!=fleet_frontier
       or getattr(self,'battle_type',None)!=1 or pending.get(identity)!=fleet_frontier):
    raise ValueError('A pending Fleet campaign battle is required for a frontier check')
   if not self.valid:raise self.unavailable(self.stop_reason or 'Fleet action receipt requires reconciliation')
   self.check_daily_boundary()
   from operation_log import emit
   emit('Fleet star verification · checking saved stars and the next mission unlock')
  if campaign_stars is not None:
   from activities import MISSIONS,mission_key
   owner,identifiers=campaign_stars
   if (final or fleet_frontier is not None or quest_counter is not None or daily_unlocks is not None or not identifiers
       or owner!=str(self.profile.get('allyCode') or '') or self.battle_identifier not in identifiers
       or getattr(self,'battle_type',None)!=1 or getattr(self.session,'_campaign_star_check',None)!=campaign_stars
       or any(MISSIONS.get(mission_key(decode(value)),{}).get('campaign') not in ('C01L','C01D','C01H','C01MB') for value in identifiers)):
    raise ValueError('A just-finished story campaign battle is required for a saved-star check')
   if not self.valid:raise self.unavailable(self.stop_reason or 'Campaign receipt requires reconciliation')
   self.check_daily_boundary()
  if episode_rewards and (not self.end_only or not getattr(self,'episode_rewards_requested',False) or not self.valid):raise self.unavailable('Episode reward verification requires a confirmed Smart account')
  if self.end_only and not final and fleet_frontier is None and quest_counter is None and campaign_stars is None and daily_unlocks is None and event_frontier is None and not episode_rewards:raise self.unavailable('This activity requires a full snapshot confirmation')
  if self.end_only and final and self._resynced_final:return copy.deepcopy(self.profile)
  if self.end_only and final:
   from operation_log import emit
   emit('Smart Complete final account update (2/2)')
  session=self.session;session._account_read_cache=None;session._account_enriched_cache=None
  session._smart_snapshot=None
  try:profile=account_snapshot(session)
  finally:session._smart_snapshot=self
  if fleet_frontier is not None:
   self.stats['fleetFrontierSnapshots']=self.stats.get('fleetFrontierSnapshots',0)+1
  if quest_counter is not None:
   self.stats['questCounterSnapshots']=self.stats.get('questCounterSnapshots',0)+1
  if campaign_stars is not None:
   self.stats['campaignFrontierSnapshots']=self.stats.get('campaignFrontierSnapshots',0)+1
  if daily_unlocks is not None:
   self.stats['dailyUnlockSnapshots']=self.stats.get('dailyUnlockSnapshots',0)+1
   self.daily_unlock_levels=getattr(self,'daily_unlock_levels',set())|{daily_unlocks[2]}
  if event_frontier is not None:self.stats['eventFrontierSnapshots']=self.stats.get('eventFrontierSnapshots',0)+1
  if episode_rewards:self.stats['episodeRewardSnapshots']=self.stats.get('episodeRewardSnapshots',0)+1
  observation_error=None
  try:self.observe(profile)
  except RuntimeError as failure:observation_error=failure
  gac_setup=sys.modules.get('gac_auto_setup')
  defense_ok=gac_setup.reconcile_smart_saves(session,session._initial) if gac_setup is not None else True
  if observation_error is not None:
   # The fresh native snapshot can independently settle an accepted Coliseum
   # entry and quarantine mismatched GAC saves. Preserve the original failure
   # and do not dispatch any post-final reward mutations from this branch.
   coliseum=sys.modules.get('coliseum')
   if final and coliseum is not None:
    try:coliseum.reconcile(session,profile)
    except RuntimeError:
     pass
   raise observation_error
  if not defense_ok:raise RuntimeError('Grand Arena defense did not match the final account update; no save was retried')
  if final:
   from galactic_war_daily import reconcile as reconcile_war
   reconcile_war(session)
   from war import reconcile as reconcile_war_actions
   reconcile_war_actions(session,profile)
  gac_quests=sys.modules.get('grand_arena_quests')
  if gac_quests is not None:
   gac_quests.reconcile_smart_attacks(session,session._initial)
   if final and self.end_only:profile=gac_quests.claim_after_final_snapshot(session,self,profile)
  coliseum=sys.modules.get('coliseum')
  if final and coliseum is not None:coliseum.reconcile(session,profile)
  overcharge=sys.modules.get('era_overcharge')
  if final and overcharge is not None:overcharge.reconcile(session,profile)
  if final and self.profile.get('snapshotSource')=='final-account-and-native-updates':profile=copy.deepcopy(self.profile)
  if (final and self.end_only and getattr(self,'daily_completion_requested',False)
      and (getattr(self,'continue_after_attention',False) or not (self.run_report or {}).get('error'))
      and not (getattr(session,'_gac_final_reward_claims',None) or {}).get('error')):
   profile=daily_finalization.pickup(session,self,profile)
  return profile

def report_quests(session,local,profile,result,reconciled):
 """Report only the final account's active, non-pass-gated objectives."""
 if not getattr(local,'quest_completion_requested',False):return
 import objectives
 verified=bool(reconciled and local.valid and not local.dirty and not local.daily_reset_reached
               and not local.period_rollover and not profile.get('pendingReconciliation')
               and not result.get('reconciliationNeeded') and not result.get('accountUnavailable'))
 pending=[]
 if verified:
  try:
   import character_quests
   rows=objectives.overview(session._initial,profile['serverTime'])
   pending=[row for row in rows if not row['claimed'] and not row.get('passGated')]
   characters=character_quests.summaries(rows)
   if characters:result['characterQuests']=characters
  except (KeyError,ValueError,TypeError):verified=False
 summary=dict(verified=verified,remaining=len(pending) if verified else None,
              ready=sum(bool(row.get('ready')) for row in pending) if verified else None)
 result['questSummary']=summary
 if result.get('pausedForDailyReset'):
  summary['deferred']=True
  result.setdefault('results',[]).append(dict(activity='Unfinished quests and achievements',status='deferred',reason='Daily reset confirmed; quest completion scan stopped at the period boundary'))
  return
 reason=(f"{len(pending)} objectives remain. {summary['ready']} ready to claim." if pending
         else 'No active objectives remain.' if verified else 'Final quest progress could not be verified.')
 result.setdefault('results',[]).append(dict(activity='Unfinished quests and achievements',
   status='unverified' if not verified else 'incomplete' if pending else 'finished',reason=reason))


def renew_start_snapshot(session):
 """Refresh an aged, unchanged handoff after read-only pre-action checks.

 Never rebase a changed snapshot or an active mutation owner. This sends
 one new account read, not a repeat of any preceding game action.
 """
 if not native_session(session) or getattr(session,'_smart_snapshot',None) is not None:return False
 seed=getattr(session,'_smart_start_snapshot',None)
 if not isinstance(seed,tuple) or len(seed)!=4 or seed[1]!=getattr(session,'_initial',None):return False
 age=time.monotonic()-seed[2]
 if not 30<=age:return False
 code=str(seed[0].get('allyCode') or '').replace('-','');player=text(seed[1],1)
 if not code or not player:return False
 from operation_log import emit
 emit('Refreshing the initial account snapshot after event prechecks')
 session._smart_start_snapshot=None;session._account_read_cache=None;session._account_enriched_cache=None
 profile=account_snapshot(session)
 if str(profile.get('allyCode') or '').replace('-','')!=code or text(session._initial,1)!=player:
  raise RuntimeError('Account identity changed during the initial snapshot refresh; no Smart action was sent')
 session._smart_start_snapshot=(copy.deepcopy(profile),copy.deepcopy(session._initial),time.monotonic(),seed[3])
 session._smart_initial_renewals=getattr(session,'_smart_initial_renewals',0)+1
 return True


def tracked(fn=None,*,end_only=False):
 if fn is None:return lambda callback:tracked(callback,end_only=end_only)
 @functools.wraps(fn)
 def wrapped(session,*args,**kwargs):
  if not native_session(session) or getattr(session,'_smart_snapshot',None) is not None:return fn(session,*args,**kwargs)
  import account_updates
  account_updates.install(type(session));account_updates.ensure_running_binding()
  local=LocalSnapshot(session,end_only=end_only);session._smart_snapshot=local;session._smart_final_scope=None
  session._gac_final_reward_claims=None
  session._era_overcharge_context=None
  planning=sys.modules.get('account_planning');counts_before=planning.counts(session) if planning is not None else None
  seed=getattr(session,'_smart_start_snapshot',None);session._smart_start_snapshot=None
  if end_only and seed is not None:
   if (not isinstance(seed,tuple) or len(seed)!=4 or not 0<=time.monotonic()-seed[2]<30
       or seed[1]!=getattr(session,'_initial',None)):
    session._smart_snapshot=None
    if isinstance(seed,tuple) and len(seed)==4 and seed[1]==getattr(session,'_initial',None):
     raise RuntimeError('The account-loading snapshot expired during pre-action checks; no Smart action was sent')
    raise RuntimeError('The account-loading snapshot changed before Smart Complete; no action was sent')
   local.observe(seed[0]);counts_before=seed[3]
   renewals=getattr(session,'_smart_initial_renewals',0);session._smart_initial_renewals=0
   if renewals:local.stats['remoteSnapshots']+=renewals;local.stats['initialRenewalSnapshots']=renewals
  planning_depth=getattr(session,'_account_planning_depth',0)
  if end_only and planning is not None:session._account_planning_depth=planning_depth+1
  session._account_read_cache=None;session._account_enriched_cache=None
  try:
   try:profile,result=fn(session,*args,**kwargs)
   except reset_periods.DailyResetReached:
    profile,result=copy.deepcopy(local.profile),copy.deepcopy(local.run_report or {})
    result.setdefault('error',None);result.update(running=False,stoppedForDailyReset=True)
   except LocalStateUnavailable as failure:profile,result=copy.deepcopy(local.profile),dict(error=str(failure),running=False)
   except Exception as failure:
    from job_control import JobCancelled
    if not end_only or local.profile is None or isinstance(failure,JobCancelled):raise
    profile,result=copy.deepcopy(local.profile),dict(error=f'Smart Complete stopped: {type(failure).__name__}: {failure}',running=False)
   if end_only and planning is not None:session._account_planning_depth=planning_depth
   if end_only and local.stop_reason:
    result['error']=result.get('error') or local.stop_reason
    result['snapshotIssue']=local.stop_reason
   local.run_report=result;final_reconciled=False
   if local.dirty or local.write_attempted or end_only and local.profile is not None:
    expected=next((c['quantity'] for c in local.profile.get('currencies',[]) if c['type']==2),0)
    result['crystalsSpent']=max(result.get('crystalsSpent',0),local.crystals_spent)
    try:
     profile=local.reconcile(final=True)
     final_reconciled=True
     actual=next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==2),0)
     result['crystalsSpent']=result.get('crystalsSpent',0)+max(0,expected-actual)
    except Exception as failure:
     profile=copy.deepcopy(local.profile)
     actual=next((c['quantity'] for c in profile.get('currencies',[]) if c['type']==2),0)
     result['crystalsSpent']=result.get('crystalsSpent',0)+max(0,expected-actual)
     detail=str(failure) or 'Final account reconciliation failed; refresh before continuing'
     result['error']='; '.join(dict.fromkeys(filter(None,[result.get('error'),detail])))
     result.update(completedWithErrors=True,reconciliationNeeded=True)
   if getattr(local,'reconciliation_issues',None):result['reconciliationIssues']=copy.deepcopy(local.reconciliation_issues)
   gac_claims=getattr(session,'_gac_final_reward_claims',None);session._gac_final_reward_claims=None
   if gac_claims:
    from rewards import RewardTotals
    result['grandArenaRewardPickup']=gac_claims
    merged=RewardTotals();merged.restore(result);before_receipts=merged.receipts;merged.restore(gac_claims);merged.receipts+=before_receipts;result.update(merged.snapshot())
    if gac_claims.get('error'):
     result['error']=result.get('error') or gac_claims['error'];result['completedWithErrors']=True;result['reconciliationNeeded']=True
   if local.daily_reset_reached or local.period_rollover:
    confirmed=bool(final_reconciled and local.valid and not local.dirty and local.stats['remoteSnapshots']==__import__('snapshot_policy').expected_final_snapshots(local.stats))
    period=local.period_rollover or (local.daily_period.diagnostics(session._initial,profile.get('serverTime')) if local.daily_period is not None else {})
    result['dailyReset']=dict(period,reachedDuringRun=local.daily_reset_reached,finalAccountConfirmed=confirmed,
                             notice=('Daily reset occurred; the final account update shows the current daily objectives. No previous-day action was replayed.' if confirmed else 'Daily reset boundary reached; no further action was sent. The final account update could not be confirmed.'))
    if local.daily_reset_partial:result['dailyReset']['partialConfirmed']=copy.deepcopy(local.daily_reset_partial)
    from operation_log import emit
    emit(result['dailyReset']['notice'])
   if reset_periods.confirmed_reset_pause(result) and not result.get('completedWithErrors'):
    result['pausedForDailyReset']=True
   profile=episode_finalization.finish(session,local,profile,result,reconciled=final_reconciled)
   daily_finalization.report(session,local,profile,result,reconciled=final_reconciled)
   __import__('coliseum_free_resume').report(session,local,profile,result,reconciled=final_reconciled)
   __import__('conquest_resume').report(session,local,profile,result,reconciled=final_reconciled)
   report_quests(session,local,profile,result,final_reconciled)
   report_mods(session,local,profile,result,final_reconciled)
   if final_reconciled and getattr(local,'practice_steps',()) and not result.get('reconciliationNeeded'):
    from smart_battle_sim import forecasts
    practice=forecasts(session._initial,profile,local.practice_steps)
    if practice:
     result['battleSimulations']=practice
     from operation_log import emit
     for item in practice:
      best=(item.get('comparisons') or [None])[0]
      kind='own lineup' if item['mode']=='benchmark' else 'saved opponent'
      summary=f"{best['wins']}/{best['trials']} practice wins against {kind}" if best else item['reason']
      emit(f"Local simulation · {item['label']} · {summary} · no map progress")
   result['snapshotStats']=dict(local.stats)
   from operation_log import emit
   emit(f"Smart account state · {local.stats['remoteSnapshots']} full snapshots · {local.stats['localUpdates']} local updates · {local.stats['localReads']} local reads")
   profile=finish_snapshot(session,profile)
   if planning is not None:result['accountCalls']=planning.delta(counts_before,planning.counts(session))
   if end_only and getattr(local,'episode_rewards_requested',False):
    try:cantina_event_records.record(session,profile,result)
    except (OSError,ValueError,RuntimeError):
     result['cantinaHistoryNotice']='The activity history could not be saved; account results are unchanged'
   return profile,result
  finally:
   if end_only and getattr(session,'_coliseum_pending',None):session._coliseum_pending=[]
   if end_only:session._coliseum_capture_pending=None
   if end_only:session._coliseum_history_pending=None
   if end_only:session._coliseum_expected_levels={}
   if end_only and planning is not None:session._account_planning_depth=planning_depth
   session._smart_snapshot=None
   # The multi-account owner still requests the selected account after all
   # workers finish. Its shared operation scope may reuse this exact final
   # server read; a later manual refresh/new job has a different scope.
   session._smart_final_scope=account_updates.operation_scope() if end_only else None
   if local.dirty or not local.valid or local.stats['remoteSnapshots']<2:
    session._account_read_cache=None;session._account_enriched_cache=None
   if local.dirty and hasattr(local,'initial'):
    # Never retain speculative raw records after cancellation or failed final
    # verification. The next action must start from a complete account read.
    session._initial=local.confirmed_initial
 return wrapped
