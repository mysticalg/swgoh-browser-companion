"""Native-shaped event availability and independent saved first-clear results."""
import copy,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import event_first_clears as clears
import events,journeys
import questcombat
from test_events import fixture,PARENT

KEY='EVENTS:CHALLENGES:CREDIT:4:DIFF02'
NEXT='EVENTS:CHALLENGES:CREDIT:4:DIFF03'
SQUAD=field(4,4)+field(1,field(1,'owned-unit'))

def identifier(key):
 campaign,map_id,node,difficulty,mission=key.split(':')
 return field(1,campaign)+field(2,map_id)+field(3,node)+field(4,int(difficulty))+field(5,mission)

class Account:
 def __init__(self):
  self._initial,self.native_events,self.profile=fixture(progress=3)
  self._initial[1]=[b'first-clear-fixture'];self.profile.update(allyCode='123456789',currencies=[dict(type=2,quantity=100),dict(type=15,quantity=100)])
  self.calls=[];self.reads=0;self.advance=True;self.lost=False;self.change_owner=False
  self.next=False;self.active=None;self.final_progress=7
 def account(self):self.reads+=1;return copy.deepcopy(self.profile)
 def rpc(self,service,method,payload=b''):
  self.calls.append((method,payload))
  if method=='GetEvents':return self.native_events
  if method=='BattleStart':
   self.active=first(decode(payload),1);return {1:[field(1,123)+field(10,0)+field(4,field(3,'1'))]}
  if method=='BattleFinish':
   if self.advance:
    self._initial[62]=[field(1,self.active)+field(2,self.final_progress)]
    if self.next and self.active==identifier(KEY):self._initial[62].append(field(1,identifier(NEXT))+field(2,3))
   if self.change_owner:self.profile['allyCode']='987654321'
   if self.lost:raise OSError('lost finish reply')
   return {}
  raise AssertionError(method)

class FirstClearTests(unittest.TestCase):
 def eligible(self):return patch.object(events,'event_squad',return_value=SQUAD)
 def test_saved_stars_unlock_the_next_tier_and_lower_sims_do_not_hide_it(self):
  account=Account();account.next=True
  with self.eligible():_,report=clears.run(account,lambda _:None)
  self.assertIsNone(report['error'],report);self.assertEqual(report['battlesStarted'],2)
  self.assertEqual([row['mission'] for row in report['results']],[KEY,NEXT])
  self.assertTrue(all(row['serverProgressAfter']==7 for row in report['results']))
  self.assertEqual(account.reads,3);self.assertFalse(account._event_first_clear)
 def test_a_completed_tier_in_another_event_does_not_hide_an_uncleared_tier(self):
  account=Account();other='EVENTS:CHALLENGES:XP:4:DIFF02'
  account._initial[62].append(field(1,identifier(other))+field(2,7))
  with self.eligible():_,report=clears.run(account,lambda _:None)
  self.assertEqual(report['battlesStarted'],1);self.assertEqual(report['results'][0]['mission'],KEY)
 def test_first_clear_refreshes_events_to_find_a_newly_unlocked_event(self):
  other='EVENTS:CHALLENGES:XP:4:DIFF02'
  parent=identifier(other)[:-len(field(5,'DIFF02'))]
  extra=field(1,'new-event')+field(12,2)+field(10,field(1,'new-instance')+field(2,1700000000000)+field(3,1700001000000)+field(7,parent))
  class UnlockingAccount(Account):
   def rpc(self,service,method,payload=b''):
    if method=='BattleFinish':
     self.advance=False;self._initial[62]=[field(1,identifier(KEY))+field(2,7),field(1,identifier(other))+field(2,7 if self.active==identifier(other) else 3)]
     self.native_events={1:self.native_events[1]+[extra]} if len(self.native_events[1])==1 else self.native_events
    return super().rpc(service,method,payload)
  account=UnlockingAccount()
  with self.eligible():_,report=clears.run(account,lambda _:None)
  self.assertIsNone(report['error'],report);self.assertEqual([row['mission'] for row in report['results']],[KEY,other])
  self.assertEqual(sum(method=='GetEvents' for method,_ in account.calls),3)
 def test_unsaved_result_is_paused_without_a_second_entry(self):
  account=Account();account.advance=False
  with self.eligible():
   _,report=clears.run(account,lambda _:None);_,again=clears.run(account,lambda _:None)
  self.assertIn('not saved',report['error']);self.assertIn('no repeat',again['error'])
  self.assertEqual(sum(method=='BattleStart' for method,_ in account.calls),1)
 def test_unknown_result_survives_new_sessions_and_saved_stars_reconcile_it(self):
  with tempfile.TemporaryDirectory() as folder,patch.object(clears,'native_session',return_value=True),patch('runtime_config.data_directory',return_value=Path(folder)),self.eligible():
   account=Account();account.endpoint='native';account.lost=True;account.advance=False
   _,report=clears.run(account,lambda _:None);self.assertTrue(report['error'])
   later=Account();later.endpoint='native'
   _,again=clears.run(later,lambda _:None);self.assertIn('no repeat',again['error']);self.assertFalse(later.calls)
   later._initial[62]=[field(1,identifier(KEY))+field(2,7)]
   _,settled=clears.run(later,lambda _:None);self.assertIsNone(settled['error'])
 def test_locked_costly_journey_missing_squad_and_duplicate_status_do_not_enter(self):
  for case in ('locked','cost','journey','squad','duplicate'):
   account=Account()
   with self.subTest(case=case),self.eligible():
    if case=='locked':account._initial[62]=[field(1,identifier(KEY))+field(2,2)]
    if case=='duplicate':account._initial[62]*=2
    with patch.dict(events.MISSIONS,{KEY:dict(events.MISSIONS[KEY],cost=[dict(type=8,id='PVE',minQuantity=6,maxQuantity=6)] if case=='cost' else [])}),patch.dict(journeys.TIERS,{KEY:{}} if case=='journey' else {}),patch.object(events,'event_squad',return_value=None if case=='squad' else SQUAD):
     _,report=clears.run(account,lambda _:None)
    self.assertEqual(report['battlesStarted'],0,report)
 def test_account_identity_change_keeps_the_uncertain_entry(self):
  account=Account();account.change_owner=True
  with self.eligible():_,report=clears.run(account,lambda _:None)
  self.assertIn('another saved account',report['error']);self.assertEqual(account._event_first_clear['state'],'pending')
 def test_smart_selection_and_seed_use_the_saved_frontier(self):
  account=Account();account._smart_start_snapshot=(account.profile,copy.deepcopy(account._initial),0,{'snapshots':1})
  self.assertIsNone(clears.before_action(account,dict(steps=['quests'],eventsRoutine=False),lambda _:None));self.assertFalse(account.calls)
  with self.eligible(),patch.object(clears,'profile_from_initial',return_value=account.profile):
   value=clears.before_action(account,dict(steps=['events']),lambda _:None)
  self.assertIsNone(value[1]['error']);self.assertEqual(account._smart_start_snapshot[1],account._initial)
  self.assertEqual(account._smart_start_snapshot[3],{'snapshots':1})
 def test_nonrepeatable_marquee_uses_saved_completion_without_inventing_stars(self):
  account=Account();key='EVENTS:MARQUEE:SHAAKTI_L60:4:TIER01';parent=identifier(key)[:-len(field(5,'TIER01'))]
  account._initial[62]=[field(1,identifier(key))+field(2,3)];account.final_progress=4
  account.native_events={1:[field(1,'MARQUEE_TEST')+field(12,2)+field(10,field(1,'instance')+field(2,1700000000000)+field(3,1700001000000)+field(7,parent))]}
  with self.eligible():_,report=clears.run(account,lambda _:None)
  self.assertIsNone(report['error'],report);self.assertEqual(report['battlesStarted'],1)
  self.assertEqual(report['results'][0]['serverProgressAfter'],4);self.assertIsNone(report['results'][0]['stars'])
 def test_fleet_challenge_keeps_native_fleet_squad_and_event_request(self):
  account=Account();key='SHIP_EVENTS:SHIP:SC01UPGRADE:4:DIFF01';parent=identifier(key)[:-len(field(5,'DIFF01'))]
  account._initial[62]=[field(1,identifier(key))+field(2,3)]
  account.native_events={1:[field(1,'fleet-event')+field(12,2)+field(10,field(1,'fleet-instance')+field(2,1700000000000)+field(3,1700001000000)+field(7,parent))]}
  with self.eligible():_,report=clears.run(account,lambda _:None)
  self.assertIsNone(report['error'],report);self.assertEqual(report['battlesStarted'],1)
  request=decode(next(payload for method,payload in account.calls if method=='BattleStart'))
  self.assertEqual(first(request,4),SQUAD);self.assertEqual(text(request,5),'fleet-event');self.assertEqual(text(request,6),'fleet-instance')
 def test_commander_training_accepts_the_native_nonstar_completion(self):
  account=Account();key='SHIP_EVENTS:PRELUDE:PR01ACKBAR_GND_A:4:TIER_01';parent=identifier(key)[:-len(field(5,'TIER_01'))]
  account._initial[62]=[field(1,identifier(key))+field(2,3)];account.final_progress=4
  account.native_events={1:[field(1,'shipevent_PRELUDE_ACKBAR')+field(12,2)+field(10,field(1,'instance')+field(2,1700000000000)+field(3,1700001000000)+field(7,parent))]}
  with self.eligible():_,report=clears.run(account,lambda _:None)
  self.assertIsNone(report['error'],report);self.assertEqual(report['battlesStarted'],1)
  self.assertIsNone(report['results'][0]['stars']);self.assertEqual(report['results'][0]['serverProgressAfter'],4)
 def test_smart_registry_runs_first_clears_before_the_main_selected_steps(self):
  import actions
  account=Account();account.server_time=account.profile['serverTime']
  def smart_handler(session,payload,progress):
   self.assertEqual(clears._rating(session._initial,KEY),7)
   return session.account(),dict(results=[],error=None)
  with self.eligible(),patch.object(clears,'profile_from_initial',return_value=account.profile),patch.dict(actions.ACTIONS,{'smart.run':dict(handler=smart_handler,label='Smart fixture')}):
   _,report=actions.execute('smart.run',account,dict(steps=['events']),lambda _:None)
  self.assertEqual(report['eventFirstClears']['battlesStarted'],1)
 def test_first_clear_also_verifies_a_compatible_faction_quest_counter(self):
  class FighterAccount(Account):
   def __init__(self):
    super().__init__();self._initial[21]=[field(1,'fighter')+field(2,0)+field(3,3)]
   def rpc(self,service,method,payload=b''):
    reply=super().rpc(service,method,payload)
    if method=='BattleStart':
     opponent=b''.join(field(1,field(1,'enemy'+str(i))+field(2,'native-trooper')) for i in range(3))
     reply[1]=[field(1,123)+field(10,0)+field(4,field(1,opponent)+field(3,'1'))+field(11,field(1,'native-trooper')+field(26,'STORMTROOPER')+field(34,'alignment_dark'))]
    if method=='BattleFinish':
     stats=decode(first(decode(payload),10,b''))
     kills={text(decode(raw),1):first(decode(raw),2) for raw in stats.get(7,[])}
     if kills.get('affiliation_rebelfighter')==3:self._initial[21]=[field(1,'fighter')+field(2,3)+field(3,3)]
    return reply
  account=FighterAccount();squad=field(4,4)+field(1,field(1,'merrick')+field(2,'GENERALMERRICK:ONE_STAR'))
  target=dict(id='fighter',kind='kills',category='affiliation_rebelfighter',description='Defeat 3 enemies with Rebel Fighters',target=3,current=0)
  with patch.object(events,'event_squad',return_value=squad),patch.object(questcombat,'conditions',return_value=[target]):
   _,report=clears.run(account,lambda _:None)
  self.assertIsNone(report['error'],report);proof=report['results'][0]['questProgress'][0]
  self.assertEqual((proof['before'],proof['current']),(0,3));self.assertEqual(proof['status'],'progress verified')
 def test_event_preview_explains_smart_first_clear_without_exposing_native_packets(self):
  row=dict(identifier=identifier(KEY),squad=SQUAD,costs=[],mode='win',event='event')
  shown=events.public_events([row])[0]
  self.assertIn('Smart Complete',shown['reason'])
  self.assertNotIn('identifier',shown);self.assertNotIn('squad',shown)

if __name__=='__main__':unittest.main()
