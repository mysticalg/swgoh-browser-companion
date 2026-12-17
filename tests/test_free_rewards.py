import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import free_rewards as f
class FreeRewardsTest(unittest.TestCase):
 def test_bonus_energy_player_reply_is_not_misread_as_inventory(self):
  from unittest.mock import patch
  now=40000
  old=field(1,1)+field(2,now+3600)+field(3,100)+field(4,360)
  new=field(1,1)+field(2,now)+field(3,100)+field(4,360)+field(6,35)
  claim=f.action('energy:1:3600','Bonus energy','45 bonus energy','PlayerRpc','ClaimEnergyReward',field(1,1))
  class Fake:
   def __init__(self):self._initial={2:[field(1,'Player name')+field(4,old)]};self.done=False;self.reads=0
   def account(self):self.reads+=1;return {'serverTime':now,'roster':[],'freeClaims':[]}
   def rpc(self,*args):
    self.done=True;player=field(1,'Player name')+field(4,new);self._initial={2:[player]};return {1:[player]}
  session=Fake()
  with patch.object(f,'plan',side_effect=lambda *a:[] if session.done else [claim]):_,result=f.claim_all_free(session)
  self.assertIsNone(result['error']);self.assertEqual(result['claimed'],1);self.assertEqual(session.reads,2)
  item=result['rewards'][0];self.assertEqual(item['quantity'],45);self.assertEqual(item['icon'],'icon_energy_pve')
  self.assertEqual(result['results'][0]['rewardSource'],'Verified energy increase in native player response')
 def test_bonus_player_reply_without_energy_discloses_unknown_amount(self):
  claim=f.action('energy','Bonus energy','Energy','PlayerRpc','ClaimEnergyReward',field(1,1))
  reply=f.claim_receipt(claim,{1:[field(1,'Player name')]},{},100)
  self.assertEqual(reply[1],[]);self.assertEqual(reply['_unparsedRewardFields'],[15])
 def test_war_chest_and_calendar_level_up_use_their_native_delta_fields(self):
  from rewards import RewardTotals
  delta=field(1,field(1,field(1,1)+field(2,50)))
  for service,method,response,amount in (('BattleRpc','ClaimWarChest',{2:[delta]},50),('PlayerRpc','ClaimDailyReward',{1:[delta],3:[delta]},100)):
   receipt=f.claim_receipt(dict(service=service,method=method),response,{},100)
   totals=RewardTotals();totals.receive(receipt);self.assertEqual(totals.snapshot()['rewards'][0]['quantity'],amount)
 def test_verified_progress_claim_is_emitted_directly_with_native_icon_and_proof(self):
  from unittest.mock import patch
  class Fake:
   def __init__(self):self._initial={20:[field(9,'calendar')+field(7,b'')]};self.reads=0
   def account(self):self.reads+=1;return {'serverTime':100,'freeClaims':f.public_plan(self._initial,100)}
   def rpc(self,*args):self._initial={};return {1:[field(1,field(33,5000)+field(39,0))]}
  session=Fake()
  with patch.object(f,'emit') as emit:_,result=f.claim_all_free(session)
  logs=[call for call in emit.call_args_list if len(call.args)>2 and call.args[2]]
  self.assertEqual(len(logs),1);self.assertEqual(logs[0].args[3],'Rewards')
  item=logs[0].args[2][0];self.assertEqual(item['quantity'],5000);self.assertEqual(item['icon'],'icon_episode_xp')
  self.assertEqual(item['loggedClaims'],result['rewards'][0]['loggedClaims']);self.assertEqual(session.reads,2)
 def test_unknown_receipt_uses_existing_claim_verification_snapshot_without_extra_reads(self):
  class Fake:
   def __init__(self):
    self._initial={20:[field(9,'calendar')+field(7,b'')],5:[field(9,field(1,1)+field(2,100))]};self.reads=0
   def account(self):
    self.reads+=1
    return {'serverTime':100,'freeClaims':f.public_plan(self._initial,100)}
   def rpc(self,*args):
    self._initial={5:[field(9,field(1,1)+field(2,150))]}
    return {1:[field(1,field(36,1))]}
  session=Fake();_,result=f.claim_all_free(session)
  self.assertEqual(session.reads,2);self.assertEqual(result['claimed'],1)
  self.assertEqual(result['rewards'][0]['quantity'],50)
  self.assertEqual(result['results'][0]['rewards'][0]['quantity'],50)
  self.assertEqual(result['results'][0]['rewardSource'],'Verified inventory increase after claim')

 def test_declined_claim_is_not_retried_on_next_batch(self):
  class Fake:
   def __init__(self):self.calls=0;self._initial={18:[field(1,field(1,'offer')+field(2,field(1,13)))]}
   def account(self):return {'serverTime':100,'freeClaims':f.public_plan(self._initial,100)}
   def rpc(self,*args):self.calls+=1;raise f.RpcError(9)
  session=Fake();f.claim_all_free(session);f.claim_all_free(session);self.assertEqual(session.calls,1)
  session._free_declined={};f.claim_all_free(session);self.assertEqual(session.calls,2)
 def test_episode_claim_uses_point_threshold_not_array_position(self):
  from unittest.mock import patch
  definition={'id':'episode','regularImmediateRankRewardPreview':[{'rankStart':1000},{'rankStart':3000}]}
  initial={83:[field(1,'episode')+field(2,4000)+field(3,1000)]}
  with patch.dict(f.CATALOGUE,{'episodes':[definition]}):
   plans=f.plan(initial,100)
  self.assertEqual(len(plans),1);self.assertEqual(first(decode(plans[0]['payload']),1),3000)
 def test_calendars_are_active_unclaimed_and_have_a_reward(self):
  def calendar(id,start,end,claimed=0):return field(9,id)+field(3,start)+field(4,end)+field(8,claimed)+field(7,b'')
  initial={20:[calendar('ready',0,200),calendar('future',101,200),calendar('expired',0,99),calendar('claimed',0,200,1)]}
  self.assertEqual([a['key'] for a in f.plan(initial,100)],['calendar:ready:0'])
 def test_store_requires_free_currency_and_no_dynamic_cost_or_real_product(self):
  def item(id,currency=13,price=0,extra=b''):return field(1,id)+field(2,field(1,currency)+field(2,price)+extra)
  initial={18:[b''.join(field(1,x) for x in [item('free'),item('crystals',2),item('priced',13,1),item('dynamic',extra=field(4,'dynamic-price')),item('iap',extra=field(7,'real-money-product'))])]}
  plans=f.plan(initial,100);self.assertEqual([a['key'] for a in plans],['store:free']);request=decode(plans[0]['payload']);self.assertEqual(first(request,2),13);self.assertEqual(first(request,9),1)
 def test_cooldown_excludes_free_pack(self):
  offer=field(1,13)+field(5,'daily');item=field(1,'pack')+field(2,offer)
  initial={18:[field(1,item)],31:[field(1,'daily')+field(2,200)]}
  self.assertFalse(f.plan(initial,100))
 def test_item_scoped_cooldown_and_daily_cap_hide_claimed_offers(self):
  offer=field(1,13)+field(5,'DAILY_PACK_COOLDOWN')+field(6,'1_PACKS_ACTION_CAP');item=field(1,'pack')+field(2,offer)
  initial={18:[field(1,item)],31:[field(1,'STORE:pack:FREE')+field(2,200000)]}
  self.assertFalse(f.plan(initial,100))
  initial[31]=[];initial[33]=[field(1,'STORE:pack:FREE')+field(2,1)+field(4,200)]
  self.assertFalse(f.plan(initial,100))
 def test_purchase_limit_uses_purchased_stats(self):
  item=field(1,'pack')+field(2,field(1,13))+field(7,1)
  initial={18:[field(1,item)],19:[field(1,field(1,'pack')+field(2,1))]}
  self.assertFalse(f.plan(initial,100))
 def test_batch_rechecks_and_counts_only_verified_changes(self):
  class Fake:
   def __init__(self):self._initial={20:[field(9,'calendar')+field(7,b'')]};self.calls=[]
   def account(self):return {'serverTime':100,'freeClaims':f.public_plan(self._initial,100)}
   def rpc(self,service,method,payload):self.calls.append(method);self._initial={};return {}
  s=Fake();_,r=f.claim_all_free(s);self.assertEqual(s.calls,['ClaimDailyReward']);self.assertEqual(r['claimed'],1)
 def test_uncertain_request_stops_batch_without_retry(self):
  class Fake:
   def __init__(self):self._initial={20:[field(9,'one')+field(7,b''),field(9,'two')+field(7,b'')]};self.calls=0
   def account(self):return {'serverTime':100,'freeClaims':f.public_plan(self._initial,100)}
   def rpc(self,*args):self.calls+=1;raise TimeoutError()
  s=Fake();_,r=f.claim_all_free(s);self.assertEqual(s.calls,1);self.assertEqual(r['claimed'],0);self.assertTrue(r['error'])
class FreeStoreRequirementTests(unittest.TestCase):
 def requirement(self,*items):return field(1,1)+b''.join(field(2,i) for i in items)
 def item(self,kind,value=1,id='',negate=False):return field(1,kind)+field(3,value)+(field(2,id) if id else b'')+field(5,int(negate))
 def test_level_bounds_make_eligible_free_gifts_visible(self):
  req=self.requirement(self.item(20,4),self.item(33,84))
  offer=field(1,'gift')+field(2,field(1,13))+field(31,req)
  for level,expected in ((3,False),(4,True),(84,True),(85,False)):
   initial={2:[field(3,level)],18:[field(1,offer)]}
   self.assertEqual(bool(f.plan(initial,100)),expected)
 def test_calendar_unlock_is_available_only_when_not_already_active(self):
  req=self.requirement(self.item(112,id='calendar',negate=True),self.item(20,10))
  initial={2:[field(3,30)]}
  self.assertTrue(f.store_show_requirement_met(req,initial,100))
  initial[20]=[field(9,'calendar')+field(3,1)+field(4,200)]
  self.assertFalse(f.store_show_requirement_met(req,initial,100))
  initial[20]=[field(9,'calendar')+field(4,99)]
  self.assertTrue(f.store_show_requirement_met(req,initial,100))
  initial[20]=[field(9,'calendar')+field(16,b'unknown')]
  self.assertFalse(f.store_show_requirement_met(req,initial,100))
 def test_unknown_negated_gates_and_or_are_not_admitted(self):
  self.assertFalse(f.store_show_requirement_met(self.requirement(self.item(999,negate=True)),{},100))
  self.assertFalse(f.store_show_requirement_met(field(1,2)+field(2,self.item(20,1)),{2:[field(3,85)]},100))
 def test_pass_gates_require_current_owned_entitlement(self):
  for kind,tag in ((119,4),(120,5)):
   req=self.requirement(self.item(kind))
   self.assertFalse(f.store_show_requirement_met(req,{83:[field(1,'episode')]},100))
   self.assertTrue(f.store_show_requirement_met(req,{83:[field(1,'episode')+field(tag,1)]},100))
 def test_returning_player_days_gate_reads_native_returning_status(self):
  req=self.requirement(self.item(141,14))
  self.assertFalse(f.store_show_requirement_met(req,{2:[field(3,85)]},100))
  initial={2:[field(3,85)+field(53,field(1,13))]}
  self.assertFalse(f.store_show_requirement_met(req,initial,100))
  initial[2]=[field(3,85)+field(53,field(1,14))]
  self.assertTrue(f.store_show_requirement_met(req,initial,100))
  negated=self.requirement(self.item(141,14,negate=True))
  self.assertFalse(f.store_show_requirement_met(negated,initial,100))
  initial[2]=[field(3,85)+field(53,field(1,13))]
  self.assertTrue(f.store_show_requirement_met(negated,initial,100))
 def test_galactic_bundle_gate_reads_player_ownership_flag(self):
  req=self.requirement(self.item(95))
  self.assertFalse(f.store_show_requirement_met(req,{2:[field(3,85)]},100))
  self.assertTrue(f.store_show_requirement_met(req,{2:[field(3,85)+field(44,1)]},100))
  negated=self.requirement(self.item(95,negate=True))
  self.assertFalse(f.store_show_requirement_met(negated,{2:[field(3,85)+field(44,1)]},100))
  self.assertTrue(f.store_show_requirement_met(negated,{2:[field(3,85)]},100))
 def test_visibility_never_changes_free_currency_requirement(self):
  req=self.requirement(self.item(20,1))
  for currency,price in ((2,0),(13,1),(4,100)):
   offer=field(1,'gift')+field(2,field(1,currency)+field(2,price))+field(31,req)
   self.assertFalse(f.plan({2:[field(3,85)],18:[field(1,offer)]},100))

if __name__=='__main__':unittest.main()
