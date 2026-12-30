"""Standard routines run independently of optional selections and never invent progress."""
import copy,unittest
from contextlib import ExitStack
from unittest.mock import patch
import test_smart_daily_first as fixture
import smart,questcombat,questera

BASE='GENERALMERRICK'
def quests():
 return [dict(id='merrick-kills',description='Defeat 5 enemies with Bodhi Rook',current=0,target=5,claimed=False,progressComplete=False,claimBlocked='Requires 275 shards',characterQuest=dict(base=BASE,blockId='merrick-block')),dict(id='other',description='Other quest',current=0,target=1,claimed=False,characterQuest=dict(base='OTHER',blockId='other-block'))]
class AlwaysColiseumMerrick(unittest.TestCase):
 def execute(self,*,daily=False,pending=False,enabled=True):
  session=fixture.Session();session.left=6;order=[];rows=quests();calls=[];claims=[]
  if daily:session.profile['dailies']=[dict(id='daily_coliseum_battle_85',current=0,target=1,claimed=False,description='Finish 1 Coliseum Battle')]
  def coliseum(s,payload,progress):
   calls.append(payload);order.append('coliseum')
   if pending:return s.account(),dict(results=[],error='An earlier battle awaits confirmation',reconciliationNeeded=True)
   count=min(s.left,payload['maxBattles']);s.left-=count
   if daily:s.profile['dailies'][0]['current']=1
   return s.account(),dict(results=[],battles=count,crystalsSpent=0,error=None,properCombat=True)
  def unlock(s,progress,**options):
   self.assertEqual(options['bases'],{'BODHIROOK'});self.assertEqual(options['credit_limit'],0)
   order.append('Merrick unlock');return s.account(),dict(results=[],unlocked=0,error=None)
  def era(s,payload,progress):
   self.assertEqual(payload,{'characterBase':BASE});order.append('Merrick Era');return s.account(),dict(results=[],error=None)
  def combat(s,payload,progress):
   self.assertEqual(payload['characterBase'],BASE);self.assertEqual(payload['maxBattles'],100)
   order.append('Merrick combat');rows[0].update(current=5,progressComplete=True)
   return s.account(),dict(results=[],error=None,crystalsSpent=0)
  def pickup(s,**options):
   if options.get('keys') is not None:claims.append(options['keys']);self.assertEqual(options['keys'],{'objective:merrick-kills','headline:merrick-block'})
   return s.account(),dict(results=[],error=None)
  payload=dict(steps=['dailies','manageMods'] if daily else ['manageMods'],galacticWarRoutine=False,autoUpgrades=False,autoResources=False,upgradeCreditLimit=0,prioritizeQuests=True,repeatQuestCombat=False,crystalLimit=0)
  if not enabled:payload.update(coliseumRoutine=False,merrickRoutine=False)
  with ExitStack() as stack:
   fixture.DailyFirstTests().patches(stack,session,order)
   stack.enter_context(patch.object(smart.objectives,'overview',side_effect=lambda *a,**k:copy.deepcopy(rows)))
   stack.enter_context(patch.object(smart.free_rewards,'claim_all_free',side_effect=pickup))
   stack.enter_context(patch.object(smart.coliseum,'run',side_effect=coliseum))
   attendance=stack.enter_context(patch.object(smart.coliseum,'daily'))
   stack.enter_context(patch.object(smart.objective_resources,'combat_unlock_targets',return_value={'BODHIROOK'}))
   stack.enter_context(patch.object(smart.unlocks,'unlock_available',side_effect=unlock))
   stack.enter_context(patch.object(smart.questera,'run',side_effect=era))
   stack.enter_context(patch.object(smart.questcombat,'run',side_effect=combat))
   stack.enter_context(patch.object(smart.era_overcharge,'has_work',return_value=False))
   _,result=smart.run(session,payload,lambda _:None)
  if enabled:attendance.assert_not_called()
  return session,result,order,calls,claims
 def test_old_exclusions_still_use_all_free_attempts_and_only_merrick_quests(self):
  s,r,order,calls,claims=self.execute()
  self.assertIsNone(r['error'],r);self.assertEqual(s.left,0)
  self.assertEqual(calls,[dict(maxBattles=15,autoUpgrades=True)])
  self.assertLess(order.index('Merrick Era'),order.index('coliseum'));self.assertLess(order.index('Merrick combat'),order.index('mods'))
  self.assertTrue(r['coliseumRoutine']);self.assertTrue(r['merrickRoutine'])
  self.assertEqual(r['merrick']['progressComplete'],1);self.assertEqual(r['merrick']['claimed'],0)
  self.assertEqual(r['merrick']['remaining'][0]['claimBlocked'],'Requires 275 shards');self.assertEqual(len(claims),1)
  self.assertNotIn('Quests and achievements',r['details'])
 def test_pending_daily_uses_proper_first_attempt_then_full_attempt_stage(self):
  s,r,_,calls,_=self.execute(daily=True)
  self.assertIsNone(r['error'],r);self.assertEqual(s.left,0)
  self.assertEqual([c['maxBattles'] for c in calls],[1,15]);self.assertTrue(all(c['autoUpgrades'] for c in calls))
 def test_ambiguous_coliseum_stops_without_retry_or_quest_battle(self):
  s,r,order,calls,_=self.execute(pending=True)
  self.assertTrue(r['error']);self.assertEqual(len(calls),1);self.assertEqual(s.left,6);self.assertNotIn('Merrick combat',order)
 def test_scoped_internal_calls_can_exclude_both_routines(self):
  s,r,order,calls,claims=self.execute(enabled=False)
  self.assertIsNone(r['error']);self.assertEqual(calls,[]);self.assertEqual(claims,[]);self.assertNotIn('Merrick combat',order)
 def test_invalid_flags_are_rejected(self):
  for field in ('coliseumRoutine','merrickRoutine'):
   with self.assertRaises(ValueError):smart.run(fixture.Session(),dict(steps=[],**{field:'yes'}),lambda _:None)

class CharacterFilters(unittest.TestCase):
 def test_era_filter_does_not_apply_another_characters_upgrades(self):
  session=fixture.Session();rows=[dict(id=b,base=b,activity=b) for b in ('MOROFF',BASE)]
  with patch.object(questera,'plans',return_value=rows),patch.object(questera,'quote',return_value=None) as quote:
   _,r=questera.run(session,dict(characterBase=BASE),lambda _:None)
  self.assertEqual(quote.call_count,1);self.assertEqual(quote.call_args.args[2]['base'],BASE);self.assertEqual(len(r['results']),1)
 def test_combat_filter_excludes_other_quests_and_grand_arena(self):
  session=fixture.Session();rows=[dict(id=b,description=b,kind='kills',base='BODHIROOK',requiredBases=['BODHIROOK'],current=0,target=5,remaining=5,available=False,reason='locked',shardRequirements=[],characterQuest=dict(base=b)) for b in (BASE,'OTHER')]
  with patch.object(questcombat,'conditions',return_value=rows),patch.object(questcombat.campaign_enemies,'catalogue',return_value={}),patch('grand_arena_quests.pending') as gac:
   _,r=questcombat.run(session,dict(characterBase=BASE),lambda _:None)
  gac.assert_not_called();self.assertEqual([r['id'] for r in r['conditions']],[BASE]);self.assertEqual([r['questId'] for r in r['results']],[BASE])
if __name__=='__main__':unittest.main()
