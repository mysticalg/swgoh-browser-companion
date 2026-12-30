"""Credit-only native mod enhancements, with real quest-counter verification."""
import re,uuid,time,json,gzip,math
from pathlib import Path
import objectives,modquests,modmanage,modfarm,traincraft,job_control
from protocol import decode,first,text,field,account_snapshot,finish_snapshot,ALLOWED_METHODS
from farming import balance
from operation_log import emit
ALLOWED_METHODS.update({('StatModRpc','LevelMod'),('ContentRpc','GetMetadata'),('GameRpc','GetGameData')})
# GameConstants.GetStatModLevelXpByRarity 0x1255290, constructor
# 0x125E7EB..0x125E827. LevelCost is StatMod proto field 15, not a
# whole displayed-level cost. LevelMod field 4 buys this many XP increments.
with gzip.open(Path(__file__).with_name('mod-level-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
XP_KEYS={i:'stat-mod-base-xp-rarity-'+name+'-star' for i,name in enumerate(('one','two','three','four','five','six','seven'),1)}
LESSON=re.compile(r'(?:Upgrade \d+ Mods?|Upgrade a Mod \d+ times|Level up Mods \d+ times)\.?',re.I)

class ModDataUnavailable(ValueError):
 """The local XP catalogue cannot qualify a current native quote."""


def _matching_tables(response):
 """Qualify a content update by exact data, never by a guessed version alias."""
 def singular(row,*tags):
  return all(len(row.get(tag,()))<=1 for tag in tags)
 definitions={};tables={}
 try:
  for raw in response.get(29,[]):
   row=decode(raw);key=text(row,1)
   if not key or key in definitions or not singular(row,1,2,3,4,10):return False
   definitions[key]=dict(slot=first(row,2,2),setId=text(row,3),rarity=first(row,4,1),xpTable=text(row,10))
  if definitions!=DATA['definitions']:return False
  for raw in response.get(3,[]):
   table=decode(raw);key=text(table,1)
   if key not in DATA['tables']:continue
   if key in tables or not singular(table,1):return False
   values={}
   for item in table.get(2,[]):
    row=decode(item);index=str(first(row,1))
    if index in values or not singular(row,1,2) or set(row)-{1,2}:return False
    values[index]=first(row,2)
   tables[key]=values
  return tables==DATA['tables']
 except (TypeError,KeyError,ValueError,IndexError):return False


def _verified_catalogue(session,cached):
 version=cached.get('version','')
 if version==DATA['version']:return True
 if not re.fullmatch(r'\d+\.\d+\.\d+:[A-Za-z0-9_-]{16,64}',version):return False
 if 'qualified' not in cached:
  # Public GameDataItemsEnum.AllTables | StatMod. Pin the exact version
  # supplied by GetMetadata. Retain no native assets or raw responses.
  cached['qualified']=False
  emit('Checking current mod definitions and XP thresholds before spending credits')
  response=session.rpc('GameRpc','GetGameData',field(1,version)+field(2,'StandaloneWindows64')+field(5,32|33554432))
  cached['qualified']=_matching_tables(response)
 return cached['qualified']


def runtime_config(session):
 """Read live overrides once per hour, not after every enhancement."""
 cached=getattr(session,'_mod_level_config',None)
 if not cached or time.monotonic()-cached['loadedAt']>=3600:
  specs=field(2,'StandaloneWindows64')+field(13,'0.41.1')+field(14,'0.41.2125546')+field(15,'ROW')
  result=session.rpc('ContentRpc','GetMetadata',field(1,specs)+field(2,1))
  config={text(c,1):text(c,2) for c in map(decode,result.get(1,[])) if text(c,1) in XP_KEYS.values()}
  cached=dict(loadedAt=time.monotonic(),version=text(result,10),config=config);session._mod_level_config=cached
 config=dict(cached['config'])
 if not _verified_catalogue(session,cached):raise ModDataUnavailable('Current mod XP tables do not match this helper catalogue')
 for raw in session._initial.get(4,[]):
  entry=decode(raw)
  if text(entry,1) in XP_KEYS.values():config[text(entry,1)]=text(entry,2)
 xp={}
 for rarity,key in XP_KEYS.items():
  value=config.get(key,'')
  if not re.fullmatch(r'[1-9]\d{0,6}',value):raise ModDataUnavailable('Current native mod XP configuration is unavailable')
  xp[rarity]=int(value)
 return xp

def plans(initial,profile):
 rows=[]
 for parent in objectives.overview(initial,profile['serverTime']):
  if parent['claimed'] or parent.get('ready') or parent.get('passGated') or parent.get('claimBlocked'):continue
  children=[t for t in parent.get('tasks',[]) if LESSON.fullmatch(t.get('description','')) and t.get('target',0)>0]
  for task in children or [parent]:
   if task.get('claimed') or task.get('target',0)<=task.get('current',0) or not LESSON.fullmatch(task.get('description','')):continue
   rows.append(dict(id=task['id'],parentId=parent['id'],activity=task['description'],current=task.get('current',0),target=task['target']))
 return rows

def counter(initial,profile,id):
 for q in objectives.overview(initial,profile['serverTime']):
  for row in [q,*q.get('tasks',[])]:
   if row['id']==id:return row.get('current',0),row.get('claimed',False)
 return None,False

def promotion_preparations(initial,profile):
 rows=[]
 for row in modquests.plans(initial,profile):
  if not row.get('blocked'):continue
  generic=bool(row.get('generic'));promotion=row.get('method')=='PromoteMod'
  if not generic and (row.get('rarity') not in (5,6) or type(row.get('tier'))!=int):continue
  id=row.get('taskId') or row['id'];current,claimed=counter(initial,profile,id)
  requirement=dict(generic=True) if generic else dict(rarity=row['rarity'],tier=row['tier'],method=row.get('method','TierMod'))
  if current is not None and not claimed:rows.append(dict(id=id,parentId=row['id'],activity=row['activity'],current=current,target=current+1,preparation=True,promotion=promotion,sliceRequirement=requirement))
 return rows

def quote(initial,profile,credits,xp_config,remaining=None,promotion=False,slice_requirement=None,diagnostics=None):
 choices=[]
 def reject(reason):
  if diagnostics is not None:diagnostics[reason]=diagnostics.get(reason,0)+1
 inventory=decode(first(initial,5,b''));materials=traincraft.counts(inventory,5)
 owner_gear={text(u,1):first(u,19,1) for u in map(decode,inventory.get(1,[]))}
 for id,(mod,owner) in modmanage.inventory(initial).items():
  definition=DATA['definitions'].get(text(mod,2),{});rarity=definition.get('rarity');speed=modquests.verified_speed(mod);cost=decode(first(mod,15,b''));amount=first(cost,2)
  if slice_requirement and not slice_requirement.get('generic') and (rarity!=slice_requirement['rarity'] or first(mod,5,1)!=slice_requirement['tier']):continue
  if not id or rarity not in (5,6) or not 1<=first(mod,4)<15:reject('Mod is not an owned five/six-dot candidate below level 15');continue
  if speed is None or speed<=0:reject('Verified positive speed is unavailable');continue
  if first(cost,1,1)!=1 or amount<=0:reject('Native credit cost per XP increment is unavailable');continue
  if amount>min(credits,balance(profile,1)):reject('One XP increment exceeds the credit allowance');continue
  reserved=0
  preparing=promotion or slice_requirement is not None
  if preparing:
   requirement=slice_requirement or dict(rarity=5,tier=5,method='PromoteMod')
   if not requirement.get('generic') and (rarity!=requirement['rarity'] or first(mod,5,1)!=requirement['tier']):continue
   if requirement.get('generic') and (modquests.verified_speed(mod,secondary_only=True) or 0)<=0:continue
   promote=promotion or requirement.get('method')=='PromoteMod'
   recipe=modquests.PROMOTIONS.get(text(mod,2),{}).get('recipe') if promote else modquests.DATA.get(text(mod,2),{}).get('tiers',{}).get(str(first(mod,5,1)))
   if not recipe or not recipe.get('ingredients'):reject('Native slicing recipe is unavailable');continue
   if promote and (rarity!=5 or first(mod,5,1)!=5 or owner and owner_gear.get(owner,0)<12):reject('Six-dot promotion needs an unequipped mod or gear-12 owner');continue
   if not promote and first(mod,11):continue
   if recipe.get('craftRequirement') or recipe.get('requiredEraLevel') or recipe.get('unlockLevel',0)>profile.get('level',0):continue
   valid=True
   for ingredient in recipe.get('ingredients',[]):
    quantity=ingredient.get('minQuantity',0)
    if quantity<=0 or quantity!=ingredient.get('maxQuantity'):valid=False;break
    if ingredient['type']==7:
     if materials.get(ingredient['id'],0)<quantity:reject('Owned slicing materials are insufficient');valid=False;break
    elif ingredient['type']==3 and ingredient['id']=='GRIND':reserved+=quantity
    else:valid=False;break
   if not valid:continue
  table={int(k)+1:v for k,v in DATA['tables'].get(definition.get('xpTable'),{}).items()};level=first(mod,4);xp=first(mod,14);gain=xp_config.get(rarity,0)
  if set(table)!=set(range(1,16)) or gain<=0 or not table[level]<=xp<table[level+1]:reject('Current native XP state or table is inconsistent');continue
  target=min(15,level+remaining) if remaining else 15
  # Buy as many native XP increments as needed for the requested displayed
  # levels, bounded by owned credits. A partial level remains useful, but it
  # is not reported as quest completion until its real counter advances.
  count=min(math.ceil((table[target]-xp)/gain),min(credits,balance(profile,1))//amount)
  if preparing and (count*gain+xp<table[15] or count*amount+reserved>min(credits,balance(profile,1))):reject('Combined level-15 and slicing credit allowance is insufficient');continue
  if count<=0:continue
  expected=min(table[15],xp+count*gain);new_level=max(k for k,v in table.items() if v<=expected)
  choices.append(dict(id=id,name=modfarm.mod_name(mod),definition=text(mod,2),level=level,xp=xp,tier=first(mod,5,1),owner=owner,speed=speed,cost=amount*count,unitCost=amount,count=count,gain=gain,expectedXp=expected,expectedLevel=new_level,promotionCreditsReserved=reserved,sliceCreditsReserved=reserved))
 return min(choices,key=lambda r:(-r['speed'],r['cost'],-r['level'],r['id']),default=None)

def run(session,payload,progress,enrich_result=True):
 if set(payload)-{'creditLimit','maxUpgrades','questOnly','previewOnly'}:raise ValueError('Unknown mod enhancement setting')
 limit=payload.get('creditLimit',0);maximum=payload.get('maxUpgrades',100);quest_only=payload.get('questOnly',True);preview_only=payload.get('previewOnly',False)
 if type(limit)!=int or not 0<=limit<=10**12 or type(maximum)!=int or not 1<=maximum<=1000 or type(quest_only)!=bool or type(preview_only)!=bool:raise ValueError('Choose valid owned-credit mod enhancement limits')
 profile=account_snapshot(session);spent=0;crystals=0;results=[];error=None;telemetry=str(uuid.uuid4());config=None
 if profile.get('level',0)<50:return profile,dict(results=[],creditsSpent=0,creditLimit=limit,crystalsSpent=0,error=None,running=False,reason='Mods unlock at player level 50',previewOnly=preview_only)
 paused=getattr(session,'_mod_level_quests_paused',set());session._mod_level_quests_paused=paused
 for _ in range(maximum):
  job_control.checkpoint();lessons=plans(session._initial,profile);lesson=next((q for q in lessons if (q['id'],q['current']) not in paused),None)
  if lesson is None and quest_only:lesson=next(iter(promotion_preparations(session._initial,profile)),None)
  if quest_only and lesson is None:break
  if min(limit-spent,balance(profile,1))<=0:break
  if config is None:
   try:config=runtime_config(session)
   except job_control.JobCancelled:raise
   except ModDataUnavailable as failure:
    reason=f'{failure}. No enhancement attempted.'
    results.append(dict(activity=lesson['activity'] if lesson else 'Owned mod enhancement',status='blocked',reason=reason))
    emit(reason,'info')
    break
   except Exception:error='Current mod XP configuration could not be confirmed; no enhancements attempted';break
  preparation=bool(lesson and lesson.get('preparation'))
  diagnostics={}
  row=quote(session._initial,profile,limit-spent,config,lesson['target']-lesson['current'] if lesson and not preparation else None,promotion=preparation and lesson.get('promotion',True),slice_requirement=lesson.get('sliceRequirement') if preparation else None,diagnostics=diagnostics)
  if row is None:
   if lesson:results.append(dict(activity=lesson['activity'],status='blocked',reason='No useful owned mod of the required slice rarity/tier can reach level 15 with its native materials, owner requirements and full credit reserve already available' if preparation else 'No useful owned five/six-dot mod can be enhanced within the remaining credit limit',prerequisiteChecks=diagnostics))
   break
  if preview_only:
   results.append(dict(activity=lesson['activity'] if lesson else 'Owned mod enhancement',status='preview',modId=row['id'],definition=row['definition'],levelBefore=row['level'],level=row['expectedLevel'],creditsRequired=row['cost'],sliceCreditsReserved=row['sliceCreditsReserved'],increments=row['count'],preparation=preparation));break
  currencies={c['type']:c['quantity'] for c in profile['currencies']};materials=traincraft.counts(decode(first(session._initial,5,b'')),5);before=modmanage.inventory(session._initial)
  emit(f"Mod enhancement · {row['name']} · level {row['level']} → {row['expectedLevel']} · {row['count']} XP increments in one request · {row['cost']:,} credits"+(f" · {lesson['activity']} {lesson['current']}/{lesson['target']}" if lesson else ''))
  try:
   session.rpc('StatModRpc','LevelMod',field(1,row['id'])+field(3,telemetry)+field(4,row['count']));profile=account_snapshot(session)
  except job_control.JobCancelled:raise
  except Exception:error='Mod enhancement could not be confirmed; stopped without retrying';break
  after=modmanage.inventory(session._initial);mod,owner=after.get(row['id'],({},None));debit=currencies.get(1,0)-balance(profile,1);spent+=max(0,debit);crystals+=max(0,currencies.get(2,0)-balance(profile,2))
  xp=first(mod,14);level=first(mod,4)
  valid=owner==row['owner'] and text(mod,2)==row['definition'] and first(mod,5,1)==row['tier'] and level==row['expectedLevel'] and xp==row['expectedXp'] and set(before)==set(after) and materials==traincraft.counts(decode(first(session._initial,5,b'')),5) and all(v-balance(profile,k)==(row['cost'] if k==1 else 0) for k,v in currencies.items())
  current,claimed=counter(session._initial,profile,lesson['id']) if lesson else (None,False);advanced=preparation or not lesson or claimed or current is not None and current>lesson['current']
  partial=valid and not advanced and level==row['level'] and xp>row['xp']
  results.append(dict(activity=lesson['activity'] if lesson else 'Owned mod enhancement',questId=lesson['id'] if lesson else None,modId=row['id'],credits=row['cost'],increments=row['count'],before=lesson['current'] if lesson else None,current=current,levelBefore=row['level'],level=level,xpBefore=row['xp'],xp=xp,status='prerequisite verified' if preparation and valid else 'progress verified' if valid and advanced else 'XP preparation verified' if partial else 'unverified'))
  if not valid or not advanced and not partial:
   if lesson:paused.add((lesson['id'],lesson['current']))
   error='Mod enhancement result, credit cost or quest counter did not match the preview; stopped without retrying';break
  emit(f"Mod enhancement verified · {row['cost']:,} credits · XP {row['xp']} → {xp}"+(' · level-15 slicing prerequisite ready' if preparation else f" · quest {lesson['current']} → {current}/{lesson['target']}" if lesson else '')+(' · displayed level not reached yet' if partial else ''),'success')
  progress(dict(results=list(results),creditsSpent=spent,running=True))
  if preparation:break # Yield to the reserved slice before another enhancement.
 return (finish_snapshot(session,profile) if enrich_result else profile),dict(results=results,creditsSpent=spent,creditLimit=limit,crystalsSpent=crystals,error=error,running=False,previewOnly=preview_only)
