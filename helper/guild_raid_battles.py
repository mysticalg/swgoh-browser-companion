"""Free legacy raid participation through the existing client-reported outcome route.

This is not turn simulation. A bounded partial outcome is declared against
native entered opponent identities and the current legacy damage-to-points rule.
The returned saved score is verified. No next phase, maximum health or modern
raid score policy is invented.
"""
import copy,gzip,hashlib,json,math,threading,uuid
from decimal import Decimal,InvalidOperation
from pathlib import Path
import job_control,runtime_config
from protocol import decode,first,text,field,account_snapshot,native_session,ALLOWED_METHODS,RpcError
from activities import mission_key
from events import event_squad,legacy_entry,entry_limit
from free_rewards import seconds,CATALOGUE
from operation_log import emit

with gzip.open(Path(__file__).with_name('smart-credit-raid-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
ALLOWED_METHODS.add(('GuildRpc','GetGuildRaidStatuses'))
_lock=globals().get('_lock') or threading.RLock()
PENDING={'starting','finishing','uncertain'}
FINAL={'verified','rejected','no-progress'}
REVISION='legacy-raid-native-damage-points-v3'
POINT_KEY='legacy_raidboss_damage_point_conversion'

def scoring_supported(mission):
 structure=mission.get('pointsStructure') or {}
 effect=DATA.get('legacyPointEffects',{}).get('hiddenability_'+POINT_KEY,{})
 return ([r.get('id') for r in structure.get('blackboardPointSource',[])]==[POINT_KEY]
  and not structure.get('modifier') and effect.get('type')==35 and effect.get('blackboardName')==POINT_KEY
  and effect.get('contextMultiplierDecimal')==10000 and effect.get('additiveAmountDecimal')=='0')

def encode(row):return b''.join(field(tag,v) for tag,values in row.items() for v in values)

def _guild(initial):return decode(first(initial,40,b''))

def status_rows(initial):
 player=text(initial,1);guild=_guild(initial);out=[]
 for raw in guild.get(4,[]):
  raid=decode(raw);members=[decode(r) for r in raid.get(23,[]) if text(decode(r),1)==player]
  if len(members)>1:raise ValueError('Duplicate native raid member')
  member=members[0] if members else {}
  out.append(dict(id=text(raid,1),instance=text(raid,11),identifier=first(raid,10,b''),state=first(raid,17,1),endsAt=seconds(first(raid,2)),
   encounter=text(raid,25),score=first(member,2),attempts=first(member,4),attemptsKnown=4 in member,participated=bool(first(raid,15)),eligible=bool(first(raid,19)),raw=raid))
 return out

def context(row):return row['id'],row['instance']

def merge_status(initial,rows,*,replace=False):
 guild=_guild(initial)
 if not text(decode(first(guild,1,b'')),1):raise ValueError('A native guild is required')
 validated=[];seen=set()
 for raw in rows:
  row=decode(raw);key=(text(row,1),text(row,11))
  if not all(key) or key in seen or set(row)-set(range(1,33)):raise ValueError('Unsupported native raid status')
  if any(type(first(row,k)) is not int or first(row,k)<0 for k in (2,17,28)):raise ValueError('Invalid native raid counters')
  seen.add(key);validated.append(raw)
 old=[] if replace else [r for r in guild.get(4,[]) if (text(decode(r),1),text(decode(r),11)) not in seen]
 guild[4]=old+validated;initial[40]=[encode(guild)]

def refresh(session,profile):
 reply=session.rpc('GuildRpc','GetGuildRaidStatuses',b'')
 if not isinstance(reply,dict) or set(reply)-{1,2,3,4}:raise ValueError('Unsupported raid status response')
 initial=copy.deepcopy(session._initial);merge_status(initial,reply.get(1,[]),replace=True)
 profile=copy.deepcopy(profile);profile['serverTime']=max(profile['serverTime'],getattr(session,'server_time',profile['serverTime']))
 local=getattr(session,'_smart_snapshot',None)
 if local is not None:
  if not local.valid:raise ValueError('Raid status cannot authorize more account mutations before reconciliation')
  local.commit(initial,copy.deepcopy(profile));profile=account_snapshot(session)
 else:session._initial=initial
 return profile

def _available_inventory(initial,raid):
 used={text(decode(raw),1) for raw in raid['raw'].get(9,[]) if text(decode(raw),1)}
 inventory=decode(first(initial,5,b''));units=[r for r in inventory.get(1,[]) if text(decode(r),1) not in used]
 copied=dict(initial);inventory[1]=units;copied[5]=[encode(inventory)];return copied

def plan(initial,profile,raid):
 now=profile['serverTime'];meta=DATA['raids'].get(raid['id'],{});m=DATA['missions'].get(mission_key(decode(raid['identifier'])),{}) if raid['identifier'] else {}
 reason=None
 if raid['state']!=1 or raid['endsAt']<=now:reason='Raid is not open'
 elif not raid['instance'] or not raid['eligible']:reason='This account is not eligible for this raid instance'
 elif text(initial,1) in [v.decode() for v in raid['raw'].get(29,[])]:reason='The game marked this member ineligible'
 elif not meta.get('legacyRaid') or not m or m['raidId']!=raid['id']:reason='This raid requires a different supported score route'
 elif m['cost'] or m['supplied'] or m['requirementIds'] or any(m['cooldowns']):reason='Raid entry has unsupported costs or requirements'
 elif not scoring_supported(m):reason='The current native raid point conversion is unsupported'
 cap=0
 if not reason:
  caps=[CATALOGUE['dailyCaps'].get(k,{}) for k in m['capKeys']]
  if any(not c for c in caps):reason='Native raid attempt limit is unavailable'
  else:
   cap=min([5]+[c['maxActions'] for c in caps if c.get('maxActions',0)>0])
   if raid['attemptsKnown'] and raid['attempts']>=cap:reason='Available raid attempts are already used'
   mission_id=mission_key(decode(raid['identifier'])).split(':')
   limit_mission=dict(zip(('campaign','map','node','difficulty','mission'),mission_id));limit_mission['difficulty']=int(limit_mission['difficulty'])
   for key in m['capKeys']:
    limit=entry_limit(initial,limit_mission|dict(cap=key,cooldown=''),now)
    if limit:reason=limit['reason'];break
 team=None
 if not reason:
  initial=_available_inventory(initial,raid)
  team=event_squad(initial,legacy_entry(initial,dict(requirements=m['rules'],combat=m['combat'])),meta['squadType'])
  if not team:reason='No unused owned squad meets the native raid requirements'
 return dict(raidId=raid['id'],instance=raid['instance'],score=raid['score'],attempts=raid['attempts'],maximumAttempts=cap,
  available=not reason,reason=reason,team=team,identifier=raid['identifier'],name=__import__('inbox').localize(meta.get('nameKey','')) or raid['id'])

def _journal(session):
 if native_session(session) and getattr(session,'endpoint',None):
  player=text(session._initial,1)
  if not player:raise ValueError('A confirmed raid account is required')
  path=runtime_config.data_directory()/'raid-attempts'/(hashlib.sha256(player.encode()).hexdigest()+'.json')
  try:value=json.loads(path.read_text(encoding='utf8'))
  except FileNotFoundError:value=dict(schema=1,attempts={})
 else:path=None;value=copy.deepcopy(getattr(session,'_raid_journal',dict(schema=1,attempts={})))
 if not isinstance(value,dict) or set(value)!={'schema','attempts'} or value['schema']!=1 or not isinstance(value['attempts'],dict) or len(value['attempts'])>1000:raise ValueError('Raid history needs inspection; no battle sent')
 for token,row in value['attempts'].items():
  if len(token)!=32 or not isinstance(row,dict) or set(row)!={'raid','instance','score','attempts','state','requestHash','revision'} or row['state'] not in PENDING|FINAL:raise ValueError('Raid history needs inspection; no battle sent')
 return path,value

def _save(session,path,value):
 if path is not None:
  path.parent.mkdir(exist_ok=True,parents=True);temp=path.with_suffix('.tmp');temp.write_text(json.dumps(value,indent=2),encoding='utf8');temp.replace(path)
 else:session._raid_journal=copy.deepcopy(value)

def prepared_plans(session,profile):
 _,journal=_journal(session);out=[]
 for raid in status_rows(session._initial):
  p=plan(session._initial,profile,raid)
  held=[r for r in journal['attempts'].values() if (r['raid'],r['instance'])==context(raid)]
  consumed=sum(r['state'] in ('verified','no-progress') for r in held)
  if p['available'] and max(raid['attempts'],consumed)>=p['maximumAttempts']:
   p.update(available=False,reason='Available raid attempts are already used' if raid['attemptsKnown'] and raid['attempts']>=p['maximumAttempts'] else "Companion's five-entry limit for this raid is reached")
  elif p['available'] and any(r['state']=='no-progress' and r['revision']==REVISION and raid['score']<=r['score'] for r in held):
   p.update(available=False,reason='This raid score route did not advance; automatic retries paused')
  out.append((raid,p))
 return out

def begin(session,raid,request):
 with _lock:
  path,value=_journal(session)
  for row in value['attempts'].values():
   if (row['raid'],row['instance'])!=context(raid):continue
   if row['state'] in PENDING:
    if raid['score']>row['score'] and (not raid['attemptsKnown'] or raid['attempts']>row['attempts']):row['state']='verified'
    else:raise ValueError('An earlier raid attempt is unconfirmed; no automatic replay')
   if row['state']=='no-progress' and row['revision']==REVISION and raid['score']<=row['score']:raise ValueError('This raid score route did not advance; automatic retries paused')
  token=uuid.uuid4().hex
  value['attempts'][token]=dict(raid=raid['id'],instance=raid['instance'],score=raid['score'],attempts=raid['attempts'],state='starting',requestHash=hashlib.sha256(request).hexdigest(),revision=REVISION)
  _save(session,path,value);return token

def mark(session,token,state):
 with _lock:
  path,value=_journal(session)
  if token not in value['attempts'] or state not in PENDING|FINAL:raise ValueError('Raid attempt history changed')
  value['attempts'][token]['state']=state;_save(session,path,value)

def entry_context(session,payload):
 held=getattr(session,'_raid_battle_context',None)
 return bool(held and held['request']==payload and first(decode(payload),7)==4)

def entered_summary(packet):
 data=decode(packet)
 return dict(index=first(data,10),encounters=[dict(id=text(e,3),cells=[dict(id=text(c,1),definition=text(c,2),progress=bool(first(c,11)),role=first(c,12,1)) for c in map(decode,decode(first(e,1,b'')).get(1,[]))],states=[dict(id=text(s,1),health=first(s,8,None),shield=first(s,16,None),healthPercent=text(s,5),deployed=bool(first(s,15))) for s in map(decode,e.get(2,[]))]) for e in map(decode,data.get(4,[]))],units=[dict(id=text(u,1),abilities=[text(decode(a),1) for a in u.get(62,[])]) for u in map(decode,data.get(11,[]))])

def apply_finish(session,initial,payload,response):
 held=getattr(session,'_raid_battle_context',None);request=decode(payload)
 if not held or first(request,7)!=4 or first(decode(first(request,2,b'')),4,b'')!=getattr(session,'_last_raid_battle_data',None):raise ValueError('Raid finish is outside its owned entry context')
 rows=response.get(12,[])
 if rows:
  if len(rows)!=1 or (text(decode(rows[0]),1),text(decode(rows[0]),11))!=(held['raidId'],held['instance']):raise ValueError('Raid finish belongs to another raid instance')
  merge_status(initial,rows)
 guild=_guild(initial)
 for source,target in ((14,5),(15,7)):
  if response.get(source):
   if len(response[source])!=1:raise ValueError('Ambiguous returned guild state')
   guild[target]=list(response[source])
 initial[40]=[encode(guild)]
 return bool(rows)

def finish_payload(packet,team,mission):
 """Declare a 1% partial loss, retaining actual identities and supplied pool units.

 Health percentages retain their native scale; integral health is reduced
 consistently. Only progress-item health damage receives the native 1:1 legacy
 point conversion. Player maximum pools are not fabricated.
 The partial result leaves the shared raid open for the other guild members.
 """
 if not scoring_supported(mission):raise ValueError('No supported native legacy raid point source')
 data=decode(packet);encounters=[decode(r) for r in data.get(4,[])];index=first(data,10)
 if type(index) is not int or not 0<=index<len(encounters):raise ValueError('No unique entered raid encounter')
 encounter=encounters[index]
 encounter_id=text(encounter,3);metadata=[r for r in mission['encounters'] if r['encounterId']==encounter_id]
 if not encounter_id or len(metadata)!=1:raise ValueError('The entered raid encounter has no unique native point limit')
 limit=int(metadata[0]['pointsToComplete'])-first(encounter,4)-1
 if limit<=0:raise ValueError('The current raid phase has no bounded partial score remaining')
 cells=[decode(r) for r in decode(first(encounter,1,b'')).get(1,[])]
 definitions={text(u,1):u for u in map(decode,data.get(11,[]))}
 ids=[text(c,1) for c in cells];states={text(decode(r),1):decode(r) for r in encounter.get(2,[])}
 if not ids or len(set(ids))!=len(ids) or not all(ids) or not set(ids)<=states.keys():raise ValueError('Raid enemy health was not supplied for the actual entered cells')
 opponents=[];changed=0;raw_score=0
 for cell,identity in zip(cells,ids):
  state=copy.deepcopy(states[identity])
  state[7]=[int(bool(first(cell,11)))];state[15]=[first(state,15,int(first(cell,12,1) not in (3,5)))]
  try:percent=Decimal(text(state,5))
  except InvalidOperation:raise ValueError('Native raid health percentage is unavailable') from None
  if not percent.is_finite() or percent<0:raise ValueError('Invalid native raid health')
  if percent>0 and first(cell,11):
   definition=definitions.get(text(cell,2),{})
   refs={text(decode(a),1) for a in definition.get(62,[])}
   if not refs&{'hiddenability_'+POINT_KEY,'hiddenability_'+POINT_KEY+'_nihilus'}:raise ValueError('The entered progress unit has no native legacy damage conversion')
   remaining=percent*Decimal('0.99')
   if 8 in state:
    health=first(state,8)
    if type(health) is not int or health<=0:raise ValueError('Inconsistent native raid health')
    state[8]=[max(1,health-(health+99)//100)];remaining=percent*Decimal(first(state,8))/Decimal(health)
    if first(cell,11):
     # A declared health hit follows protection depletion. Nihilus explicitly
     # requires this in generic_query_no_protection_self. Shield damage never
     # contributes to the legacy score and no maximum shield is fabricated.
     try:shield=Decimal(text(state,9) or '0')
     except InvalidOperation:raise ValueError('The native scored raid shield pool is invalid') from None
     if not shield.is_finite() or shield<0 or type(first(state,16)) is not int or first(state,16)<0:raise ValueError('The native scored raid shield pool is invalid')
     state[9]=[b'0'];state[16]=[0]
     raw_score+=health-first(state,8)
   elif first(cell,11):raise ValueError('Integral health is required for native legacy damage points')
   state[5]=[format(remaining,'f').encode()]
   changed+=1
  opponents.append(encode(state))
 if not changed:raise ValueError('No live entered raid opponent can receive a partial outcome')
 maximum=mission.get('maxPointsPerAttempt',0)
 if type(maximum) is not int or maximum<0:raise ValueError('Invalid native raid attempt score cap')
 raw_score=min(raw_score,limit,maximum or limit)
 if not 0<raw_score<2**31:raise ValueError('No bounded native legacy raid damage points were established')
 players=[text(decode(r),1) for r in decode(team).get(1,[])]
 if not 1<=len(players)<=5 or not all(players) or len(set(players))!=len(players):raise ValueError('Exact owned raid squad is required')
 state=field(3,index)+field(4,packet)+b''.join(field(5,r) for r in opponents)
 state+=b''.join(field(6,field(1,identity)+field(5,'0')+field(8,0)+field(9,'0')+field(16,0)+field(15,1)) for identity in players)
 return field(2,state)+field(3,2)+field(7,4)+field(12,field(1,encounter_id)+field(2,raw_score))+field(13,1)

def run(session,payload,progress):
 if set(payload)-{'maxAttempts','scanOnly'}:raise ValueError('Unknown raid option')
 maximum=payload.get('maxAttempts',5);scan=payload.get('scanOnly',False)
 if type(maximum) is not int or not 1<=maximum<=5 or type(scan) is not bool:raise ValueError('Choose one to five free raid attempts')
 profile=account_snapshot(session);results=[];error=None;attempted=0;pending=[]
 tracker=getattr(session,'_smart_snapshot',None)
 if tracker is None:session._raid_expected=[]
 else:tracker.raid_expected=[]
 if not text(decode(first(_guild(session._initial),1,b'')),1):return profile,dict(results=[dict(activity='Raid attempts',status='skipped',reason='This account is not in a guild')],attempts=0,quotes=[],error=None,crystalsSpent=0,running=False)
 profile=refresh(session,profile)
 for _ in range(maximum):
  plans=prepared_plans(session,profile)
  if scan:break
  row=next(((r,p) for r,p in plans if p['available']),None)
  if not row:break
  # Native BattleControllerGuildRaidModule.SendBattleStartRequest (0x18615a0):
  # Definition.Id -> event_id; GuildRaidStatusDO.InstanceId -> instance_id.
  raid,prepared=row;request=field(1,prepared['identifier'])+field(4,prepared['team'])+field(5,raid['id'])+field(6,raid['instance'])+field(7,4)
  token=None;started=False;wallet={r['type']:r['quantity'] for r in profile['currencies']}
  report=dict(activity=prepared['name'],raidId=raid['id'],instance=raid['instance'],before=raid['score'],attemptsBefore=raid['attempts'],status='entering',clientReported=True,combatSimulated=False)
  try:
   job_control.checkpoint();token=begin(session,raid,request);session._raid_battle_context=dict(request=request,raidId=raid['id'],instance=raid['instance'],token=token)
   entry=session.rpc('BattleRpc','BattleStart',request);started=True;packet=first(entry,1,b'')
   if not packet:raise ValueError('Raid entry returned no battle data')
   session._last_raid_battle_data=packet
   try:finish=finish_payload(packet,prepared['team'],DATA['missions'][mission_key(decode(prepared['identifier']))])
   except ValueError as unsupported:
    from battles import retreat_payload
    mark(session,token,'finishing');session.rpc('BattleRpc','BattleFinish',retreat_payload(packet,4));profile=account_snapshot(session);profile=refresh(session,profile)
    mark(session,token,'no-progress');report.update(status='blocked',reason=str(unsupported)+'; the owned entry was retreated without a score',nativeEntry=entered_summary(packet));results.append(report);break
   mark(session,token,'finishing')
   report['declaredRawScore']=first(decode(first(decode(finish),12,b'')),2)
   reply=session.rpc('BattleRpc','BattleFinish',finish);profile=account_snapshot(session);profile=refresh(session,profile)
   fresh=next((r for r in status_rows(session._initial) if context(r)==context(raid)),None)
   if not fresh or fresh['score']<=raid['score'] or fresh['attemptsKnown'] and fresh['attempts']!=raid['attempts']+1 or not fresh['participated']:
    mark(session,token,'no-progress');raise ValueError('No saved personal raid score increase was confirmed; no further attempt sent')
   if any(next((c['quantity'] for c in profile['currencies'] if c['type']==k),0)<v for k,v in wallet.items()):raise ValueError('A free raid attempt changed held currencies; stopped')
   mark(session,token,'verified');attempted+=1;pending.append((raid['id'],raid['instance'],fresh['score'],fresh['attempts']))
   report.update(status='score verified',score=fresh['score'],scoreGained=fresh['score']-raid['score'],attempts=fresh['attempts'] if fresh['attemptsKnown'] else None,savedAccountConfirmed=True)
   emit(f"{prepared['name']}: raid attempt saved · +{report['scoreGained']:,} · personal score {fresh['score']:,}",'success')
  except BaseException as failure:
   if token:
    mark(session,token,'rejected' if not started and isinstance(failure,RpcError) else 'no-progress' if 'No saved personal raid score' in str(failure) else 'uncertain')
   if not isinstance(failure,Exception):raise
   error=str(failure) or 'Raid result could not be confirmed; no automatic replay';report.update(status='unverified',reason=error);results.append(report);break
  finally:session._raid_battle_context=None
  results.append(report);progress(dict(results=list(results),attempts=attempted,crystalsSpent=0,running=True))
 if tracker is None:session._raid_expected=pending
 else:tracker.raid_expected=pending
 quotes=[{k:v for k,v in p.items() if k not in ('team','identifier')} for r,p in prepared_plans(session,profile)]
 if not results and not scan:results=[dict(activity=q['name'],status='skipped',reason=q['reason']) for q in quotes if not q['available']]
 inputs=[dict(raidId=r['id'],instance=r['instance'],identifier=mission_key(decode(r['identifier'])),encounter=r['encounter'],memberAttemptsKnown=r['attemptsKnown'],exhaustedUnits=len(r['raw'].get(9,[])),
  enemyStates=[dict(id=text(decode(v),1),healthPercent=text(decode(v),5),currentHealth=first(decode(v),8,None),maxHealth=first(decode(v),11,None)) for v in r['raw'].get(8,[])]) for r in status_rows(session._initial)] if scan else None
 return profile,dict(results=results,quotes=quotes,nativeInputs=inputs,retainedEntry=entered_summary(session._last_raid_battle_data) if scan and getattr(session,'_last_raid_battle_data',None) else None,attempts=attempted,crystalsSpent=0,error=error,running=False,**(dict(reconciliationNeeded=True,spendingUncertain=True) if error and any(r['status']=='unverified' for r in results) else {}))

def reconcile(session,expected=None):
 for raid,instance,score,attempts in getattr(session,'_raid_expected',[]) if expected is None else expected:
  actual=next((r for r in status_rows(session._initial) if context(r)==(raid,instance)),None)
  if not actual or actual['score']<score or actual['attempts']<attempts or not actual['participated']:raise ValueError('Saved raid score did not match the final account snapshot; no replay')
