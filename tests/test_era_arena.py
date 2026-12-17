import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import era_arena
NOW=1700000000
def initial(used=1):
 return {33:[field(1,'ERAARENA')+field(2,used)+field(4,(NOW+1000)*1000)+field(5,1)],84:[field(1,'test')],87:[field(4,field(7,600)+field(8,10))]}
class EraArenaTests(unittest.TestCase):
 def test_article_an_and_completed_arena_quest_rows_are_tracked(self):
  rows=[dict(id='q',description='Win an Era Arena battle',current=0,target=1,claimed=False),dict(id='paid',description='Win an Era Arena battle',current=0,target=1,claimed=False,passGated=True)]
  with patch.object(era_arena.objectives,'overview',return_value=rows):found=era_arena._quest_rows({},1)
  self.assertEqual([r['id'] for r in found],['q'])
  changed=era_arena._quest_delta(found,[dict(found[0],current=1)])
  self.assertEqual(changed[0]['delta'],1)

 def test_native_cap_scope_and_expiry(self):
  status=era_arena.status(initial(4),NOW);self.assertEqual(status['remaining'],1);self.assertTrue(status['counterKnown'])
  self.assertEqual(era_arena.status(initial(5),NOW)['remaining'],0)
  self.assertEqual(era_arena.status(initial(5),NOW+1001)['remaining'],5)
 def test_invalid_maximum_never_touches_session(self):
  for maximum in [True,0,6,-1]:
   with self.assertRaises(ValueError):era_arena.run(None,dict(maxBattles=maximum),lambda _:None)
 def test_exhausted_attempts_and_short_cooldown_have_distinct_retry_times(self):
  for used,cooldown,fragment,retry in ((5,NOW+10,'daily server reset',NOW+1000),(1,NOW+10,'cooldown',NOW+10)):
   class Session:
    _initial=initial(used)
    def account(self):return dict(serverTime=NOW,currencies=[],roster=[])
    def rpc(self,*args):raise AssertionError('A blocked Arena must not request a battle or matchmaking')
   s=Session();s._initial[31]=[field(1,'ERAARENA')+field(2,cooldown*1000)]
   with patch.dict(era_arena.ERAS,{'test':dict(start=0,end=(NOW+1000)*1000)}):_,result=era_arena.run(s,{},lambda _:None)
   self.assertIn(fragment,result['results'][0]['reason']);self.assertEqual(result['results'][0]['retryAt'],retry)
 def run_fake(self,victory=True,consume=True):
  class Session:
   _initial=initial();calls=[]
   def account(self):return dict(serverTime=NOW,currencies=[],roster=[])
   def rpc(self,service,method,payload=b''):
    self.calls.append(method)
    if method=='EraArenaMatchmaking':
     self.reroll=first(decode(payload),1);return {1:[field(1,field(1,'opponent')+field(19,1))]}
    if method=='BattleStart':self.battleType=first(decode(payload),7);return {1:[field(1,123)+field(10,0)]}
    if method=='BattleFinish':self.criteria=first(decode(payload),10,b'');self._initial=initial(2 if consume else 1);return {27:[field(7,20)+field(8,10 if victory else 0)]}
    raise AssertionError(method)
  s=Session()
  with patch.dict(era_arena.ERAS,{'test':dict(start=0,end=(NOW+1000)*1000)}),patch.object(era_arena,'team',return_value=field(1,field(2,'MOROFF:SEVEN_STAR'))):
   _,r=era_arena.run(s,dict(maxBattles=5 if not consume or not victory else 1),lambda _:None)
  return s,r
 def test_native_battle_type_and_verified_victory(self):
  s,r=self.run_fake();self.assertEqual(s.battleType,12);self.assertEqual(s.reroll,0)
  self.assertEqual(s.calls,['EraArenaMatchmaking','BattleStart','BattleFinish']);self.assertEqual(r['results'][0]['status'],'victory verified')
 def test_era_arena_reconciles_quest_counter_after_native_win(self):
  before=[dict(id='era-quest',description='Win 2 Era Arena Battles',current=0,target=2,claimed=False)]
  after=[dict(id='era-quest',description='Win 2 Era Arena Battles',current=1,target=2,claimed=False)]
  with patch.object(era_arena,'_quest_rows',side_effect=[before,after]):
   _,r=self.run_fake()
  row=r['results'][0];self.assertEqual(row['questStatus'],'progress verified');self.assertEqual(row['questProgress'][0]['delta'],1)
 def test_character_criteria_require_squad_actor_and_deduplicate_overlapping_quests(self):
  import questcombat
  common=dict(kind='damage',base='MOROFF',requiredBases=['MOROFF'],category='selftag_moroff',current=0,target=200000,remaining=200000,reason='Requires an active-Era battle for Moroff')
  rows=[dict(common,id='a'),dict(common,id='b'),dict(common,id='absent',base='CASSIANANDOR',requiredBases=['CASSIANANDOR'])]
  squad=field(1,field(2,'MOROFF:SEVEN_STAR'))
  with patch.object(questcombat,'conditions',return_value=rows):
   criteria,selected=era_arena.combat_criteria({},dict(serverTime=NOW),squad)
  self.assertEqual([r['id'] for r in selected],['a','b'])
  damage=decode(criteria)[2]
  self.assertEqual(len(damage),1)
  self.assertEqual(first(decode(damage[0]),2),100000)
 def test_character_criteria_are_attached_to_arena_finish(self):
  import questcombat
  row=dict(id='moroff',kind='damage',base='MOROFF',requiredBases=['MOROFF'],category='selftag_moroff',current=0,target=150000,remaining=150000,reason='Requires an active-Era battle for Moroff')
  with patch.object(questcombat,'conditions',return_value=[row]):
   session,result=self.run_fake()
  self.assertEqual(first(decode(first(decode(session.criteria),2)),2),100000)
  self.assertEqual(result['results'][0]['characterQuestProgress'],[])
 def era_team_fixture(self,include_actor=False,loans_available=True):
  saved_bases=['MOROFF' if include_actor else 'OTHER','A','B','C','D']
  saved=b''.join(field(1,field(1,'id-'+b)+field(2,b+':SEVEN_STAR')) for b in saved_bases)+field(4,60)
  inventory=field(1,field(1,'moroff-owned')+field(2,'MOROFF:SEVEN_STAR')+field(8,7)+field(9,26))+field(2,saved)
  state={84:[field(1,'test')],5:[inventory]}
  era=dict(units=['MOROFF'],unitRelease={'MOROFF':0},loaned=[dict(id='LOAN'+str(i),expireTime='9999999999999' if loans_available else '1') for i in range(4)])
  quest=dict(id='moroff',kind='ability-use',base='MOROFF',requiredBases=['MOROFF'],remaining=5,reason='Requires an active-Era battle for Moroff')
  return state,era,quest,saved
 def test_team_replaces_saved_squad_when_owned_quest_actor_is_missing(self):
  import questcombat
  state,era,quest,saved=self.era_team_fixture()
  with patch.dict(era_arena.ERAS,{'test':era}),patch.object(questcombat,'conditions',return_value=[quest]):
   selected=era_arena.team(state,dict(roster=[dict(definition='MOROFF')]))
  cells=decode(selected)[1]
  self.assertEqual(len(cells),5)
  self.assertEqual(first(decode(cells[0]),1),b'moroff-owned')
  self.assertNotEqual(selected,saved)
 def test_team_preserves_saved_squad_already_containing_quest_actor(self):
  import questcombat
  state,era,quest,saved=self.era_team_fixture(include_actor=True)
  with patch.dict(era_arena.ERAS,{'test':era}),patch.object(questcombat,'conditions',return_value=[quest]):
   self.assertEqual(era_arena.team(state,dict(roster=[dict(definition='MOROFF')])),saved)
 def test_unavailable_quest_team_does_not_disable_existing_saved_squad(self):
  import questcombat
  state,era,quest,saved=self.era_team_fixture(loans_available=False)
  with patch.dict(era_arena.ERAS,{'test':era}),patch.object(questcombat,'conditions',return_value=[quest]):
   self.assertEqual(era_arena.team(state,dict(roster=[dict(definition='MOROFF')])),saved)
 def test_character_progress_includes_newly_ready_task(self):
  before=[dict(id='task',current=3,target=5)]
  quest=dict(id='parent',ready=True,tasks=[dict(id='task',current=5,target=5)])
  with patch.object(era_arena.objectives,'overview',return_value=[quest]):
   changes=era_arena.combat_progress({},dict(serverTime=NOW),before)
  self.assertEqual(changes[0]['delta'],2)
 def test_attempt_points_alone_do_not_verify_a_victory(self):
  s,r=self.run_fake(victory=False);self.assertTrue(r['error']);self.assertEqual(s.calls.count('BattleStart'),1)
 def test_no_repeat_without_fresh_attempt_consumption(self):
  s,r=self.run_fake(consume=False);self.assertEqual(s.calls.count('BattleStart'),1);self.assertEqual(r['results'][-1]['status'],'stopped')
if __name__=='__main__':unittest.main()
