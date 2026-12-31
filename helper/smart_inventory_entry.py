"""One authoritative checkpoint for a narrowly qualified inventory entry push.

An acknowledged BattleStart is never repeated. Unsupported pushes retain the
normal stop policy. Fresh native state must match an explicit receipt candidate;
this module does not assume whether a push duplicates the method's receipt.
"""
import copy,math,time
from protocol import decode,first,text,account_snapshot,profile_from_initial,energy_snapshot

MAX_CHECKPOINTS=1
MAX_CLOCK_SECONDS=120
CAMPAIGNS=frozenset({'C01L','C01D','C01H','C01MB'})

def _one(row,tag,default=None):
 values=row.get(tag,[])
 if not isinstance(values,(list,tuple)) or len(values)>1:raise ValueError('Ambiguous inventory entry field')
 return values[0] if values else default

def _number(value,label,minimum=0,maximum=2**53-1):
 if type(value) is not int or not minimum<=value<=maximum:raise ValueError('Unsupported inventory entry '+label)
 return value

def _kind(raw):
 value=_one(decode(raw),2,1)
 if isinstance(value,bytes):
  value=value.decode('utf8').replace('_','').upper()
  return 18 if value in ('18','INVENTORYUPDATE') else value
 return value

def _energy_bonuses(delta):
 row=decode(delta);out={}
 if any(decode(raw).get(15) for raw in row.get(2,[])):raise ValueError('Inventory entry has an unsupported energy debit')
 for part in map(decode,row.get(1,[])):
  for raw in part.get(15,[]):
   bonus=decode(raw)
   if set(bonus)-{1,2}:raise ValueError('Unsupported inventory entry energy bonus fields')
   kind=_number(_one(bonus,1,1),'energy kind',1,20);amount=_number(_one(bonus,2,0),'energy bonus',0,100000)
   if kind in out:raise ValueError('Ambiguous inventory entry energy bonus')
   out[kind]=amount
 return out

def _wallet(profile,kind=2):
 rows=[row for row in profile.get('currencies',[]) if row.get('type')==kind]
 if len(rows)>1:raise ValueError('Ambiguous inventory entry currency balance')
 return sum(_number(row.get('quantity',0),'currency quantity')+_number(row.get('bonus',0),'currency bonus') for row in rows)

def _owned_squad(initial,request,campaign):
 raw=_one(request,4)
 if not isinstance(raw,bytes):raise ValueError('Inventory entry checkpoint needs an owned battle squad')
 squad=decode(raw)
 if set(squad)-{1,4} or _one(squad,4,1)!={'C01L':2,'C01D':3,'C01H':1,'C01MB':31}[campaign]:raise ValueError('Unsupported inventory entry squad type or fields')
 if not 1<=len(squad.get(1,[]))<=5:raise ValueError('Unsupported inventory entry squad size')
 inventory=decode(_one(initial,5,b''));owned={}
 for unit in map(decode,inventory.get(1,[])):
  identity=text(unit,1)
  if not identity or identity in owned:raise ValueError('Ambiguous owned inventory entry unit')
  owned[identity]=text(unit,2)
 identities=set();slots=set()
 for raw_cell in squad[1]:
  cell=decode(raw_cell)
  if set(cell)-{1,2,3,11,12} or any(len(v)!=1 for v in cell.values()):raise ValueError('Unsupported inventory entry squad cell')
  identity=text(cell,1);definition=text(cell,2);slot=_number(_one(cell,3,0),'squad slot',0,4)
  if not identity or identity in identities or slot in slots or owned.get(identity)!=definition:raise ValueError('Inventory entry squad is not uniquely owned')
  if _one(cell,12,1)!=(2 if slot==0 else 1) or _one(cell,11,0)!=1:raise ValueError('Inventory entry squad has an unsupported leader or progress flag')
  identities.add(identity);slots.add(slot)
 if 0 not in slots:raise ValueError('Inventory entry squad has no owned leader')

def prepare(owner,pair,payload,response,messages):
 """Return a qualified packet and other pushes; do not change owner state."""
 packets=[raw for raw in messages if _kind(raw)==18]
 if not packets:return None
 if (len(packets)!=1 or not owner.end_only or pair!=('BattleRpc','BattleStart')
     or getattr(owner,'_inventory_entry_attempted',False)
     or owner.stats.get('inventoryEntrySnapshots',0)>=MAX_CHECKPOINTS):raise ValueError('Inventory update requires a separately verified account boundary')
 if not isinstance(response,dict):raise ValueError('Unsupported inventory entry response')
 request=decode(payload);identifier=_one(request,1,b'')
 if _one(request,7,1)!=1 or not isinstance(identifier,bytes):raise ValueError('Inventory entry checkpoint only supports ordinary campaign battles')
 from activities import mission_key,MISSIONS
 from smart_snapshot import mission_cost
 mission=MISSIONS.get(mission_key(decode(identifier)),{});cost=mission_cost(identifier,1)
 if mission.get('campaign') not in CAMPAIGNS or not cost:raise ValueError('Inventory entry mission energy cost is unavailable')
 if len(response.get(1,[]))!=1 or not isinstance(response[1][0],bytes) or not response[1][0]:raise ValueError('Acknowledged inventory entry data is unavailable')
 if len(response.get(2,[]))>1 or len(response.get(5,[]))>1:raise ValueError('Ambiguous inventory entry method receipt')
 initial=owner.session._initial;_owned_squad(initial,request,mission['campaign'])
 if getattr(getattr(owner.session,'_resource_receipt_batch',None),'pending',0):raise ValueError('Inventory entry checkpoint cannot overlap a resource batch')
 if len(packets[0])>131072:raise ValueError('Inventory entry update exceeds its supported bound')
 message=decode(packets[0])
 if set(message)-{2,3,4} or len(message.get(2,[]))!=1 or len(message.get(3,[]))!=1:raise ValueError('Unsupported inventory update envelope')
 _number(_one(message,4,0),'dynamic message identity',0,2**31-1)
 update=decode(message[3][0])
 if set(update)-{1,2} or len(update.get(1,[]))!=1 or len(update.get(2,[]))>1:raise ValueError('Inventory entry checkpoint needs one supported credit delta')
 delta_raw=update[1][0];delta=decode(delta_raw)
 if set(delta)-{1,4,6} or len(delta.get(1,[]))!=1 or any(len(delta.get(tag,[]))>1 for tag in (4,6)):raise ValueError('Inventory entry push is not a single credit-only delta')
 credit=decode(delta[1][0])
 # Ordinary credits (currency1) and explicit energy bonuses only.
 # Other native inventory changes keep their current full-stop policy.
 if not credit or set(credit)-{1,15} or len(credit.get(1,[]))>8 or len(credit.get(15,[]))>8:raise ValueError('Inventory entry credit fields are unsupported')
 for coin in map(decode,credit.get(1,[])):
  if set(coin)-{1,2,3} or any(len(v)!=1 for v in coin.values()):raise ValueError('Unsupported inventory entry credit scalar fields')
  if _one(coin,1,1)!=1:raise ValueError('Inventory entry push is not an ordinary credit reward')
 bonuses=_energy_bonuses(delta_raw);player_raw=_one(update,2,b'');player=decode(player_raw)
 if set(player)-{2,3,4,19} or any(len(v)!=1 for tag,v in player.items() if tag!=4):raise ValueError('Unsupported inventory entry player fields')
 before_player=decode(_one(initial,2,b''));ally=_one(before_player,19)
 if type(ally) is not int or str(ally)!=str(owner.profile.get('allyCode')) or not text(initial,1):raise ValueError('Native inventory entry account identity is unavailable')
 if 19 in player and _one(player,19)!=ally:raise ValueError('Inventory entry player identity changed')
 if 2 in player:_number(_one(player,2),'player XP')
 if 3 in player:_number(_one(player,3),'player level',1,85)
 energy_kinds=set()
 for energy in map(decode,player.get(4,[])):
  if set(energy)-{1,2,3,4,6} or any(len(v)!=1 for v in energy.values()):raise ValueError('Unsupported inventory entry absolute energy fields')
  kind=_number(_one(energy,1,1),'absolute energy kind',1,20)
  if kind in energy_kinds:raise ValueError('Ambiguous inventory entry absolute energy')
  for tag in (2,3,4,6):_number(_one(energy,tag,0),'absolute energy value')
  energy_kinds.add(kind)
 if any(amount and kind not in energy_kinds for kind,amount in bonuses.items()):raise ValueError('Inventory entry energy bonus lacks an absolute player energy record')
 reply_player=decode(_one(response,5,b''))
 duplicate=(delta_raw in response.get(2,[]) and all(reply_player.get(tag)==values for tag,values in player.items()))
 method_bonuses={}
 for raw in response.get(2,[]):
  for kind,amount in _energy_bonuses(raw).items():method_bonuses[kind]=method_bonuses.get(kind,0)+amount
 return dict(other=[raw for raw in messages if raw is not packets[0]],delta=delta_raw,player=player_raw,bonuses=bonuses,methodBonuses=method_bonuses,duplicate=duplicate,
   beforeInitial=copy.deepcopy(initial),beforeProfile=copy.deepcopy(owner.profile),cost=cost,ally=ally,playerId=text(initial,1),
   acknowledgementTime=getattr(owner.session,'server_time',owner.profile.get('serverTime')),messages=list(messages))

def _guard_fresh(owner,plan,candidate,fresh,bonuses):
 actual=owner.session._initial;player=decode(_one(actual,2,b''))
 if text(actual,1)!=plan['playerId'] or _one(player,19)!=plan['ally'] or str(fresh.get('allyCode'))!=str(plan['ally']):raise ValueError('Inventory entry fresh account identity did not match')
 now=fresh.get('serverTime');ack=plan['acknowledgementTime']
 if type(now) not in (int,float) or type(ack) not in (int,float) or not math.isfinite(now) or not 0<=now-ack<=MAX_CLOCK_SECONDS:raise ValueError('Inventory entry checkpoint clock is stale')
 if _wallet(fresh)<_wallet(plan['beforeProfile']):raise ValueError('Inventory entry spent unexpected crystals')
 if (fresh.get('level'),fresh.get('xp'))!=(candidate.get('level'),candidate.get('xp')):raise ValueError('Inventory entry saved player level or XP did not match')
 before={row['type']:row for row in plan['beforeProfile'].get('energy',[])}
 after={row['type']:row for row in fresh.get('energy',[])}
 expected={row['type']:row for row in candidate.get('energy',[])}
 kind,cost=plan['cost']
 if kind not in before or set(before)!=set(after) or set(expected)!=set(after):raise ValueError('Inventory entry energy records did not match')
 elapsed=max(0,now-plan['beforeProfile'].get('serverTime',now))
 for energy_type,old in before.items():
  actual_energy=after[energy_type];quoted=expected[energy_type];rate=old.get('regenSeconds',0)
  allowance=int(elapsed/rate)+1 if rate and rate>0 else 1
  amount=old['current']-(cost if energy_type==kind else 0)+bonuses.get(energy_type,0)
  if not 0<=actual_energy['current']-amount<=allowance:raise ValueError('Inventory entry saved energy did not match its known mission debit and explicit bonuses')
  if (actual_energy.get('maximum'),actual_energy.get('regenSeconds'))!=(quoted.get('maximum'),quoted.get('regenSeconds')):raise ValueError('Inventory entry energy maximum or regeneration changed unexpectedly')
 if owner.daily_period is not None and owner.daily_period.reached(now):raise ValueError('Inventory entry crossed the native daily reset')

def confirm(owner,plan,initial,profile,overflow_mods,crystal_debits):
 """Compare a single fresh native account to exact qualified candidates."""
 if crystal_debits:raise ValueError('Inventory entry method receipt debited crystals')
 from smart_snapshot import inventory_delta,player_update
 candidates=[]
 if plan['duplicate']:candidates.append((copy.deepcopy(initial),copy.deepcopy(profile),dict(overflow_mods),plan['methodBonuses']))
 pushed=copy.deepcopy(initial);pushed_overflow=dict(overflow_mods)
 actual_bonuses=inventory_delta(pushed,plan['delta'],allow_unlocks=False,mod_overflow=pushed_overflow,now=plan['acknowledgementTime'])
 if actual_bonuses!=plan['bonuses']:raise ValueError('Inventory entry energy bonus projection did not match')
 if plan['player']:player_update(pushed,plan['player'],allow_level_change=True)
 pushed_profile=profile_from_initial(owner.session,pushed);bonuses=dict(plan['methodBonuses'])
 for kind,amount in plan['bonuses'].items():bonuses[kind]=bonuses.get(kind,0)+amount
 candidates.append((pushed,pushed_profile,pushed_overflow,bonuses))
 session=owner.session;owner._inventory_entry_attempted=True
 original_snapshot=getattr(session,'_smart_snapshot',None);original_packet=getattr(session,'_last_battle_start_data',None)
 session._account_read_cache=None;session._account_enriched_cache=None;session._smart_snapshot=None
 try:
  try:fresh=account_snapshot(session)
  except Exception:raise ValueError('Inventory entry native checkpoint failed; the acknowledged entry was not repeated') from None
 finally:
  session._smart_snapshot=original_snapshot;session._last_rpc_updates=plan['messages']
  if original_packet is not None:session._last_battle_start_data=original_packet
 owner.stats['inventoryEntrySnapshots']=owner.stats.get('inventoryEntrySnapshots',0)+1
 saved=(getattr(owner,'initial',copy.deepcopy(plan['beforeInitial'])),owner.profile,owner._mod_overflow,owner.valid,owner.dirty)
 matched=False
 try:
  for candidate,candidate_profile,candidate_overflow,energy_bonuses in candidates:
   try:
    _guard_fresh(owner,plan,candidate_profile,fresh,energy_bonuses)
    owner.initial=candidate;owner.profile=candidate_profile;owner._mod_overflow=candidate_overflow
    owner.check(fresh);matched=True;break
   except (RuntimeError,ValueError,TypeError,KeyError,IndexError):continue
  if not matched:raise ValueError('Inventory entry native state matched neither a proven duplicate nor the supported credit receipt')
  # The selected candidate was checked immediately above against this same
  # immutable native read. Observe it once without running the verifier twice.
  owner.valid=True;owner.dirty=False;owner.observe(fresh)
  owner.initial=copy.deepcopy(session._initial);owner.stop_reason=None;owner.reconciliation_issues=[]
 except BaseException:
  owner.initial,owner.profile,owner._mod_overflow,owner.valid,owner.dirty=saved
  owner.stats['remoteSnapshots']+=1
  raise
 from operation_log import emit
 emit('Inventory update at campaign entry verified by one fresh account checkpoint; the original battle entry was retained','success')
