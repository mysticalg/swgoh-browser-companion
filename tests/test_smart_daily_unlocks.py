"""Level progress must not leave newly available dailies for the next run."""
import copy,unittest
from contextlib import ExitStack
from unittest.mock import patch
import test_smart_daily_first as fixture
from snapshot_native_fixture import NativeFixture
import account_updates,smart,smart_snapshot,smart_daily_unlocks

class DailyUnlocks(unittest.TestCase):
 def test_new_daily_after_level_progress_is_run_before_final_claims(self):
  session=fixture.Session();session.profile['level']=38;order=[]
  def campaign(*args,**kwargs):
   order.append('campaign');session.profile['level']=40
   return session.account(),dict(results=[],error=None)
  def refresh(session,before):
   self.assertEqual(before,38);order.append('saved unlocks')
   session.profile['dailies']=[dict(id='daily_complete_galactic_war_battle_under_level_85',current=0,target=1,claimed=False,description='Finish a Galactic War battle')]
   return session.account()
  def war(session):
   if session.profile['dailies']:
    order.append('new daily');session.profile['dailies'][0].update(current=1,claimed=True)
   return session.account(),[]
  with ExitStack() as stack:
   fixture.DailyFirstTests().patches(stack,session,order)
   stack.enter_context(patch.object(smart.campaigns,'priority_run',side_effect=campaign))
   stack.enter_context(patch.object(smart.smart_daily_unlocks,'refresh',side_effect=refresh))
   stack.enter_context(patch.object(smart.activities,'run_galactic_war_daily',side_effect=war))
   profile,result=smart.run(session,dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,steps=['dailies','campaigns'],autoResources=False,crystalLimit=0),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertTrue(profile['dailies'][0]['claimed'])
  self.assertLess(order.index('campaign'),order.index('saved unlocks'));self.assertLess(order.index('saved unlocks'),order.index('new daily'))
  self.assertIn('Dailies unlocked by level progress',result['details'])
 def test_selected_gw_stays_full_after_new_daily_unlocks(self):
  session=fixture.Session();session.profile['level']=38;order=[];calls=[]
  def campaign(*args,**kwargs):
   session.profile['level']=40
   return session.account(),dict(results=[],error=None)
  def full_war(session,progress,**options):
   calls.append(options)
   return session.account(),dict(results=[],error=None)
  with ExitStack() as stack:
   fixture.DailyFirstTests().patches(stack,session,order)
   stack.enter_context(patch.object(smart.campaigns,'priority_run',side_effect=campaign))
   stack.enter_context(patch.object(smart.smart_daily_unlocks,'refresh',side_effect=lambda s,b:s.account()))
   stack.enter_context(patch.object(smart.war,'automatic',side_effect=full_war))
   attendance=stack.enter_context(patch.object(smart.activities,'run_galactic_war_daily'))
   profile,result=smart.run(session,dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,steps=['dailies','campaigns','galacticWar'],autoResources=False,crystalLimit=0),lambda _:None)
  self.assertIsNone(result['error'],result)
  self.assertGreaterEqual(len(calls),2)
  self.assertTrue(all(c.get('include_daily') and not c.get('daily_only') for c in calls))
  attendance.assert_not_called()
 def test_saved_unlock_checkpoint_is_account_bound_once_per_new_level(self):
  session=NativeFixture();session.level=38
  with ExitStack() as stack:
   stack.enter_context(patch.object(account_updates,'publish'))
   stack.enter_context(patch.object(account_updates,'publish_projection'))
   stack.enter_context(patch.object(account_updates,'operation_scope',return_value='daily-unlocks'))
   account_updates.install(NativeFixture)
   local=smart_snapshot.LocalSnapshot(session,end_only=True);local.observe(session.account())
   session._smart_snapshot=local;session.level=40;local.profile['level']=40
   marker=('wrong-account',38,40);session._daily_unlock_check=marker
   with self.assertRaises(ValueError):local.reconcile(daily_unlocks=marker)
   profile=smart_daily_unlocks.refresh(session,38)
   self.assertEqual(profile['level'],40);self.assertEqual(local.stats['dailyUnlockSnapshots'],1)
   with self.assertRaises(ValueError):smart_daily_unlocks.refresh(session,38)
   self.assertIsNone(session._daily_unlock_check)
   session._smart_snapshot=None

if __name__=='__main__':unittest.main()
