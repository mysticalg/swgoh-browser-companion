"""Native reward/assignment orchestration and monotonic point allocation."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'helper'),str(Path(__file__).parent)]
import era_overcharge as overcharge
from protocol import decode,field,first,text
from smart_snapshot import encode
from test_coliseum_combat_plan import NOW
from snapshot_native_fixture import NativeFixture
import account_updates

ERA='ERA11_ROGUEONE'
OFFENSE='offense_percent_speed_stat_group_01'
HEALTH='max_health_percent_speed_stat_group_01'
POTENCY='potency_speed_stat_group_01'


class Account:
 def __init__(self,points=110,claimed=20,*,lost=False):
  self.status={1:[ERA.encode()],3:[field(1,'MOROFF')+field(2,20)],7:[points],4:[claimed]}
  self._initial={1:[b'player'],84:[encode(self.status)],5:[b'']}
  self.calls=[];self.ranks=[];self.lost=lost;self.bad_response=False
 def account(self):return dict(allyCode='123456789',serverTime=NOW,currencies=[],energy=[],level=85)
 def rpc(self,service,method,payload=b''):
  self.calls.append(method);request=decode(payload)
  if method=='ClaimTotalEraLevelReward':
   self.ranks.append(first(request,1))
   self.status[4]=[first(request,1)];self.status[7]=[first(self.status,7)+10];self._initial[84]=[encode(self.status)]
   return {1:[b'']}
  if method=='UpdateOverchargeStatGroups':
   base=text(request,1);loaned=base=='PAO';tag=8 if loaned else 3
   row=decode(next((raw for raw in self.status.get(tag,[]) if text(decode(raw),1)==base),field(1,base)))
   groups={text(decode(raw),1):first(decode(raw),3) for raw in request.get(2,[])}
   row[3 if loaned else 4]=[field(1,k)+field(3,v) for k,v in groups.items()]
   row[2 if loaned else 3]=[sum(groups.values())*10]
   self.status[tag]=[raw for raw in self.status.get(tag,[]) if text(decode(raw),1)!=base]+[encode(row)]
   self._initial[84]=[encode(self.status)]
   if self.lost:raise OSError('lost response')
   return {1:[encode({1:[b'wrong-era']}) if self.bad_response else encode(self.status)]}
  raise AssertionError(method)


class OverchargeTests(unittest.TestCase):
 def run_account(self,account,apply=True):
  with patch.object(overcharge,'targets',return_value=[('MOROFF',False),('PAO',True)]):
   return overcharge.run(account,dict(apply=apply),lambda _:None)
 def test_starred_stats_fill_earlier_tiers_without_lowering_existing_levels(self):
  definition=overcharge.DATA['eras'][ERA]
  result=overcharge.allocation(definition,'MOROFF',dict(groups={},applied=0),110)
  self.assertEqual(result['groups'],{OFFENSE:4,HEALTH:4,POTENCY:3});self.assertEqual(result['applied'],110)
  after=overcharge.allocation(definition,'MOROFF',result,120)
  self.assertEqual(after['groups'],{OFFENSE:4,HEALTH:4,POTENCY:4})
  self.assertIsNone(overcharge.allocation(definition,'MOROFF',result,110))
 def test_each_owned_and_loaned_unit_gets_the_native_allowance(self):
  account=Account();_,report=self.run_account(account)
  self.assertIsNone(report['error']);self.assertEqual(report['unitsUpdated'],2)
  self.assertEqual(overcharge._int(account.status,7),110)
  for loaned,base in ((False,'MOROFF'),(True,'PAO')):
   self.assertEqual(overcharge._records(account.status,loaned)[base]['applied'],110)
  self.assertTrue(report['verification']['verified'])
  before=len(account.calls);self.run_account(account);self.assertEqual(len(account.calls),before)
 def test_obsolete_zero_point_counter_does_not_override_saved_native_stat_levels(self):
  account=Account();account.status[3]=[field(1,'MOROFF')+field(2,20)+field(4,field(1,OFFENSE)+field(3,1))]
  actual=overcharge._records(account.status,False)['MOROFF']
  self.assertEqual(actual['reportedApplied'],0);self.assertEqual(actual['applied'],10)
  planned=overcharge.allocation(overcharge.DATA['eras'][ERA],'MOROFF',actual,110)
  self.assertEqual(planned['applied'],110);self.assertGreaterEqual(planned['groups'][OFFENSE],1)
 def test_earned_rank_is_claimed_before_spending_new_points(self):
  account=Account(points=100,claimed=0);_,report=self.run_account(account)
  self.assertIsNone(report['error']);self.assertEqual(account.calls[0],'ClaimTotalEraLevelReward')
  self.assertEqual(overcharge._int(account.status,4),20);self.assertEqual(report['claimed'],7)
  self.assertEqual(account.ranks,[5,8,11,14,16,18,20])
  self.assertEqual(report['unitsUpdated'],2)
 def test_apply_off_collects_without_changing_unit_allocations(self):
  account=Account(claimed=0);_,report=self.run_account(account,False)
  self.assertIsNone(report['error']);self.assertTrue(account.calls);self.assertTrue(all(method=='ClaimTotalEraLevelReward' for method in account.calls))
  self.assertFalse(overcharge._records(account.status,True))
 def test_current_total_is_not_mistaken_for_a_claimable_native_milestone(self):
  account=Account(claimed=35);account.status[3]=[field(1,'MOROFF')+field(2,66)];account._initial[84]=[encode(account.status)]
  _,report=self.run_account(account,False)
  self.assertIsNone(report['error']);self.assertFalse(account.calls)
 def test_lost_reply_is_never_replayed_after_saved_native_groups_confirm_it(self):
  account=Account(lost=True);_,report=self.run_account(account)
  self.assertIsNotNone(report['error']);self.assertEqual(account.calls,['UpdateOverchargeStatGroups'])
  account.lost=False;_,report=self.run_account(account)
  self.assertIsNone(report['error']);self.assertEqual(account.calls.count('UpdateOverchargeStatGroups'),2)
  self.assertTrue(overcharge._records(account.status,True).get('PAO'))
 def test_bad_response_is_not_accepted_as_saved_allocation(self):
  account=Account();account.bad_response=True;_,report=self.run_account(account)
  self.assertIn('not confirmed',report['error']);self.assertEqual(len(account.calls),1)
 def test_existing_unknown_groups_or_mismatched_points_are_rejected(self):
  definition=overcharge.DATA['eras'][ERA]
  for current in (dict(groups={'unknown':1},applied=10),dict(groups={OFFENSE:1},applied=0)):
   with self.assertRaises(ValueError):overcharge.allocation(definition,'MOROFF',current,110)
 def test_corrupt_journal_is_preserved(self):
  with tempfile.TemporaryDirectory() as folder:
   path=Path(folder)/'history.json';path.write_text('{broken')
   with self.assertRaises(ValueError):overcharge.Journal(path).read()
   self.assertEqual(path.read_text(),'{broken')
 def test_unconfirmed_prior_job_prevents_all_new_writes(self):
  account=Account();journal=overcharge._journal(account)
  journal.memory=[dict(token='old',era=ERA,kind='allocate',base='MOROFF',loaned=False,rank=0,groups={OFFENSE:1},applied=10,points=110,state='pending')]
  _,report=self.run_account(account)
  self.assertIn('unconfirmed',report['error']);self.assertFalse(account.calls)
 def test_future_or_expired_eras_do_not_claim_or_allocate(self):
  account=Account()
  with patch.object(overcharge,'definition',return_value=None):_,report=self.run_account(account)
  self.assertIsNone(report['error']);self.assertFalse(account.calls)
 def test_missing_or_invalid_server_time_never_schedules_era_work(self):
  account=Account(claimed=0)
  for profile in ({},{'serverTime':None},{'serverTime':True},{'serverTime':0},{'serverTime':float('nan')}):
   self.assertFalse(overcharge.has_work(account._initial,profile,True))
  self.assertFalse(account.calls)
 def test_a_current_unconfirmed_coliseum_attempt_prevents_stat_changes(self):
  account=Account()
  class History:
   def _read(self):return {'attempt':dict(state='uncertain',runId='current-job')}
  with patch.object(overcharge.coliseum_journal,'for_session',return_value=History()),patch.object(overcharge.job_control,'current',return_value={'id':'current-job'}):_,report=self.run_account(account)
  self.assertIn('current Coliseum',report['error']);self.assertFalse(account.calls)
 def test_old_battle_quarantine_is_preserved_while_independent_stats_are_applied(self):
  account=Account();rows={'attempt':dict(state='uncertain',runId='prior-job')}
  class History:
   def _read(self):return copy.deepcopy(rows)
  with patch.object(overcharge.coliseum_journal,'for_session',return_value=History()):_,report=self.run_account(account)
  self.assertIsNone(report['error']);self.assertTrue(report['coliseumHistoryPending'])
  self.assertEqual(report['unitsUpdated'],2);self.assertEqual(rows['attempt']['state'],'uncertain')
 def test_accepted_same_owner_participation_receipt_allows_overcharge_before_final_snapshot(self):
  from types import SimpleNamespace
  account=Account();owner=SimpleNamespace(revision='fixture');account._smart_snapshot=owner
  account._coliseum_pending=[dict(snapshotOwner=owner,token='entry',report={'error':None},score=dict(verified=True,score=1))]
  class History:
   def _read(self):return {'entry':dict(state='submitted',runId='current-job')}
  with patch.object(overcharge.coliseum_journal,'for_session',return_value=History()),patch.object(overcharge.job_control,'current',return_value={'id':'current-job'}):
   self.assertTrue(overcharge._coliseum_admission(account,owner))
   for invalid in (dict(verified=False,score=1),dict(verified=True,score=0)):
    account._coliseum_pending[0]['score']=invalid
    with self.assertRaises(ValueError):overcharge._coliseum_admission(account,owner)


class NativeAccount(NativeFixture):
 def __init__(self,drop_saved=False):
  super().__init__();self.model=Account(points=100,claimed=0);self.drop_saved=drop_saved
 def initial(self):
  row=super().initial();status=copy.deepcopy(self.model.status)
  if self.drop_saved and 'UpdateOverchargeStatGroups' in self.calls:
   status[3]=[field(1,'MOROFF')+field(2,20)];status.pop(8,None)
  row[84]=[encode(status)]
  row[5][0]+=field(1,field(1,'moroff')+field(2,'MOROFF:THREE_STAR')+field(8,3)+field(9,1)+field(19,1))
  return row
 def rpc(self,service,method,payload=b''):
  if method not in ('ClaimTotalEraLevelReward','UpdateOverchargeStatGroups'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[]
  response=self.model.rpc(service,method,payload)
  if method=='ClaimTotalEraLevelReward':response={1:[field(1,field(39,10))]}
  return response


class NativeSnapshotOverchargeTests(unittest.TestCase):
 def run_account(self,account):
  with patch.object(overcharge,'targets',return_value=[('MOROFF',False),('PAO',True)]),patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='overcharge'):
   return overcharge.run(account,dict(apply=True),lambda _:None)
 def test_claim_and_two_unit_assignments_use_two_native_snapshots(self):
  account=NativeAccount();_,report=self.run_account(account)
  self.assertIsNone(report['error'],report)
  self.assertEqual(account.calls,['GetInitialData']+['ClaimTotalEraLevelReward']*7+['UpdateOverchargeStatGroups']*2+['GetInitialData'])
  self.assertEqual(report['snapshotStats']['remoteSnapshots'],2);self.assertEqual(report['snapshotStats']['fallbacks'],0)
  self.assertTrue(report['verification']['verified']);self.assertTrue(all(row['status']=='verified' for row in report['results']))
  self.assertFalse(overcharge._journal(account).read())
 def test_final_native_mismatch_preserves_pending_history_and_blocks_replay(self):
  account=NativeAccount(drop_saved=True);_,report=self.run_account(account)
  self.assertIn('unconfirmed',report['error']);self.assertTrue(report['reconciliationNeeded'])
  self.assertTrue(overcharge._journal(account).read())
  calls=account.calls.count('UpdateOverchargeStatGroups');self.run_account(account)
  self.assertEqual(account.calls.count('UpdateOverchargeStatGroups'),calls)


if __name__=='__main__':unittest.main()
