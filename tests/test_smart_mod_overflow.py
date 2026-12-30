"""Native mod overflow remains separate from owned mods and reconciles delivery."""
import copy,unittest
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture,NOW
from protocol import field,decode,first,text,profile_from_initial,account_snapshot
import smart_snapshot as local,account_updates,modfarm,farming,inbox

NODE='C01MB:M01:N01:5:Mi08'
IDENTIFIER=field(1,'C01MB')+field(2,'M01')+field(3,'N01')+field(4,5)+field(5,'Mi08')
DEFINITION=next(id for id,row in modfarm.DATA['definitions'].items() if row['setId']=='4' and row['rarity']==5)

def mod(identity='new-mod'):
 primary=field(2,field(3,5)+field(5,50000))+field(4,1)
 return field(1,identity)+field(2,DEFINITION)+field(4,1)+field(5,1)+field(12,primary)

class OverflowFixture(NativeFixture):
 def __init__(self,stored=499,overflow=True):
  super().__init__();self.stored[6]=10;self.tickets=100;self.mods=[mod('owned-'+str(i)) for i in range(stored)]
  self.delivery=[];self.overflow=overflow;self.sim_counts=[];self.omit_delivery=False
 def player(self):
  return field(19,111222333)+field(3,85)+field(7,'Fixture')+b''.join(field(4,field(1,k)+field(2,NOW+max(0,100-n)*360)+field(3,100)+field(4,360)+field(6,max(0,n-100))) for k,n in self.stored.items())
 def initial(self):
  initial=super().initial();inventory=decode(initial[5][0]);inventory[9].append(field(1,15)+field(2,self.tickets));inventory[13]=list(self.mods)
  initial[5]=[local.encode(inventory)];initial[62]=[field(1,IDENTIFIER)+field(2,7)]
  if self.delivery and not self.omit_delivery:initial[16]=[field(1,field(1,'overflow-mail')+field(8,1)+b''.join(field(20,raw) for raw in self.delivery))]
  return initial
 def rpc(self,service,method,payload=b''):
  if method!='RedeemGrindTicketsMulti':return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[];count=first(decode(first(decode(payload),1)),2)
  self.sim_counts.append(count);self.stored[6]-=10*count;self.tickets-=count;received=[mod('new-'+str(i)) for i in range(count)]
  if self.overflow:self.delivery+=received
  else:self.mods+=received
  debit=field(2,field(1,field(1,15)+field(2,count)))
  credit=field(1,b''.join(field(17 if self.overflow else 16,raw) for raw in received))
  return {2:[debit+credit],3:[self.player()]}

def nodes(initial,profile):return [dict(id=NODE,name='Fixture mod node',energyType=6,cost=10,blocked=None,refill=None)]

class SmartModOverflowTests(unittest.TestCase):
 def setUp(self):
  for context in (patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='mod-overflow-fixture')):
   context.start();self.addCleanup(context.stop)
 def test_unexpected_overflow_is_counted_once_then_farming_stops_without_a_refill(self):
  session=OverflowFixture(stored=inbox.MOD_TARGET-1)
  @local.tracked(end_only=True)
  def run(session):
   profile,result=modfarm.run(session,dict(crystalLimit=150,maxSims=20),lambda _:None)
   self.assertEqual(len(session._smart_snapshot.overflow_mods()),1)
   self.assertEqual(len(decode(session._initial[5][0])[13]),inbox.MOD_TARGET-1)
   self.assertNotIn(16,session._initial,'Receipt projection must not invent inbox messages')
   return profile,result
  with patch.object(farming,'nodes',side_effect=nodes):_,result=run(session)
  self.assertIsNone(result['error'],result);self.assertEqual(result['sims'],1);self.assertIn('inbox',result['reason'])
  self.assertEqual(session.calls,['GetInitialData','RedeemGrindTicketsMulti','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertEqual(sum(row['quantity'] for row in result['rewards'] if row['category']=='Mods'),1)
  self.assertEqual(result['crystalsSpent'],0)
 def test_full_storage_prevents_any_sim_or_refill_and_uses_only_two_reads(self):
  session=OverflowFixture(stored=500)
  @local.tracked(end_only=True)
  def run(session):return modfarm.run(session,dict(crystalLimit=150,maxSims=20),lambda _:None)
  with patch.object(farming,'nodes',side_effect=AssertionError('Full storage must stop before farming selection')):_,result=run(session)
  self.assertIsNone(result['error']);self.assertEqual(session.calls,['GetInitialData','GetInitialData'])
  self.assertEqual(result['sims'],0);self.assertIn('storage is full',result['reason'])
 def test_farming_batch_never_exceeds_remaining_storage(self):
  session=OverflowFixture(stored=inbox.MOD_TARGET-1,overflow=False);session.stored[6]=100
  @local.tracked(end_only=True)
  def run(session):return modfarm.run(session,dict(crystalLimit=150,maxSims=20),lambda _:None)
  with patch.object(farming,'nodes',side_effect=nodes):_,result=run(session)
  self.assertIsNone(result['error'],result);self.assertEqual(session.sim_counts,[1]);self.assertEqual(len(session.mods),inbox.MOD_TARGET)
  self.assertIn('storage target',result['reason']);self.assertNotIn('RefreshEnergy',session.calls)
 def make_snapshot(self):
  session=NativeFixture();session._initial=session.initial();session._last_rpc_updates=[]
  snapshot=local.LocalSnapshot(session,end_only=True);snapshot.observe(profile_from_initial(session,session._initial))
  return session,snapshot
 def test_overflow_final_reconciliation_requires_the_exact_delivered_mod(self):
  for location in ('mail','attachment','inventory','equipped'):
   with self.subTest(location=location):
    session,snapshot=self.make_snapshot();snapshot.apply('CraftingRpc','Craft',b'',{1:[field(1,field(17,mod()))]})
    self.assertTrue(snapshot.valid,snapshot.stop_reason);self.assertEqual(decode(session._initial[5][0]).get(13,[]),[])
    final=copy.deepcopy(snapshot.initial);inventory=decode(final[5][0])
    if location=='mail':final[16]=[field(1,field(1,'mail')+field(20,mod()))]
    elif location=='attachment':final[16]=[field(1,field(1,'mail')+field(7,field(2,15)+field(7,mod())))]
    elif location=='inventory':inventory[13]=[mod()]
    else:inventory[1]=[field(1,'unit')+field(2,'VADER:ONE_STAR')+field(8,1)+field(9,1)+field(21,mod())]
    final[5]=[local.encode(inventory)];session._initial=final;snapshot.check(profile_from_initial(session,final))
    session._initial=copy.deepcopy(snapshot.initial)
    with self.assertRaisesRegex(RuntimeError,'modOverflow.delivery'):snapshot.check(profile_from_initial(session,session._initial))
    final[16]=[field(1,field(1,'mail')+field(20,mod().replace(field(4,1),field(4,2),1)))];final[5]=snapshot.initial[5]
    session._initial=final
    with self.assertRaisesRegex(RuntimeError,'modOverflow.recordMatches'):snapshot.check(profile_from_initial(session,final))
 def test_invalid_overflow_receipts_are_atomic_and_not_ignored(self):
  invalid=[field(17,mod())+field(17,mod()),field(17,mod()+field(99,1)),field(17,field(2,DEFINITION)+field(4,1)),field(17,mod().replace(field(5,1),field(5,9),1))]
  for credit in invalid:
   session,snapshot=self.make_snapshot();before=copy.deepcopy(session._initial)
   snapshot.apply('CraftingRpc','Craft',b'',{1:[field(1,credit)]})
   self.assertFalse(snapshot.valid);self.assertEqual(session._initial,before);self.assertEqual(snapshot.overflow_mods(),[])

 def test_overflow_claim_equip_and_unit_mod_update_keep_delivery_proof_with_two_reads(self):
  class LifecycleFixture(NativeFixture):
   def __init__(self):super().__init__();self.location=None;self.mod_level=1
   def received_mod(self):return mod().replace(field(4,1),field(4,self.mod_level),1)
   def unit(self):
    return field(1,'unit')+field(2,'VADER:SEVEN_STAR')+field(8,7)+field(9,85)+field(19,13)+(field(21,self.received_mod()) if self.location=='equipped' else b'')
   def initial(self):
    initial=super().initial();inventory=decode(initial[5][0]);inventory[1]=[self.unit()]
    if self.location=='stored':inventory[13]=[self.received_mod()]
    initial[5]=[local.encode(inventory)]
    if self.location=='mail':initial[16]=[field(1,field(1,'mail')+field(20,self.received_mod()))]
    return initial
   def rpc(self,service,method,payload=b''):
    if method=='GetInitialData':return super().rpc(service,method,payload)
    self.calls.append(method);self._last_rpc_updates=[]
    if method=='Craft':self.location='mail';return {1:[field(1,field(17,self.received_mod()))]}
    if method=='UpdateInbox':self.location='stored';return {1:[field(1,field(16,self.received_mod()))]}
    if method=='UpdateMods':
     previous=self.received_mod();self.location='equipped'
     return {1:[field(2,field(16,previous))+field(1,field(2,self.unit()))]}
    if method=='LevelMod':
     self.mod_level=2
     # Equipped-mod updates arrive inside authoritative credited Unit.mod21.
     return {1:[field(1,field(2,self.unit()))]}
    raise AssertionError(method)
  session=LifecycleFixture()
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session);session.rpc('CraftingRpc','Craft',field(1,'overflow-fixture'))
   self.assertEqual(len(session._smart_snapshot.overflow_mods()),1)
   session.rpc('PlayerRpc','UpdateInbox',field(1,'mail')+field(2,0)+field(4,1))
   self.assertEqual(session._smart_snapshot.overflow_mods(),[])
   self.assertEqual(inbox.mod_slots(session._initial),499)
   session.rpc('StatModRpc','UpdateMods',field(1,'unit')+field(2,'new-mod'))
   self.assertEqual(session._smart_snapshot.overflow_mods(),[])
   self.assertEqual(inbox.mod_slots(session._initial),500)
   session.rpc('StatModRpc','LevelMod',field(1,'new-mod')+field(2,2))
   self.assertEqual(first(decode(session._smart_snapshot._mod_overflow['new-mod']),4),2)
   self.assertEqual(session._smart_snapshot.overflow_mods(),[])
   # The delivery proof remains available for strict final reconciliation.
   self.assertEqual(set(session._smart_snapshot._mod_overflow),{'new-mod'})
   return account_snapshot(session),dict(error=None)
  _,result=run(session)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.calls,['GetInitialData','Craft','UpdateInbox','UpdateMods','LevelMod','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertEqual(result['snapshotStats']['fallbacks'],0)

 def test_mod_signature_uses_native_nonzero_defaults_without_erasing_explicit_zero(self):
  base=field(1,'mod')+field(2,DEFINITION)+field(4,1)
  wrap=lambda stat:base+field(12,field(2,stat))
  # Stat.unit_stat_id defaults MAXHEALTH=1; UI override defaults signed -1.
  implicit=wrap(field(5,100));explicit=wrap(field(3,1)+field(5,100)+field(7,2**64-1))
  self.assertEqual(local._mod_signature(implicit),local._mod_signature(explicit))
  self.assertNotEqual(local._mod_signature(implicit),local._mod_signature(wrap(field(5,100)+field(7,0))))
  self.assertNotEqual(local._mod_signature(implicit),local._mod_signature(wrap(field(3,0)+field(5,100))))
  # Mod tier, CurrencyItem.currency and BucketItem.type/rarity default to1.
  omitted=base+field(9,field(2,100))+field(17,field(1,'item'))
  explicit=base+field(5,1)+field(9,field(1,1)+field(2,100))+field(17,field(1,'item')+field(2,1)+field(6,1))
  self.assertEqual(local._mod_signature(omitted),local._mod_signature(explicit))
  self.assertNotEqual(local._mod_signature(omitted),local._mod_signature(base+field(9,field(1,0)+field(2,100))+field(17,field(1,'item'))))

 def test_mod_signature_preserves_repeated_zero_rolls_and_default_valued_messages(self):
  base=field(1,'mod')+field(2,DEFINITION)+field(4,1)
  no_roll=base+field(12,field(2,field(5,100)))
  scalar_defaults=base+field(12,field(2,field(5,100))+field(4,0)+field(5,0)+field(6,0))
  self.assertEqual(local._mod_signature(no_roll),local._mod_signature(scalar_defaults))
  self.assertNotEqual(local._mod_signature(no_roll),local._mod_signature(base+field(12,field(2,field(5,100))+field(7,0))))
  self.assertNotEqual(local._mod_signature(base),local._mod_signature(base+field(12,b'')))

if __name__=='__main__':unittest.main()
