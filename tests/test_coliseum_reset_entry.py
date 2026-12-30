"""Only the retained owning reset guard may retire an entry never dispatched."""
from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from test_coliseum_history_reconcile import initial
import test_coliseum_combat_plan as fixture
import coliseum_combat_driver as driver
import coliseum_journal as journals
import coliseum_reset_entry as reset
import account_updates
import smart_reset_periods

class Account:
 def __init__(self):self._initial=initial(0,250,1);self.reads=0
 def account(self):self.reads+=1;return {'serverTime':fixture.NOW}
 def rpc(self,*a):raise AssertionError('Reset recovery must never send a battle')

class ResetEntryTests(unittest.TestCase):
 def setUp(self):
  self.account=Account();self.journal=journals.Journal()
  plan=fixture.plans.plan(self.account._initial,fixture.NOW)
  self.context=driver._context(self.account,plan,'source-reset-job')
  self.token=self.journal.begin(self.context,plan['request'])
  self.owner=SimpleNamespace(session=self.account,daily_reset_reached=True,valid=True,stop_reason=None,battle_identifier=None,stats={'remoteSnapshots':2,'fallbacks':0})
  self.account._era_overcharge_context={'owner':self.owner}
  self.account._galactic_war_combat_checks={'owner':'source-reset-job','items':[]}
  self.result=dict(stoppedForDailyReset=True,dailyReset=dict(finalAccountConfirmed=True,nativePeriodAdvanced=True,reachedDuringRun=True),stageFailures=[])
  p=patch.object(journals,'for_session',return_value=self.journal);p.start();self.addCleanup(p.stop)
  p=patch.dict(reset._PROOFS,{},clear=True);p.start();self.addCleanup(p.stop)
 def test_exact_source_guard_and_two_native_reads_retire_without_rpc(self):
  self.assertTrue(reset.remember(self.account,self.account.account(),self.result))
  _,report=reset.run(self.account,{},lambda _:None)
  self.assertIsNone(report['error']);self.assertEqual(self.account.reads,3)
  row=self.journal._read()[self.token];self.assertEqual(row['state'],'not-sent');self.assertTrue(row['dispatchCancelled'])
  self.assertIsNone(self.journal.blocked(self.context,account_wide=True))
 def test_receipt_observed_or_another_job_never_grants_recovery(self):
  for change in ('receipt','different-job','live-owner','invalid-snapshot'):
   with self.subTest(change=change):
    account=deepcopy(self.account);account._era_overcharge_context['owner'].session=account
    if change=='receipt':account._last_battle_start_data=b''
    if change=='different-job':account._galactic_war_combat_checks['owner']='other'
    if change=='live-owner':account._smart_snapshot=account._era_overcharge_context['owner']
    if change=='invalid-snapshot':account._era_overcharge_context['owner'].valid=False
    self.assertFalse(reset.remember(account,account.account(),self.result))
 def test_changed_native_counter_keeps_journal_blocked(self):
  self.assertTrue(reset.remember(self.account,self.account.account(),self.result))
  before=self.journal._read();self.account._initial=initial(0,250,2)
  _,report=reset.run(self.account,{},lambda _:None)
  self.assertIsNotNone(report['error']);self.assertEqual(self.journal._read(),before)
 def test_pretransport_daily_reset_is_marked_without_invoking_original_rpc(self):
  class Client:
   sent=0
   def account(self,*a,**kw):return {}
   def rpc(self,*a,**kw):self.sent+=1;return {}
  account_updates.install(Client);client=Client()
  def stop(*a):raise smart_reset_periods.DailyResetReached('reset')
  client._smart_snapshot=SimpleNamespace(before_rpc=stop)
  with self.assertRaises(smart_reset_periods.DailyResetReached) as caught:client.rpc('BattleRpc','BattleStart',b'entry')
  self.assertFalse(caught.exception.rpc_request_sent);self.assertEqual(client.sent,0)
  self.assertEqual((caught.exception.rpc_service,caught.exception.rpc_method),('BattleRpc','BattleStart'))

if __name__=='__main__':unittest.main()
