"""Publish confirmed resources without another RPC; reuse adjacent read snapshots.

The existing Session class is patched in place so a linked session survives an
idle feature reload. No authenticated request, payload or credential is stored
in the public progress state.
"""
import copy,functools,sys,time,uuid
import account_inspection

_state=None
_lock=None
RESOURCE_FIELDS=('currencies','energy','serverTime','balanceSyncedAt','balanceRevision','portraitId','level','xp','name','roster','rosterCount')
READ_ONLY_RPC={('AuthRpc','IsSessionActive'),('BattleRpc','GetEvents'),('PlayerRpc','GetPlayerArenaProfile'),('LeaderboardRpc','GetLeaderboard'),('MatchMakingRpc','FindPlayer'),('TerritoryRpc','GetTerritoryMapStatuses')}
_last_resource_balances=globals().get('_last_resource_balances',{})
_CURRENCY_NAMES={1:'Credits',2:'Crystals',4:'Ally points',8:'Galactic Conquest keycards',9:'Episode keycards',10:'Squad Arena tokens',11:'Cantina tokens',12:'Fleet Arena tokens',14:'Galactic War tokens',15:'Sim tickets',16:'Shard Shop currency',17:'Guild tokens',18:'Guild bank currency',19:'Ship building materials',20:'Raid currency Mk I',21:'Raid currency Mk II',22:'Raid currency Mk III',23:'Raid currency Mk IV',24:'Raid currency Mk V',25:'Raid currency Mk VI',26:'Raid currency Mk VII',27:'Raid currency Mk VIII',28:'Raid currency Mk IX',29:'Raid currency Mk X',30:'Raid currency Mk XI',31:'Raid currency Mk XII',32:'Territory Battle currency',33:'Season currency',34:'Territory Battle currency II',35:'Galactic Bundle currency',36:'Light Side currency',37:'Dark Side currency',38:'Galactic Challenge currency',39:'Conquest credits',40:'Datacron currency',41:'Mod reroll currency',42:'Territory Battle currency III',43:'Raid currency Mk I',44:'Raid currency Mk II',45:'Raid currency Mk III',46:'Raid currency Mk IV',47:'Galactic Legend event currency',48:'Episode currency',49:'Era currency',50:'Era upgrade currency',51:'Arena currency'}
_ENERGY_NAMES={1:'Regular energy',3:'Fleet energy',4:'Ship challenge energy',5:'Cantina energy',6:'Mod energy',7:'Conquest energy'}
_CURRENCY_ICONS={1:'goldcreditbar',2:'crystals',10:'icon_pvp_credit',11:'icon_force_pts',12:'icon_pvp_credit_ship',14:'icon_galactic_currency',15:'grind_ticket',16:'icon_fragments',17:'icon_guild_raid_points',19:'icon_ship_currency_lg',32:'icon_territory_credit',33:'icon_seasons_currency',34:'icon_territory_geonosis_credit',35:'icon_galactic_bundle_currency',36:'icon_light_currency',37:'icon_dark_currency',38:'icon_currency_galacticchallenge',39:'icon_currency_pathofconquest',40:'icon_currency_datacron',41:'icon_currency_modreroll',42:'icon_territory_iii_credit',47:'icon_currency_galacticlegends',48:'icon_currency_episode',49:'icon_currency_eralevels',50:'icon_currency_eralevels',51:'icon_currency_arena'}
_ENERGY_ICONS={1:'icon_energy_pve',3:'icon_energy_ship_pve',4:'icon_energy_ship_pve',5:'icon_energy_cantina',6:'icon_energy_mod',7:'icon_energy_pathofconquest'}

def bind(state,lock):
 global _state,_lock
 _state,_lock=state,lock
 account_inspection.bind(state,lock)

def publish(session,profile):
 if _state is None or _lock is None:return
 code=str(profile.get('allyCode') or '').replace('-','')
 if not code:return
 profile_values={key:copy.deepcopy(profile[key]) for key in RESOURCE_FIELDS if key in profile}
 profile_values['syncedAt']=profile.get('syncedAt') or int(time.time())
 profile_values['balanceSyncedAt']=profile.get('balanceSyncedAt') or profile_values['syncedAt']
 gained=[];spent=[]
 with _lock:
  if not _state.get('connected'):return
  account_inspection.store(_state,session,profile)
  currencies={str(item.get('type')):int(item.get('quantity') or 0)+int(item.get('bonus') or 0) for item in profile.get('currencies',[]) if isinstance(item,dict)}
  energy={str(item.get('type')):int(item.get('current') or 0) for item in profile.get('energy',[]) if isinstance(item,dict)}
  current_balances={'currencies':currencies,'energy':energy}
  previous=_last_resource_balances.get(code)
  if previous is None:
   _last_resource_balances[code]=current_balances
  else:
   for kind,balance_values,names,icons in (('currencies',currencies,_CURRENCY_NAMES,_CURRENCY_ICONS),('energy',energy,_ENERGY_NAMES,_ENERGY_ICONS)):
    prior=previous.get(kind,{})
    for item_id in set(prior)|set(balance_values):
     before=int(prior.get(item_id,0));after=int(balance_values.get(item_id,0));delta=after-before
     if not delta:continue
     label=names.get(int(item_id),f"{'Currency' if kind=='currencies' else 'Energy'} {item_id}")
     row=dict(category='Currencies' if kind=='currencies' else 'Energy',id=item_id,name=label,quantity=abs(delta),balance=after,direction='gained' if delta>0 else 'spent',detail=f"Current balance: {after:,}")
     if icons.get(int(item_id)):row['icon']=icons[int(item_id)]
     (gained if delta>0 else spent).append(row)
   _last_resource_balances[code]=current_balances
  current=_state.get('profile')
  if current and str(current.get('allyCode') or '').replace('-','')==code:
   _state['profile']={**current,**profile_values}
   # A saved-alt worker uses a separate Session and receives the current RPC
   # request token. Keep that verified session for the selected account too;
   # reusing the older foreground session afterward can produce server code 5.
   _state['session']=session
  batch=_state.get('multiRun')
  if isinstance(batch,dict):
   row=next((item for item in batch.get('accounts',[]) if str(item.get('allyCode') or '').replace('-','')==code),None)
   if row is not None:row.update(profile_values)
  balances=_state.setdefault('accountBalances',{'running':False,'accounts':[]})
  rows=balances.setdefault('accounts',[])
  row=next((item for item in rows if str(item.get('allyCode') or '').replace('-','')==code),None)
  if row is None:
   row=dict(allyCode=code);rows.append(row)
  row.update(profile_values)
  balances['syncedAt']=max(int(balances.get('syncedAt') or 0),int(profile_values['syncedAt']))
 if gained or spent:
  import operation_log
  if gained:operation_log.emit('Account balance increased · confirmed after refresh','success',gained,'Rewards')
  if spent:operation_log.emit('Account balance decreased · confirmed after refresh','info',spent,'Resources')

def operation_scope():
 import operation_progress
 run=getattr(operation_progress._local,'run',None)
 return run['id'] if run else None

def install(session_class=None):
 if session_class is None:
  from protocol import Session
  session_class=Session
 account_inspection.install_session(session_class)
 if session_class.__dict__.get('_account_updates_installed'):return
 original_account,original_rpc=session_class.account,session_class.rpc

 @functools.wraps(original_rpc)
 def rpc(self,*args,**kwargs):
  # Read-only lookups do not invalidate an adjacent snapshot. Any mutation,
  # including a failed/uncertain write, forces a fresh server verification.
  if tuple(args[:2]) not in READ_ONLY_RPC:self._account_read_cache=None
  return original_rpc(self,*args,**kwargs)

 @functools.wraps(original_account)
 def account(self,compact=False):
  scope=operation_scope();cached=getattr(self,'_account_read_cache',None)
  if scope and cached and cached[0]==scope and 0<=time.monotonic()-cached[1]<5:
   profile=copy.deepcopy(cached[2])
   return profile if compact else self.enrich_profile(profile)
  profile=original_account(self,compact=True)
  if not hasattr(self,'_account_revision_epoch'):
   self._account_revision_epoch=uuid.uuid4().hex;self._account_revision=0
  self._account_revision+=1
  revision=f'{self._account_revision_epoch}:{self._account_revision}'
  profile.update(snapshotRevision=revision,balanceRevision=revision,balanceSyncedAt=profile.get('syncedAt',time.time()))
  self._account_read_cache=(scope,time.monotonic(),copy.deepcopy(profile)) if scope else None
  publish(self,profile)
  return profile if compact else self.enrich_profile(profile)

 session_class.rpc=rpc;session_class.account=account
 session_class._account_updates_installed=True

def refresh():
 install()
 server=sys.modules.get('__main__')
 if getattr(server,'PORT',None)==5185 and hasattr(server,'state') and hasattr(server,'lock'):bind(server.state,server.lock)
 account_inspection.install()
