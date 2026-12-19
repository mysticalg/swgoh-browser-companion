"""Scavenger conversion uses its native CraftItemResponse inventory receipt."""
import copy,unittest
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture
from protocol import decode,first,field,account_snapshot,profile_from_initial
import smart_snapshot as local,scavenger,account_updates,traincraft,farming

ROW=dict(output=dict(id='SCV_001',type=7,pointValue=25),quantity=1,
         inputs=[dict(id='gear',type=11,pointValue=10,quantity=3)],
         surplus=dict(id='surplus',type=7,pointValue=1),change=5)

class ConversionFixture(NativeFixture):
 def __init__(self):
  super().__init__();self.gear=5;self.output=0;self.change=0
 def initial(self):
  initial=super().initial();inventory=decode(initial[5][0])
  inventory[10]=[field(1,'gear')+field(2,self.gear)]
  inventory[5]=[field(1,'SCV_001')+field(2,self.output),field(1,'surplus')+field(2,self.change),field(1,'unrelated')+field(2,7)]
  initial[5]=[local.encode(inventory)];return initial
 def rpc(self,service,method,payload=b''):
  if method!='CraftConversionItem':return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  request=decode(payload);assert service=='CraftingRpc'
  assert request==decode(field(1,scavenger.encoded(ROW['output'],1))+field(2,scavenger.encoded(ROW['inputs'][0],3)))
  self.gear-=3;self.output+=1;self.change+=5
  if self.options.get('timeout'):raise TimeoutError('Conversion fixture reply lost')
  credit=field(4,field(1,'SCV_001')+field(2,1))+field(4,field(1,'surplus')+field(2,5))
  debit=field(13,field(1,'gear')+field(2,3))
  return {1:[field(2,debit)+field(1,credit)]}

class SmartConversionReceiptTests(unittest.TestCase):
 def setUp(self):
  for context in (patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='conversion-fixture')):
   context.start();self.addCleanup(context.stop)
 def test_native_scavenger_conversion_and_surplus_verify_with_only_two_reads(self):
  session=ConversionFixture()
  @local.tracked(end_only=True)
  def run(session):return scavenger.run(session,{'SCV_001':1},lambda _:None,credit_limit=0)
  def quote(initial,needed):
   held=traincraft.counts(decode(initial[5][0]),5)
   return copy.deepcopy(ROW) if held.get('SCV_001',0)<needed['SCV_001'] else None
  with patch.object(scavenger,'craft_quote',return_value=None),patch.object(scavenger,'quote',side_effect=quote):
   profile,result=run(session)
  self.assertIsNone(result['error'],result);self.assertEqual(result['results'][0]['status'],'crafted')
  self.assertEqual(session.calls,['GetInitialData','CraftConversionItem','GetInitialData'])
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertEqual((session.gear,session.output,session.change),(2,1,5));self.assertEqual(farming.balance(profile,2),2000)
  self.assertEqual(result['creditsSpent'],0)
 def test_conversion_projection_applies_material_and_gear_receipt_once(self):
  session=ConversionFixture();session._initial=session.initial();session._last_rpc_updates=[]
  snapshot=local.LocalSnapshot(session,end_only=True);snapshot.observe(profile_from_initial(session,session._initial))
  response={1:[field(2,field(13,field(1,'gear')+field(2,3)))+field(1,field(4,field(1,'SCV_001')+field(2,1))+field(4,field(1,'surplus')+field(2,5)))]}
  snapshot.apply('CraftingRpc','CraftConversionItem',b'',response)
  self.assertTrue(snapshot.valid,snapshot.stop_reason);inventory=decode(session._initial[5][0])
  self.assertEqual(traincraft.counts(inventory,10),{'gear':2})
  self.assertEqual(traincraft.counts(inventory,5),{'SCV_001':1,'surplus':5,'unrelated':7})
  self.assertEqual(snapshot.stats['localUpdates'],1);self.assertEqual(session.calls,[])
 def test_unknown_or_missing_conversion_receipt_is_rejected_without_partial_projection(self):
  for response in ({},{1:[field(1,b'')],99:[b'unknown']}):
   session=ConversionFixture();session._initial=session.initial();session._last_rpc_updates=[];before=copy.deepcopy(session._initial)
   snapshot=local.LocalSnapshot(session,end_only=True);snapshot.observe(profile_from_initial(session,session._initial))
   snapshot.apply('CraftingRpc','CraftConversionItem',b'',response)
   self.assertFalse(snapshot.valid);self.assertEqual(session._initial,before);self.assertEqual(session.calls,[])
 def test_lost_conversion_reply_is_not_retried_and_uses_only_final_reconciliation(self):
  session=ConversionFixture();session.options['timeout']=True
  @local.tracked(end_only=True)
  def run(session):
   account_snapshot(session)
   session.rpc('CraftingRpc','CraftConversionItem',field(1,scavenger.encoded(ROW['output'],1))+field(2,scavenger.encoded(ROW['inputs'][0],3)))
  _,result=run(session)
  self.assertIn('TimeoutError',result['error']);self.assertEqual(session.calls,['GetInitialData','CraftConversionItem','GetInitialData'])
  self.assertEqual((session.gear,session.output,session.change),(2,1,5))

if __name__=='__main__':unittest.main()
