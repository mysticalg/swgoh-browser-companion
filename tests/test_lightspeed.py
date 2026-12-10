import sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import lightspeed as ls
from protocol import field,decode,first,text

class Session:
 def __init__(self,wrong=None):self.tokens={'owned':'named'};self.level=1;self.stars=1;self.gear=1;self.relic=1;self.credits=100;self.crystals=50;self.materials={};self.calls=[];self.wrong=wrong;self.update()
 def update(self):
  unit=field(1,'unit')+field(2,'A:ONE_STAR')+field(9,self.level)+field(8,self.stars)+field(19,self.gear)+field(22,field(1,self.relic))
  self._initial={5:[field(1,unit)+b''.join(field(14,field(1,id)+field(3,definition)) for id,definition in self.tokens.items())+b''.join(field(5,field(1,id)+field(2,qty)) for id,qty in self.materials.items())]}
 def account(self):return dict(serverTime=1,currencies=[dict(type=1,quantity=self.credits),dict(type=2,quantity=self.crystals)],roster=[])
 def rpc(self,service,method,payload):
  assert (service,method)==('LightspeedTokenRpc','ApplyLightspeedToken');p=decode(payload);assert text(p,2)=='A';self.calls.append(text(p,1))
  if self.wrong!='token':self.tokens.pop(text(p,1))
  if 'unitshard_A' in self.materials:self.materials['unitshard_A']-=min(300,self.materials['unitshard_A'])
  if self.wrong=='materials':self.materials['gear_mat']-=1
  self.level=84 if self.wrong=='level' else 85;self.stars=7;self.gear=13;self.relic=3;self.credits-=int(self.wrong=='credits');self.crystals-=int(self.wrong=='crystals');self.update();return {}

class LightspeedTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.data=dict(tokens={'named':dict(applicableUnitDefs=['A'],combatType=1,unitUpgrade=dict(level=85,rarity=7,tier=13,relicTier=3))})
  self.stack.enter_context(patch.object(ls,'DATA',self.data));self.stack.enter_context(patch.object(ls,'UNITS',{'A':dict(type=1,name='A')}));self.stack.enter_context(patch.object(ls.objectives,'upgrade_targets',return_value=[]))
  self.stack.enter_context(patch.dict(ls.traincraft.DATA,{'promotionChains':{'A':{str(i):dict(materials=[dict(id='unitshard_A',quantity=50)]) for i in range(1,7)}}}))
 def test_exact_owned_token_and_base_id_are_used_and_stats_are_verified(self):
  s=Session();_,r=ls.run(s,{},lambda _:None);self.assertIsNone(r['error']);self.assertEqual(s.calls,['owned']);self.assertEqual(r['tokensUsed'],1);self.assertEqual((s.level,s.stars,s.gear,s.relic),(85,7,13,3));self.assertEqual((s.credits,s.crystals),(100,50))
 def test_already_sufficient_core_stats_do_not_consume_token(self):
  s=Session();s.level=85;s.stars=7;s.gear=13;s.relic=3;s.update();_,r=ls.run(s,{},lambda _:None);self.assertEqual(s.calls,[])
 def test_wrong_consumption_stats_or_currency_stops_after_one_write(self):
  for wrong in ('token','level','credits','crystals'):
   s=Session(wrong);_,r=ls.run(s,{},lambda _:None);self.assertEqual(s.calls,['owned']);self.assertIn('did not match',r['error'])
 def test_unknown_expired_or_ineligible_token_is_preserved(self):
  s=Session();s.tokens={'owned':'unknown'};s.update();_,r=ls.run(s,{},lambda _:None);self.assertEqual(s.calls,[])
  s=Session();s._initial[5][0]=s._initial[5][0].replace(field(14,field(1,'owned')+field(3,'named')),field(14,field(1,'owned')+field(2,1)+field(3,'named')));_,r=ls.run(s,{},lambda _:None);self.assertEqual(s.calls,[])
 def test_only_native_shards_needed_for_granted_rarity_are_consumed(self):
  for amount,left in ((12,0),(500,200)):
   s=Session();s.materials={'unitshard_A':amount,'gear_mat':100};s.update();_,r=ls.run(s,{},lambda _:None)
   self.assertIsNone(r['error']);self.assertEqual(s.materials,{'unitshard_A':left,'gear_mat':100})
 def test_unrelated_material_debit_stops_with_exact_diagnostic(self):
  s=Session('materials');s.materials={'gear_mat':100};s.update();_,r=ls.run(s,{},lambda _:None)
  self.assertIn('gear_mat',r['error']);self.assertEqual(s.calls,['owned'])
 def test_unknown_native_shard_chain_is_not_consumed(self):
  with patch.dict(ls.traincraft.DATA,{'promotionChains':{}}):
   s=Session();_,r=ls.run(s,{},lambda _:None);self.assertEqual(s.calls,[])
 def test_token_below_existing_rarity_does_not_charge_shards(self):
  self.assertEqual(ls.shard_cost('A',7,4,{'unitshard_A':100}),{})
 def test_negative_native_skill_sentinel_is_decoded_as_signed_int32(self):
  self.assertEqual(ls.skill_tiers({16:[field(1,'basic')+field(2,(1<<64)-1)]}),{'basic':-1})
 def test_named_tokens_precede_flexible_tokens(self):
  self.data['tokens']['flex']=dict(self.data['tokens']['named'],applicableUnitDefs=['A','B']);s=Session();s.tokens={'flex-instance':'flex','owned':'named'};s.update();rows=ls.quotes(s._initial,s.account());self.assertEqual(rows[0]['tokenId'],'owned')
 def test_uncertain_application_is_never_retried(self):
  s=Session()
  with patch.object(s,'rpc',side_effect=TimeoutError) as rpc:_,r=ls.run(s,{},lambda _:None)
  self.assertEqual(rpc.call_count,1);self.assertIn('could not be confirmed',r['error'])
 def test_invalid_payloads_are_rejected_without_account_reads(self):
  for p in [dict(maxTokens=0),dict(maxTokens=True),dict(crystalLimit=1)]:
   with self.assertRaises(ValueError):ls.run(None,p,lambda _:None)

 def test_smart_upgrade_switch_applies_tokens_without_farming_or_quest_selection(self):
  import smart
  s=Session();p=dict(s.account(),level=85,dailies=[])
  for enabled in (True,False):
   with patch.object(s,'account',return_value=p),patch.object(smart.lightspeed,'run',return_value=(p,dict(results=[],crystalsSpent=0))) as apply:
    _,result=smart.run(s,dict(steps=[],autoResources=False,autoFarming=False,autoUpgrades=enabled),lambda _:None)
    self.assertIsNone(result['error']);self.assertEqual(apply.call_count,int(enabled))

if __name__=='__main__':unittest.main()
