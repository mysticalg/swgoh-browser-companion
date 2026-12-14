"""Exercise state-only activity receipts through Smart's native RPC wrapper."""
import copy,unittest
from contextlib import ExitStack
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture,NOW
from test_gac_auto_setup import layout,player_status
from protocol import field,decode,first,text,account_snapshot
import account_updates,smart_snapshot as local,farming,gac_auto_setup as setup,conquest

EVENT='CONQUEST_VOL25:instance'
DISK_NODE='CONQUEST:CONQUEST_VOL25:I_DIFF:S0:N1A'
SHOP_NODE='CONQUEST:CONQUEST_VOL25:I_DIFF:S0:N2A'

def conquest_context():return field(6,EVENT)+field(7,8)+field(8,'CONQUEST_VOL25')
def node(name):return field(11,field(1,4)+field(2,name)+field(3,'S0'))
def encode(record):return b''.join(field(tag,value) for tag,values in record.items() for value in values)

class ActivitySession(NativeFixture):
 def __init__(self):
  super().__init__();self.stored[7]=100;self.credits=0;self.extra={76:[layout('3v3'),layout('5v5')]}
 def initial(self):
  initial=super().initial();inventory=decode(initial[5][0])
  inventory.setdefault(9,[]).append(field(1,1)+field(2,self.credits));initial[5]=[encode(inventory)]
  initial.update(copy.deepcopy(self.extra));return initial
 def rpc(self,service,method,payload=b''):
  if service not in ('ConquestRpc','TerritoryRpc'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[];request=decode(payload)
  if method=='JoinConquest':
   self.extra[71]=[conquest_context()+node('N0A')];return {1:list(self.extra[71])}
  if method=='SelectArtifact':
   artifact=field(1,'owned-disk')+field(2,'disk-definition');selection=field(1,DISK_NODE)+field(2,1)
   self.extra[71][0]+=node('N1A')+field(10,artifact)+field(17,selection)
   return {1:[artifact],3:[selection]}
  if method=='SelectMerchantNode':
   self.extra[71][0]+=node('N2A');return {1:[SHOP_NODE.encode()]}
  if method=='GetConquestStatus':
   self.stored[7]=120
   energy=field(1,7)+field(2,NOW)+field(3,100)+field(4,360)+field(6,20)
   return {1:list(self.extra[71]),2:[energy]}
  if method=='ClaimImmediateReward':
   self.credits+=25;self.extra[71][0]+=field(18,20)
   return {1:[field(1,field(1,field(1,1)+field(2,25)))]}
  if method=='JoinTerritoryEvent':
   self.extra[56]=[field(1,'gac-event:instance')+field(5,1)]
   return {3:list(self.extra[56])}
  if method=='DeployUnits':
   deployed=field(1,'unit')+field(2,'zone')
   self.extra[50]=[field(1,'tb')+field(8,field(2,deployed))]
   return {1:list(self.extra[50])}
  if method=='SaveTerritoryDefense':
   raw=first(request,1,b'');config=text(decode(raw),1)
   if not self.options.get('mismatchDefense'):
    self.extra[76]=[old for old in self.extra[76] if text(decode(old),1)!=config]+[raw]
   return {}
  raise AssertionError('Unexpected fixture request '+service+'.'+method)

class GacSession(ActivitySession):
 def tournament_status(self):
  match=field(1,'4zone_3v3_ga2_c3s1')+field(5,1)+field(6,NOW+5000)+field(8,1)+field(11,1)
  return field(1,'gac-event:instance')+field(2,match)+field(3,1)+field(5,1)+field(8,player_status())
 def rpc(self,service,method,payload=b''):
  if method in ('GetEvents','GetTerritoryMapStatuses'):
   self.calls.append(method);self._last_rpc_updates=[]
   if method=='GetTerritoryMapStatuses':return {4:[self.tournament_status()]}
   instance=field(1,'instance')+field(2,NOW-1)+field(3,NOW+5000)+field(14,1)
   return {1:[field(1,'gac-event')+field(7,10)+field(12,2)+field(10,instance)]}
  return super().rpc(service,method,payload)

CONQUEST_MISSION=field(1,'CONQUEST')+field(2,'CONQUEST_VOL25')+field(3,'S0')+field(4,8)+field(5,'N1A')
CONQUEST_DATA=dict(definitions={'CONQUEST_VOL25':dict(difficulties={'8':dict(sectors=[dict(id='S0',nodes=[dict(id='N1A',type=1,conquestMissionId='fixture-conquest-mission')])])})},
 missions={'fixture-conquest-mission':dict(cost=[dict(type=8,id='CONQUEST',minQuantity=15,maxQuantity=15)])})

class ConquestBattleSession(ActivitySession):
 def __init__(self):
  super().__init__();self.extra[71]=[conquest_context()+node('N0A')+field(14,field(1,'unit')+field(2,100))]
 def player(self):
  # Render the server's below-capacity energy using fullAt, never a negative
  # overflow varint (the simpler shared fixture only models full energy).
  return field(19,111222333)+field(3,self.level)+field(2,123)+field(7,'Fixture')+b''.join(
   field(4,field(1,kind)+field(2,NOW+max(0,100-quantity)*360)+field(3,100)+field(4,360)+field(6,max(0,quantity-100)))
   for kind,quantity in self.stored.items())
 def rpc(self,service,method,payload=b''):
  if service!='BattleRpc' or method not in ('BattleStart','BattleFinish'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  if method=='BattleStart':
   self.stored[7]-=15;response={1:[field(1,77)+field(10,10)]}
   if self.options.get('startPlayer'):response[5]=[self.player()]
   return response
  stamina=field(1,'unit')+field(2,90)+field(4,NOW)
  progress=field(1,7)+field(2,'N1A')+field(3,'S0')
  server_stamina=field(1,'unit')+field(2,80)+field(4,NOW) if self.options.get('mismatchStamina') else stamina
  self.extra[71]=[conquest_context()+node('N0A')+field(11,progress)+field(14,server_stamina)]
  response={24:[stamina],25:[progress]}
  if not self.options.get('stateOnly'):
   self.credits+=7;response[1]=[field(1,field(1,field(1,1)+field(2,7)))]
  if self.options.get('finishPlayer'):response[4]=[self.player()]
  return response

class ColiseumBattleSession(ActivitySession):
 def __init__(self):
  super().__init__();self.other_boss=field(1,'other-boss')+field(2,3)+field(6,500)
  self.extra[84]=[field(1,'fixture-era')+field(2,field(1,field(1,'boss')+field(2,1))+field(1,self.other_boss))]
 def rpc(self,service,method,payload=b''):
  if service!='BattleRpc' or method not in ('BattleStart','BattleFinish'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  if method=='BattleStart':return {1:[field(1,78)+field(10,11)]}
  boss=field(1,'boss')+field(2,2)+field(6,1234)
  self.extra[84]=[field(1,'fixture-era')+field(2,field(1,boss)+field(1,self.other_boss))]
  return {26:[boss]}

class SmartActivityReceiptTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(patch.object(account_updates,'publish'))
  self.stack.enter_context(patch.object(account_updates,'operation_scope',return_value='native-activity-fixture'))

 def test_conquest_state_receipts_continue_without_inventory_and_rewards_apply_once(self):
  session=ActivitySession()
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   requests=[('JoinConquest',field(1,8)+field(2,EVENT)),
    ('SelectArtifact',field(1,DISK_NODE)+field(2,1)),
    ('SelectMerchantNode',field(1,SHOP_NODE)),('GetConquestStatus',b''),
    ('ClaimImmediateReward',field(2,20))]
   for method,payload in requests:
    session.rpc('ConquestRpc',method,payload)
    self.assertTrue(session._smart_snapshot.valid,session._smart_snapshot.stop_reason)
    profile=account_snapshot(session)
   self.assertEqual(farming.balance(profile,1),25)
   self.assertEqual(farming.energy(profile,7),120)
   return profile,dict(error=None)
  profile,result=run(session)
  self.assertIsNone(result['error'],result);self.assertNotIn('snapshotIssue',result)
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(result['snapshotStats']['localUpdates'],5)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertEqual(farming.balance(profile,1),25)
  status=decode(session._initial[71][0]);self.assertEqual(status[18],[20]);self.assertEqual(len(status[11]),3)

 def test_territory_state_receipts_and_empty_defense_save_use_two_reads(self):
  session=ActivitySession();defense=layout('3v3',allowed=2)
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   session.rpc('TerritoryRpc','JoinTerritoryEvent',field(1,'gac-event:instance')+field(5,10))
   session.rpc('TerritoryRpc','DeployUnits',field(1,'tb')+field(2,'zone')+field(4,field(1,'unit'))+field(5,9))
   session.rpc('TerritoryRpc','SaveTerritoryDefense',field(1,defense))
   profile=account_snapshot(session)
   self.assertTrue(session._smart_snapshot.valid,session._smart_snapshot.stop_reason)
   self.assertIn(defense,session._initial[76]);self.assertEqual(first(decode(session._initial[56][0]),5),1)
   return profile,dict(error=None)
  _,result=run(session)
  self.assertIsNone(result['error'],result);self.assertNotIn('snapshotIssue',result)
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(result['snapshotStats']['localUpdates'],3)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)

 def test_gac_pending_saves_become_verified_only_after_final_server_snapshot(self):
  self._gac_final_verification(mismatch=False)

 def test_gac_final_mismatch_reports_error_and_keeps_saves_uncertain_without_retry(self):
  self._gac_final_verification(mismatch=True)

 def _gac_final_verification(self,mismatch):
  session=GacSession();session.options['mismatchDefense']=mismatch;journal=setup.SetupJournal()
  @local.tracked(end_only=True)
  def run(session):
   profile,result=setup.run(session)
   self.assertEqual(len(session._gac_pending_final_saves),2)
   self.assertTrue(all(row['state']=='accepted' and row['pendingFinalSnapshot'] for row in journal.read().values()))
   self.assertEqual(session.calls.count('GetInitialData'),1)
   self.assertEqual(sum(row['status']=='pending-final-update' for row in result['results']),2)
   return profile,result
  with patch.object(setup,'_journal_for',return_value=journal):_,result=run(session)
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(session.calls.count('SaveTerritoryDefense'),2)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertNotIn('snapshotIssue',result)
  self.assertEqual(session._gac_pending_final_saves,[])
  expected='uncertain' if mismatch else 'verified'
  self.assertTrue(all(row['state']==expected and not row['pendingFinalSnapshot'] for row in journal.read().values()))
  if mismatch:
   self.assertIsNotNone(result['error']);self.assertIn('match',result['error'])
   self.assertEqual(sum(row['status']=='unverified' for row in result['results']),2)
  else:
   self.assertIsNone(result['error'],result)
   self.assertEqual(sum(row['status']=='completed' for row in result['results']),2)

 def test_conquest_battle_cost_is_applied_once_with_or_without_returned_player(self):
  for start_player,finish_player,state_only in ((False,False,False),(True,False,False),(False,True,False),(True,True,False),(False,False,True)):
   with self.subTest(start_player=start_player,finish_player=finish_player,state_only=state_only):
    session=ConquestBattleSession();session.options.update(startPlayer=start_player,finishPlayer=finish_player,stateOnly=state_only)
    profile,result=self._conquest_battle(session)
    self.assertIsNone(result['error'],result);self.assertNotIn('snapshotIssue',result)
    self.assertEqual(result['snapshotStats']['fallbacks'],0)
    self.assertEqual(result['snapshotStats']['localUpdates'],2)
    self.assertEqual(farming.energy(profile,7),85)
    self.assertEqual(farming.balance(profile,1),0 if state_only else 7)
    status=decode(session._initial[71][0])
    self.assertEqual(first(decode(status[14][0]),2),90)
    nodes={text(decode(raw),2):first(decode(raw),1) for raw in status[11]}
    self.assertEqual(nodes,{'N0A':4,'N1A':7})

 def test_conquest_final_stamina_mismatch_is_reported_without_a_third_snapshot(self):
  session=ConquestBattleSession();session.options['mismatchStamina']=True
  _,result=self._conquest_battle(session)
  self.assertIsNotNone(result['error']);self.assertIn('reconciliation',result['error'])
  self.assertEqual(result['snapshotStats']['fallbacks'],0)

 def _conquest_battle(self,session):
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   request=field(1,CONQUEST_MISSION)+field(5,'CONQUEST_VOL25')+field(6,'instance')+field(7,10)
   session.rpc('BattleRpc','BattleStart',request)
   self.assertTrue(session._smart_snapshot.valid,session._smart_snapshot.stop_reason)
   self.assertEqual(farming.energy(account_snapshot(session),7),85)
   session.rpc('BattleRpc','BattleFinish',field(1,77)+field(3,1)+field(7,10)+field(11,7))
   self.assertTrue(session._smart_snapshot.valid,session._smart_snapshot.stop_reason)
   self.assertEqual(farming.energy(account_snapshot(session),7),85)
   return account_snapshot(session),dict(error=None)
  with patch.object(conquest,'DATA',CONQUEST_DATA):profile,result=run(session)
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(session.calls.count('BattleStart'),1);self.assertEqual(session.calls.count('BattleFinish'),1)
  return profile,result

 def test_coliseum_boss_status_only_receipt_updates_era_and_keeps_two_snapshots(self):
  session=ColiseumBattleSession()
  @local.tracked(end_only=True)
  def run(session):
   before=account_snapshot(session)
   session.rpc('BattleRpc','BattleStart',field(7,11))
   session.rpc('BattleRpc','BattleFinish',field(1,78)+field(7,11))
   self.assertTrue(session._smart_snapshot.valid,session._smart_snapshot.stop_reason)
   profile=account_snapshot(session)
   self.assertEqual(profile['energy'],before['energy'])
   era=decode(session._initial[84][0]);coliseum=decode(first(era,2,b''))
   bosses={text(decode(raw),1):decode(raw) for raw in coliseum[1]}
   self.assertEqual((first(bosses['boss'],2),first(bosses['boss'],6)),(2,1234))
   self.assertEqual(bosses['other-boss'],decode(session.other_boss))
   return profile,dict(error=None)
  _,result=run(session)
  self.assertIsNone(result['error'],result);self.assertNotIn('snapshotIssue',result)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertEqual(result['snapshotStats']['localUpdates'],2)
  self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(session.calls.count('BattleStart'),1);self.assertEqual(session.calls.count('BattleFinish'),1)

if __name__=='__main__':unittest.main()
