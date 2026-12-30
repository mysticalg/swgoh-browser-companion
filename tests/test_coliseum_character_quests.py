"""Native-shaped Coliseum criteria and final-account verification, offline only."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'helper')]
from test_character_quest_battles import QuestServer,KEYS,NOW
import coliseum,coliseum_roster,coliseum_journal,account_updates,character_quest_battles as routes
from protocol import decode,field,first,text

class ColiseumQuestServer(QuestServer):
 def __init__(self):
  super().__init__();self.entered=0;self.participated=False;self.cap=None;self.finish=None;self.lost=False;self.missing=False
  self.boss_status='ERA:COLISEUM:NORMAL_DIFF:TERENTATEK'
 def initial(self):
  initial=super().initial();initial[84][0]+=field(5,35)
  if self.participated:initial[84][0]+=field(2,field(1,field(1,self.boss_status)+field(2,0)+field(6,1)))
  initial[86]=[int(self.participated)]
  if self.entered and self.cap:initial[33].append(field(1,self.cap)+field(2,self.entered)+field(5,0))
  if self.missing and self.entered:initial[21]=[]
  return initial
 def rpc(self,service,method,payload=b''):
  if method=='BattleStart':
   self.calls.append(method);self._last_rpc_updates=[];request=decode(payload)
   self.starts.append(request);self.entered+=1
   self.cap='COLISEUM_TERENTATEK_TIER_1_BATTLE_CAP'
   self.assertion=first(request,7)==11
   return {1:[field(1,42)+field(10,1)+field(4,field(3,'COLISEUM_ENCOUNTER_1'))]}
  if method=='BattleFinish':
   self.calls.append(method);self._last_rpc_updates=[];self.finish=decode(payload)
   if self.lost:raise TimeoutError('lost result')
   self.participated=True
   counts={text(decode(raw),1):first(decode(raw),2) for raw in decode(first(self.finish,10,b'')).get(5,[])}
   if self.advance and counts.get('basicability_generalmerrick',0):self.saved=min(5,self.saved+counts['basicability_generalmerrick'])
   return {26:[field(1,self.boss_status)+field(2,0)+field(6,1)]}
  return super().rpc(service,method,payload)

class ColiseumCharacterQuests(unittest.TestCase):
 def setUp(self):
  self.patches=[patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),
                patch.object(account_updates,'operation_scope',return_value='coliseum-character-fixture'),
                patch.object(coliseum.coliseum_scores,'lookup',return_value=dict(verified=True,score=1,rank=10)),
                patch.object(coliseum_journal,'for_session',side_effect=self.journal)]
  self.journals={}
  for p in self.patches:p.start();self.addCleanup(p.stop)
  account_updates.install(ColiseumQuestServer)
 def journal(self,session):return self.journals.setdefault(id(session),coliseum_journal.Journal())
 def run_entry(self,session):return coliseum.run(session,dict(properCombat=False,maxBattles=1),lambda _:None)
 def test_owned_era_ability_criteria_are_verified_only_in_final_account(self):
  session=ColiseumQuestServer();_,report=self.run_entry(session)
  self.assertIsNone(report['error'],report);self.assertTrue(session.assertion)
  self.assertEqual(session.saved,5);self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(first(session.finish,3),2);self.assertEqual(first(decode(session.finish[12][0]),2),1)
  quest=next(r for r in report['results'] if r.get('questId')==KEYS[75])
  self.assertEqual((quest['status'],quest['before'],quest['current']),('progress verified',0,5))
  self.assertFalse(quest['pendingFinalSnapshot']);self.assertTrue(report['characterQuestProgressVerified'])
 def test_an_existing_score_does_not_hide_pending_character_counters(self):
  session=ColiseumQuestServer();session.participated=True
  _,report=self.run_entry(session)
  self.assertIsNone(report['error'],report);self.assertEqual(session.saved,5);self.assertEqual(session.entered,1)
 def test_a_positive_score_does_not_masquerade_as_character_progress_or_allow_retries(self):
  session=ColiseumQuestServer();session.advance=False
  _,report=self.run_entry(session)
  self.assertTrue(report['scoreEntryVerified']);self.assertFalse(report['characterQuestProgressVerified'])
  quest=next(r for r in report['results'] if r.get('questId')==KEYS[75]);self.assertEqual(quest['status'],'no quest progress')
  _,again=self.run_entry(session);self.assertEqual(session.entered,1)
  self.assertEqual(again['results'][0]['status'],'blocked')
 def test_lost_finish_or_missing_final_counter_remains_quarantined(self):
  for mode in ('lost','missing'):
   session=ColiseumQuestServer();setattr(session,mode,True)
   _,report=self.run_entry(session);self.assertTrue(report['error'],report)
   _,again=self.run_entry(session);self.assertEqual(session.entered,1)
   self.assertTrue(any(row['state'] in ('uncertain','submitted') for row in self.journal(session).memory.values()))
 def test_pure_loaned_actor_and_unmapped_wins_do_not_add_criteria(self):
  session=ColiseumQuestServer();profile=session.account();plan=coliseum_roster.plan(session._initial,NOW)
  self.assertIsNotNone(plan)
  self.assertIsNone(coliseum_roster.plan(session._initial,NOW,required_bases=('ANAKINKNIGHT',)))
  cells=decode(plan['squad']);replacement=[]
  for raw in cells[1]:
   cell=decode(raw)
   replacement.append(field(1,'GENERALMERRICK:LOANED')+field(2,'GENERALMERRICK:LOANED')+field(3,first(cell,3))+field(12,first(cell,12)) if text(cell,1)=='owned-GENERALMERRICK' else raw)
  loaned=dict(plan,squad=b''.join(field(1,c) for c in replacement)+field(4,first(cells,4)))
  self.assertEqual(routes.coliseum_criteria(session._initial,profile,loaned),([],b''))
  session.gate=70;session._account_read_cache=None;session._account_enriched_cache=None
  profile=session.account();self.assertEqual(routes.coliseum_criteria(session._initial,profile,plan),([],b''))
 def test_selected_quest_uses_coliseum_when_marquee_is_closed(self):
  import questcombat
  session=ColiseumQuestServer();session.closed=True
  _,report=questcombat.run(session,dict(questId=KEYS[75],maxBattles=1,crystalLimit=0),lambda _:None,enrich_result=False)
  self.assertIsNone(report['error'],report);self.assertEqual(session.saved,5);self.assertEqual(session.entered,1)
  self.assertEqual({r['questId'] for r in report['results'] if r.get('questId')},{KEYS[75]})

if __name__=='__main__':unittest.main()
