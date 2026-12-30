"""Free native routes, exact costs and duplicate prevention; no live calls."""
import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'helper'),str(Path(__file__).parent)]
import moroff_preparation as prep
import coliseum_combat_plan as combat
import events
from protocol import decode,field,first
from smart_snapshot import encode
from test_coliseum_combat_plan import held,NOW
from test_marquee_replays import IDENTIFIER,PARENT

KEY='EVENTS:MARQUEE:MOROFF_L80:4:TIER01'
ROUTE=dict(event='open-event',instance='instance',mission='TIER01',identifier=IDENTIFIER,squad=field(4,4),
           costs=[],mode='win',progress=3)


class Account:
 def __init__(self,modules=0,*,lost_finish=False,lost_upgrade=False,no_modules=False,bad_cost=False):
  self._initial=held();state=decode(self._initial[84][0]);state[3]=[]
  self._initial[84]=[encode(state)];self._initial[1]=[b'player'];self._initial[2]=[field(19,123456789)+field(3,37)]
  inventory=decode(self._initial[5][0]);self.units=inventory.get(1,[])
  self.modules=modules;self.coins=1000;self.crystals=100;self.level=0
  self.lost_finish=lost_finish;self.lost_upgrade=lost_upgrade;self.no_modules=no_modules;self.bad_cost=bad_cost
  self.calls=[];self.reads=0;self.sync()
 def sync(self):
  self._initial[5]=[b''.join(field(1,r) for r in self.units)+field(5,field(1,prep.MODULE)+field(2,self.modules))
      +field(9,field(1,50)+field(2,self.coins))+field(9,field(1,2)+field(2,self.crystals))+field(9,field(1,15)+field(2,100))]
  state=decode(self._initial[84][0]);state[3]=[field(1,'MOROFF')+field(2,self.level)] if self.level else []
  self._initial[84]=[encode(state)]
 def account(self):
  self.reads+=1
  return dict(allyCode='123456789',serverTime=NOW,level=37,energy=[],currencies=[dict(type=50,quantity=self.coins),dict(type=2,quantity=self.crystals),dict(type=15,quantity=100)])
 def rpc(self,service,method,payload=b''):
  self.calls.append(method)
  if method=='GetEvents':return {}
  if method=='BattleStart':return {1:[field(1,123)+field(10,0)+field(4,field(3,'1'))]}
  if method in ('BattleFinish','RedeemGrindTicketsMulti'):
   self._initial[62]=[field(1,IDENTIFIER)+field(2,7)]
   if not self.no_modules:self.modules+=5
   self.sync()
   if self.lost_finish:raise OSError('lost reply')
   return {}
  if method=='LevelUpEraUnit':
   self.level=1;self.modules-=4 if self.bad_cost else 5;self.coins-=100;self.sync()
   if self.lost_upgrade:raise OSError('lost reply')
   return {}
  raise AssertionError(method)


class MoroffPreparationTests(unittest.TestCase):
 def run_account(self,account,routes=None):
  with patch.object(prep,'_routes',return_value=[ROUTE] if routes is None else routes):
   return prep.run(account,{},lambda _:None)
 def test_first_clear_then_first_era_upgrade_verifies_saved_inventory_and_exact_costs(self):
  account=Account();_,r=self.run_account(account)
  self.assertIsNone(r['error']);self.assertEqual((r['farmed'],r['upgraded'],r['crystalsSpent']),(5,1,0))
  self.assertEqual(account.calls,['GetEvents','BattleStart','BattleFinish','LevelUpEraUnit'])
  self.assertEqual((account.modules,account.coins,account.level),(0,900,1));self.assertFalse(account._moroff_preparation)
 def test_native_sim_is_used_for_an_already_cleared_route(self):
  account=Account();_,r=self.run_account(account,[dict(ROUTE,mode='sim',progress=7)])
  self.assertIsNone(r['error']);self.assertNotIn('BattleStart',account.calls)
  self.assertEqual(account.calls,['GetEvents','RedeemGrindTicketsMulti','LevelUpEraUnit'])
 def test_owned_modules_skip_farming_and_never_over_upgrade(self):
  account=Account(20);_,r=self.run_account(account)
  self.assertIsNone(r['error']);self.assertEqual(account.calls,['LevelUpEraUnit'])
  self.assertEqual((account.level,account.modules),(1,15))
 def test_unavailable_route_or_currency_is_an_honest_block(self):
  for poor in (False,True):
   account=Account()
   if poor:account.coins=0;account.sync()
   _,r=self.run_account(account,[])
   self.assertIsNone(r['error']);self.assertEqual(r['results'][-1]['status'],'blocked')
   self.assertFalse(any(m!='GetEvents' for m in account.calls))
 def test_closed_or_exhausted_coliseum_does_not_farm(self):
  account=Account()
  with patch.object(combat,'preparation',return_value=None):_,r=self.run_account(account)
  self.assertIsNone(r['error']);self.assertFalse(account.calls)
 def test_missing_module_receipt_is_not_repeated(self):
  account=Account(no_modules=True)
  _,first_report=self.run_account(account);_,again=self.run_account(account)
  self.assertIn('did not deliver',first_report['error']);self.assertIn('no repeat',again['error'])
  self.assertEqual(account.calls.count('BattleStart'),1);self.assertNotIn('LevelUpEraUnit',account.calls)
 def test_lost_first_clear_is_settled_from_saved_stars_without_reentry(self):
  account=Account(lost_finish=True)
  _,r=self.run_account(account);self.assertIsNotNone(r['error'])
  _,r=self.run_account(account)
  self.assertIsNone(r['error']);self.assertEqual(account.calls.count('BattleStart'),1)
  self.assertEqual(account.calls.count('LevelUpEraUnit'),1)
 def test_lost_upgrade_is_not_repeated_after_native_level_confirmation(self):
  account=Account(5,lost_upgrade=True)
  _,r=self.run_account(account);self.assertIsNotNone(r['error'])
  _,r=self.run_account(account)
  self.assertIsNone(r['error']);self.assertEqual(account.calls.count('LevelUpEraUnit'),1)
  self.assertFalse(account._moroff_preparation)
 def test_upgrade_cost_mismatch_stops(self):
  account=Account(5,bad_cost=True);_,r=self.run_account(account)
  self.assertIn('exact upgrade costs',r['error'])
  self.assertEqual(account.calls,['LevelUpEraUnit'])
 def test_unconfirmed_coliseum_attempt_blocks_preparation(self):
  account=Account()
  class History:
   def _read(self):return {'attempt':dict(state='uncertain')}
  with patch.object(prep.coliseum_history,'for_session',return_value=History()):_,r=self.run_account(account)
  self.assertIn('earlier Coliseum',r['error']);self.assertFalse(account.calls)
 def test_switches_are_respected_without_native_reads(self):
  account=Account()
  for payload in ({},{'autoUpgrades':False},{'autoUpgrades':True,'steps':['quests']}):
   self.assertIsNone(prep.before_action(account,dict(payload,coliseumRoutine=False),lambda _:None))
  self.assertEqual(account.reads,0);self.assertFalse(account.calls)
 def test_standard_routine_prepares_owned_moroff_even_with_old_upgrades_and_step_exclusions(self):
  account=Account(5)
  with patch.object(prep,'profile_from_initial',return_value=account.account()):
   value=prep.before_action(account,dict(autoUpgrades=False,steps=['free']),lambda _:None)
  self.assertIsNone(value[1]['error']);self.assertEqual(value[1]['upgraded'],1)
  self.assertEqual(account.calls,['LevelUpEraUnit']);self.assertEqual(value[1]['crystalsSpent'],0)
 def test_invalid_routine_flag_never_prepares_before_option_validation(self):
  account=Account(5)
  self.assertIsNone(prep.before_action(account,dict(autoUpgrades=True,coliseumRoutine='yes'),lambda _:None))
  self.assertEqual(account.calls,[]);self.assertEqual(account.reads,0)
 def test_smart_seed_is_replaced_by_fresh_verified_level(self):
  account=Account(5);account._smart_start_snapshot=({},copy.deepcopy(account._initial),0,{'old':1})
  with patch.object(prep,'profile_from_initial',return_value=account.account()):
   value=prep.before_action(account,dict(autoUpgrades=True,steps=['coliseum']),lambda _:None)
  self.assertIsNone(value[1]['error']);self.assertEqual(account._smart_start_snapshot[1],account._initial)
  self.assertEqual(account._smart_start_snapshot[3],{'old':1})
 def test_preparation_never_emits_an_executable_battle_or_an_invented_level(self):
  account=Account();row=combat.preparation(account._initial,NOW)
  self.assertEqual(row['beforeLevel'],0);self.assertIsNone(combat.plan(account._initial,NOW))
  self.assertFalse({'request','squad','identifier'} & row.keys())
 def test_zero_loaned_level_uses_only_a_qualified_native_entry_fallback(self):
  account=Account(5);account.level=1;account.sync()
  state=decode(account._initial[84][0]);state.pop(5,None);account._initial[84]=[encode(state)]
  result=combat.status(account._initial,NOW)
  self.assertFalse(result['supported']);self.assertTrue(result['nativeEntryFallback'])
  self.assertIsNone(combat.plan(account._initial,NOW))
  self.assertNotIn(5,decode(account._initial[84][0]))
  account.level=0;account.sync()
  self.assertFalse(combat.status(account._initial,NOW).get('nativeEntryFallback'))
 def test_smart_fallback_never_admits_consumed_or_uncertain_attempts(self):
  import smart
  row=dict(error=None,crystalsSpent=0,battles=0,availability='ineligible',nativeEntryFallback=True,results=[dict(status='blocked')])
  self.assertTrue(smart.untouched_coliseum_preflight(row))
  for key in ('battles','upgraded','verificationPending','spent','spendingUncertain','reconciliationNeeded'):
   self.assertFalse(smart.untouched_coliseum_preflight(dict(row,**{key:1})))
  self.assertFalse(smart.untouched_coliseum_preflight(dict(row,nativeEntryFallback=False)))
  self.assertFalse(smart.untouched_coliseum_preflight(dict(row,error='unknown outcome')))
 def test_free_route_filter_rejects_paid_or_unrelated_sources(self):
  account=Account();name=prep.item_name('material',prep.MODULE)
  with patch.object(events,'event_plan',return_value=[ROUTE]),patch.dict(prep.farming.DROPS,{KEY:[name]}):
   self.assertEqual(prep._routes(account._initial,{},account.account()),[ROUTE])
   with patch.dict(events.MISSIONS,{KEY:dict(events.MISSIONS[KEY],cost=[dict(type=8)])}):
    self.assertFalse(prep._routes(account._initial,{},account.account()))
  with patch.object(events,'event_plan',return_value=[ROUTE]),patch.dict(prep.farming.DROPS,{KEY:['Other item']}):
   self.assertFalse(prep._routes(account._initial,{},account.account()))
 def test_free_routes_allow_only_one_sim_ticket_debit_and_no_energy_or_material_debit(self):
  before=dict(currencies=[dict(type=15,quantity=3),dict(type=2,quantity=10)],energy=[dict(type=1,current=20)])
  after=copy.deepcopy(before);after['currencies'][0]['quantity']=2
  prep._free_debits(before,after,{}, {},'sim')
  with self.assertRaises(ValueError):prep._free_debits(before,after,{}, {},'win')
  after=copy.deepcopy(before);after['energy'][0]['current']=19
  with self.assertRaises(ValueError):prep._free_debits(before,after,{}, {},'win')
  with self.assertRaises(ValueError):prep._free_debits(before,before,{'owned':2},{'owned':1},'win')


if __name__=='__main__':unittest.main()
