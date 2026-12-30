import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import challenge_bootstrap as bootstrap
import activities
import events
from protocol import decode,field,first
from test_events import fixture,PARENT

KEY='EVENTS:CHALLENGES:CREDIT:4:DIFF02'


class Account:
 def __init__(self,*,lost=False,stars=True,counter=True):
  self._initial,self.event,self.profile=fixture(progress=3)
  self.profile.update(allyCode='123456789',dailies=[dict(id='daily_complete_challenge_battle',current=0,target=2,claimed=False)])
  self.profile['currencies'].append(dict(type=2,quantity=100))
  self.calls=[];self.lost=lost;self.stars=stars;self.counter=counter
  self.reads=0
 def account(self):self.reads+=1;return copy.deepcopy(self.profile)
 def rpc(self,service,method,payload=b''):
  self.calls.append((method,payload))
  if method=='GetEvents':return self.event
  if method=='BattleStart':return {1:[field(1,123)+field(10,0)+field(4,field(3,'1'))]}
  if method=='BattleFinish':
   if self.stars:self._initial[62]=[field(1,PARENT+field(5,'DIFF02'))+field(2,7)]
   if self.counter:self.profile['dailies'][0]['current']+=1
   if self.lost:raise OSError('reply lost')
   return {}
  raise AssertionError(method)


class ChallengeBootstrapTests(unittest.TestCase):
 def eligible(self):return patch.object(events,'event_squad',return_value=field(4,4)+field(1,field(1,'unit')))
 def test_free_first_clear_checks_stars_and_counter_and_enables_existing_sim(self):
  account=Account()
  with self.eligible():profile,report=bootstrap.run(account,{},lambda _:None)
  self.assertIsNone(report['error']);self.assertEqual(profile['dailies'][0]['current'],1)
  self.assertEqual(report['results'][0]['stars'],3)
  start=decode(next(p for method,p in account.calls if method=='BattleStart'))
  self.assertEqual(start[5],[b'event']);self.assertEqual(start[6],[b'instance'])
  self.assertEqual(first(decode(next(p for method,p in account.calls if method=='BattleFinish')),11),7)
  self.assertTrue(activities.challenge_options(account._initial,account.event,profile['serverTime']))
  self.assertFalse(account._challenge_first_clear)
 def test_unknown_entry_never_replays_and_native_saved_stars_can_settle_it(self):
  account=Account(lost=True,stars=False,counter=False)
  with self.eligible():
   _,report=bootstrap.run(account,{},lambda _:None)
   _,again=bootstrap.run(account,{},lambda _:None)
  self.assertIsNotNone(report['error']);self.assertIn('no repeat',again['error'])
  self.assertEqual(sum(m=='BattleStart' for m,_ in account.calls),1)
  account._initial[62]=[field(1,PARENT+field(5,'DIFF02'))+field(2,7)]
  _,recovered=bootstrap.run(account,{},lambda _:None)
  self.assertIsNone(recovered['error']);self.assertFalse(account._challenge_first_clear)
 def test_stars_alone_do_not_claim_daily_progress(self):
  account=Account(counter=False)
  with self.eligible():_,report=bootstrap.run(account,{},lambda _:None)
  self.assertIn('daily counter did not advance',report['error'])
 def test_unchanged_result_is_paused(self):
  account=Account(stars=False,counter=False)
  with self.eligible():
   _,report=bootstrap.run(account,{},lambda _:None)
   _,again=bootstrap.run(account,{},lambda _:None)
  self.assertIn('did not save',report['error']);self.assertIsNotNone(again['error'])
  self.assertEqual(sum(m=='BattleStart' for m,_ in account.calls),1)
 def test_costly_wrong_mode_and_ineligible_missions_do_not_enter(self):
  account=Account()
  for changes in (dict(cost=[{'minQuantity':1}]),dict(conditionalCost=[{}]),dict(campaign='SHIP_EVENTS'),dict(map='MARQUEE')):
   mission=dict(events.MISSIONS[KEY],**changes)
   with self.eligible(),patch.dict(events.MISSIONS,{KEY:mission}):
    _,report=bootstrap.run(account,{},lambda _:None)
   self.assertIsNone(report['error'])
  with patch.object(events,'event_squad',return_value=None):bootstrap.run(account,{},lambda _:None)
  self.assertFalse(any(m=='BattleStart' for m,_ in account.calls))
 def test_no_daily_or_already_cleared_never_enters(self):
  for complete in (False,True):
   account=Account()
   if complete:account.profile['dailies'][0]['current']=2
   else:account._initial[62]=[field(1,PARENT+field(5,'DIFF02'))+field(2,7)]
   bootstrap.run(account,{},lambda _:None)
   self.assertFalse(any(m=='BattleStart' for m,_ in account.calls))
 def test_only_daily_enabled_smart_jobs_are_admitted(self):
  account=Account()
  self.assertIsNone(bootstrap.before_action(account,dict(steps=['quests']),lambda _:None))
  self.assertFalse(account.calls)
 def test_existing_sim_access_does_not_add_full_account_reads(self):
  account=Account()
  account._initial[62]=[field(1,PARENT+field(5,'DIFF02'))+field(2,7)]
  with patch.object(bootstrap,'profile_from_initial',return_value=account.profile):
   self.assertIsNone(bootstrap.before_action(account,dict(steps=['dailies']),lambda _:None))
  self.assertEqual(account.reads,0)
 def test_success_reseeds_smart_with_the_verified_account(self):
  account=Account();account._smart_start_snapshot=(account.profile,copy.deepcopy(account._initial),0,{'snapshot':1})
  with self.eligible(),patch.object(bootstrap,'profile_from_initial',return_value=account.profile):
   value=bootstrap.before_action(account,dict(steps=['dailies']),lambda _:None)
  self.assertIsNone(value[1]['error'])
  seed=account._smart_start_snapshot
  self.assertEqual(seed[1],account._initial);self.assertEqual(seed[3],{'snapshot':1})
  self.assertEqual(seed[0]['dailies'][0]['current'],1)
 def test_unknown_attempt_survives_a_new_session_and_corrupt_history_is_preserved(self):
  with tempfile.TemporaryDirectory() as folder,patch.object(bootstrap,'native_session',return_value=True),patch('runtime_config.data_directory',return_value=Path(folder)),self.eligible():
   account=Account(lost=True,stars=False,counter=False);account.endpoint='native';account._initial[1]=[b'player']
   _,report=bootstrap.run(account,{},lambda _:None)
   self.assertIsNotNone(report['error'])
   later=Account();later.endpoint='native';later._initial[1]=[b'player']
   _,report=bootstrap.run(later,{},lambda _:None)
   self.assertIn('no repeat',report['error']);self.assertFalse(later.calls)
   path,=Path(folder).rglob('*.json');path.write_text('{broken',encoding='utf-8')
   _,report=bootstrap.run(later,{},lambda _:None)
   self.assertIsNotNone(report['error']);self.assertEqual(path.read_text(encoding='utf-8'),'{broken')


if __name__=='__main__':unittest.main()
