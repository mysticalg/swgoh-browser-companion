"""Acknowledged native-shaped entry replies; no game, credentials or transport."""
import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from snapshot_native_fixture import NativeFixture,NOW
from protocol import field,decode,first,account_snapshot
import smart_snapshot as local,account_updates,snapshot_policy

IDENTIFIER=field(1,'C01L')+field(2,'M01')+field(3,'N01')+field(4,4)+field(5,'Mi01')
UNIT=field(1,'owned-anakin')+field(2,'ANAKINKNIGHT:ONE_STAR')+field(8,1)+field(9,20)+field(19,1)
SQUAD=field(1,field(1,'owned-anakin')+field(2,'ANAKINKNIGHT:ONE_STAR')+field(3,0)+field(11,1)+field(12,2))+field(4,2)
REQUEST=field(1,IDENTIFIER)+field(4,SQUAD)+field(7,1)
FINISH=field(1,IDENTIFIER)+field(3,1)+field(7,1)+field(11,7)

def encode(message):return b''.join(field(tag,value) for tag,values in message.items() for value in values)
def message(kind,data):return field(2,kind)+field(3,data)

class InventoryEntryFixture(NativeFixture):
 def __init__(self,mode='additional'):
  super().__init__();self.mode=mode;self.level=20;self.credits=4000;self.reads=0;self.response=None
 def player(self):
  identity=999888777 if self.options.get('identity') and getattr(self,'rendering_fresh',False) and 'BattleStart' in self.calls else 111222333
  energy=b''.join(field(4,field(1,k)+field(2,NOW+max(0,100-n)*360)+field(3,100)+field(4,360)+field(6,max(0,n-100))) for k,n in self.stored.items())
  return field(19,identity)+field(3,self.level)+field(2,123)+field(7,'Fixture')+energy
 def initial(self):
  self.rendering_fresh=True
  try:result=super().initial()
  finally:self.rendering_fresh=False
  result[5]=[field(1,UNIT)+field(9,field(1,2)+field(2,self.wallet))+field(9,field(1,1)+field(2,self.credits))]
  result[62]=[field(1,IDENTIFIER)+field(2,7)];return result
 def rpc(self,service,method,payload=b''):
  if method=='GetInitialData':
   self.reads+=1
   if self.options.get('readFailure') and 'BattleStart' in self.calls:raise TimeoutError('fixture native read lost')
  if method!='BattleStart':return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  if not self.options.get('noEnergyDebit'):self.stored[1]-=6
  currency=self.options.get('pushCurrency',1)
  method_player=self.player();delta=field(1,field(1,field(1,currency)+field(2,25)))
  push_player=b''
  if self.mode in ('energy','uncovered-energy'):
   delta=field(1,field(15,field(1,1)+field(2,10)));self.stored[1]+=10
   if self.mode=='energy':push_player=encode({k:v for k,v in decode(self.player()).items() if k in (2,3,4,19)})
  elif self.mode=='debit':delta=field(2,field(1,field(1,1)+field(2,25)));self.credits-=25
  else:
   if currency==1:self.credits+=25
   else:self.wallet+=25
   if self.options.get('creditNotSaved'):self.credits-=25
  if self.options.get('crystalDebit'):self.wallet-=1
  push=field(1,delta)+(field(2,push_player) if push_player else b'')
  if self.options.get('unknownPushField'):push+=field(99,1)
  self._last_rpc_updates=[message(self.options.get('kind','INVENTORYUPDATE'),push)+field(4,42)]
  if self.options.get('extraUnknown'):self._last_rpc_updates.append(message('UNSUPPORTEDKIND',b''))
  if self.options.get('guildChanged'):self._last_rpc_updates.append(message('PLAYERUPDATE',field(1,'different-guild')))
  if self.options.get('secondPacket'):self._last_rpc_updates.append(message(18,push))
  self.response={1:[field(1,1)+field(10,1)],2:[delta if self.mode=='duplicate' else field(1,b'')],5:[method_player]}
  self._last_battle_start_data=self.response[1][0]
  return self.response

class InventoryEntryTests(unittest.TestCase):
 def run_entry(self,session,request=REQUEST,second=False,finish=True):
  acknowledged=[]
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   response=session.rpc('BattleRpc','BattleStart',request);acknowledged.append(response)
   held=session._smart_snapshot
   if not held.valid:raise held.unavailable(held.stop_reason)
   self.assertIs(response,session.response);self.assertEqual(session._last_battle_start_data,response[1][0])
   self.assertEqual(first(decode(session._last_rpc_updates[0]),2),session.options.get('kind','INVENTORYUPDATE').encode() if isinstance(session.options.get('kind','INVENTORYUPDATE'),str) else session.options['kind'])
   if finish:session.rpc('BattleRpc','BattleFinish',FINISH)
   if second:
    session.rpc('BattleRpc','BattleStart',request)
    if not held.valid:raise held.unavailable(held.stop_reason)
   return account_snapshot(session),dict(error=None)
  with patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='inventory-entry-fixture'),patch('urllib.request.OpenerDirector.open',side_effect=AssertionError('No transport allowed')):
   profile,result=run(session)
  return profile,result,acknowledged
 def test_duplicate_receipt_is_counted_once_and_original_acknowledgement_is_preserved(self):
  session=InventoryEntryFixture('duplicate');profile,result,acks=self.run_entry(session)
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls.count('BattleStart'),1);self.assertEqual(session.calls.count('BattleFinish'),1)
  self.assertEqual(next(c['quantity'] for c in profile['currencies'] if c['type']==1),4025)
  self.assertIs(acks[0],session.response);self.assertEqual(result['snapshotStats']['inventoryEntrySnapshots'],1)
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],3);self.assertEqual(snapshot_policy.expected_final_snapshots(result['snapshotStats']),3)
 def test_new_credit_matches_fresh_native_state_without_discarding_or_duplicating_it(self):
  for kind in (18,'18','INVENTORYUPDATE'):
   with self.subTest(kind=kind):
    session=InventoryEntryFixture();session.options['kind']=kind;profile,result,_=self.run_entry(session)
    self.assertIsNone(result['error'],result);self.assertEqual(session.credits,4025)
    self.assertEqual(next(c['quantity'] for c in profile['currencies'] if c['type']==1),4025)
    self.assertEqual(session.calls.count('BattleStart'),1);self.assertEqual(session.calls.count('GetInitialData'),3)
 def test_covered_explicit_energy_bonus_and_known_entry_debit_are_verified(self):
  session=InventoryEntryFixture('energy');profile,result,_=self.run_entry(session)
  self.assertIsNone(result['error'],result);self.assertEqual(next(e['current'] for e in profile['energy'] if e['type']==1),104)
  self.assertEqual(session.calls.count('BattleStart'),1)
 def test_uncovered_bonus_debit_unknown_field_multiple_packets_and_other_unknown_push_stop(self):
  cases=[('uncovered-energy',{}),('debit',{}),('additional',{'unknownPushField':True}),('additional',{'secondPacket':True}),('additional',{'extraUnknown':True})]
  for mode,options in cases:
   with self.subTest(mode=mode,options=options):
    session=InventoryEntryFixture(mode);session.options.update(options);_,result,_=self.run_entry(session)
    self.assertTrue(result['error']);self.assertEqual(session.calls.count('BattleStart'),1);self.assertNotIn('BattleFinish',session.calls)
    self.assertNotIn('inventoryEntrySnapshots',result['snapshotStats'])
 def test_guild_membership_guard_is_unchanged(self):
  session=InventoryEntryFixture();session.options['guildChanged']=True;_,result,_=self.run_entry(session)
  self.assertIn('Guild membership changed',result['snapshotIssue']);self.assertNotIn('BattleFinish',session.calls)
  self.assertNotIn('inventoryEntrySnapshots',result['snapshotStats'])
 def test_other_currency_rewards_are_outside_this_narrow_checkpoint(self):
  for currency in (2,15,16):
   with self.subTest(currency=currency):
    session=InventoryEntryFixture();session.options['pushCurrency']=currency;_,result,_=self.run_entry(session)
    self.assertIn('not an ordinary credit reward',result['snapshotIssue'])
    self.assertNotIn('inventoryEntrySnapshots',result['snapshotStats']);self.assertNotIn('BattleFinish',session.calls)
 def test_identity_unexpected_crystal_debit_missing_energy_debit_and_unsaved_credit_never_resume(self):
  for option in ('identity','crystalDebit','noEnergyDebit','creditNotSaved'):
   with self.subTest(option=option):
    session=InventoryEntryFixture();session.options[option]=True;_,result,_=self.run_entry(session)
    self.assertTrue(result['error']);self.assertEqual(session.calls.count('BattleStart'),1);self.assertNotIn('BattleFinish',session.calls)
    self.assertEqual(result['snapshotStats'].get('inventoryEntrySnapshots'),1)
 def test_failed_fresh_read_never_replays_the_acknowledged_entry(self):
  session=InventoryEntryFixture();session.options['readFailure']=True;_,result,_=self.run_entry(session)
  self.assertIn('native checkpoint failed',result['snapshotIssue']);self.assertEqual(session.calls.count('BattleStart'),1)
  self.assertNotIn('BattleFinish',session.calls)
 def test_unowned_party_and_unknown_mission_keep_existing_stop_without_checkpoint(self):
  for request in (field(1,IDENTIFIER)+field(4,SQUAD.replace(b'owned-anakin',b'unknown-unit'))+field(7,1),field(1,b'unknown')+field(4,SQUAD)+field(7,1)):
   with self.subTest(request=request[:8]):
    session=InventoryEntryFixture();_,result,_=self.run_entry(session,request=request)
    self.assertTrue(result['error']);self.assertNotIn('inventoryEntrySnapshots',result['snapshotStats'])
    self.assertEqual(session.calls.count('BattleStart'),1);self.assertNotIn('BattleFinish',session.calls)
 def test_wrong_campaign_squad_type_and_leader_placement_do_not_qualify(self):
  cell=decode(SQUAD)[1][0]
  parties=[field(1,cell)+field(4,1),field(1,cell.replace(field(12,2),field(12,1)))+field(4,2),
    field(1,cell.replace(field(3,0),field(3,1)))+field(4,2),SQUAD+field(3,1),
    field(1,cell.replace(field(11,1),field(11,0)))+field(4,2)]
  for party in parties:
   with self.subTest(party=party[-6:]):
    session=InventoryEntryFixture();_,result,_=self.run_entry(session,request=field(1,IDENTIFIER)+field(4,party)+field(7,1))
    self.assertTrue(result['error']);self.assertNotIn('inventoryEntrySnapshots',result['snapshotStats']);self.assertNotIn('BattleFinish',session.calls)
 def test_only_one_inventory_entry_checkpoint_is_allowed_per_run(self):
  session=InventoryEntryFixture();_,result,_=self.run_entry(session,second=True)
  self.assertTrue(result['error']);self.assertEqual(result['snapshotStats']['inventoryEntrySnapshots'],1)
  self.assertEqual(session.calls.count('BattleStart'),2);self.assertEqual(session.calls.count('BattleFinish'),1)
 def test_arbitrary_dynamic_update_still_rejects_inventory_push(self):
  for kind in (18,'18','INVENTORYUPDATE'):
   with self.subTest(kind=kind),self.assertRaisesRegex(ValueError,'Unsupported dynamic state update'):
    local.dynamic_updates({},[message(kind,field(1,field(1,b'')))])

if __name__=='__main__':unittest.main()
