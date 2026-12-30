"""Every selected alt gets events; late eligibility gets one guarded recheck."""
import copy,unittest
from contextlib import ExitStack
from unittest.mock import patch
import test_smart_daily_first as fixture
import smart,event_first_clears as clears
from protocol import field
from test_event_first_clears import Account,SQUAD
import events

class StandardSoloEvents(unittest.TestCase):
 def execute(self,*,enabled=None,late=False,uncertain=False):
  s=fixture.Session();order=[]
  payload=dict(steps=['datacrons'] if late else [],galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,autoUpgrades=False,autoResources=False,crystalLimit=0)
  if enabled is not None:payload['eventsRoutine']=enabled
  def event_pass(session,**options):
   order.append('events');return session.account(),dict(results=[],eventSummary=dict(simulated=0,needsClear=0,capped=0,locked=0,attempted=0)),{}
  def upgrade(session,payload,observe):
   order.append('later upgrade');session._initial[5]=[field(1,field(1,'new-unit'))]
   return session.account(),dict(results=[],error=None)
  def first_clear(session,observe):
   order.append('first clear');return session.account(),dict(results=[],battlesStarted=0,error='Unconfirmed battle; no retry sent' if uncertain else None,reconciliationNeeded=uncertain)
  with ExitStack() as stack:
   fixture.DailyFirstTests().patches(stack,s,order)
   stack.enter_context(patch.object(events,'run_events',side_effect=event_pass))
   stack.enter_context(patch.object(clears,'pending',side_effect=lambda session:bool(session._initial.get(5))))
   stack.enter_context(patch.object(clears,'run',side_effect=first_clear))
   stack.enter_context(patch.object(smart.datacrons,'run',side_effect=upgrade))
   _,result=smart.run(s,payload,lambda _:None)
  return result,order
 def test_old_excluded_setting_still_runs_events_for_each_alt(self):
  for _ in range(11):
   r,order=self.execute();self.assertIsNone(r['error'],r)
   self.assertTrue(r['eventsRoutine']);self.assertEqual(order.count('events'),1)
   self.assertNotIn('first clear',order)
 def test_internal_optout_keeps_the_explicit_maintenance_scope(self):
  r,order=self.execute(enabled=False)
  self.assertFalse(r['eventsRoutine']);self.assertNotIn('events',order)
 def test_late_roster_progress_rechecks_events_after_the_upgrade(self):
  r,order=self.execute(late=True)
  self.assertIsNone(r['error'],r)
  self.assertLess(order.index('events'),order.index('later upgrade'))
  self.assertLess(order.index('later upgrade'),order.index('first clear'))
  self.assertEqual(order.count('first clear'),1)
 def test_uncertain_late_clear_is_reported_without_replay(self):
  r,order=self.execute(late=True,uncertain=True)
  self.assertTrue(r['error']);self.assertEqual(order.count('first clear'),1)
 def test_early_registry_hook_ignores_old_unchecked_events(self):
  s=Account()
  with patch.object(events,'event_squad',return_value=SQUAD),patch.object(clears,'profile_from_initial',return_value=s.profile):
   result=clears.before_action(s,dict(steps=[]),lambda _:None)
  self.assertEqual(result[1]['battlesStarted'],1)
  self.assertEqual(result[1]['results'][0]['serverProgressAfter'],7)
 def test_invalid_routine_and_steps_cannot_start_a_first_clear(self):
  for value in ('yes',1,None):
   s=Account()
   with self.assertRaises(ValueError):clears.before_action(s,dict(eventsRoutine=value),lambda _:None)
   self.assertFalse(s.calls)
  for steps in ('events',['unknown'],['events','events']):
   s=Account();self.assertIsNone(clears.before_action(s,dict(steps=steps),lambda _:None));self.assertFalse(s.calls)
 def test_claimed_prerequisite_changes_the_event_frontier(self):
  before={21:[field(1,'native-prerequisite')+field(4,0)]}
  after={21:[field(1,'native-prerequisite')+field(4,1)]}
  self.assertNotEqual(clears._roster_signature(before),clears._roster_signature(after))

if __name__=='__main__':unittest.main()
