import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import gac_quest_journal as ledger,grand_arena_quests as gac,grand_arena as ga,gac_unique_buff_providers as rare
import gac_buff_criteria as direct,gac_buff_counter_tags as tags
from protocol import decode,text,first
from test_grand_arena_quests import tournament

class CriteriaRoutes(unittest.TestCase):
 def test_native_tag_variant_distinguishes_special_without_percentage_retries(self):
  def row(tags):return dict(gacRequirement=dict(effect='featcounter_shield_buff',effectTags=tags),gacProvider=dict(criteriaRevision='native-full-effect-tags-v1'))
  ordinary=row(['featcounter_shield_buff','shield_buff','shield_buff_20pct'])
  self.assertEqual(gac.criteria_route(ordinary),gac.criteria_route(row(['featcounter_shield_buff','shield_buff','shield_buff_50pct'])))
  self.assertNotEqual(gac.criteria_route(ordinary),gac.criteria_route(row(['featcounter_shield_buff','special_shield_buff'])))
 def test_idle_reload_rebinds_retained_journal_without_resetting_attempts(self):
  import types,importlib
  old=ledger.Journal();identifier=old.begin('round',['used'],'target','run',1,{})
  old.update('round',identifier,'finished');session=types.SimpleNamespace(_gac_quest_journal=old)
  importlib.reload(ledger);current=ledger.for_session(session)
  self.assertIsNot(current,old);self.assertEqual(current.state('round'),old.state('round'))
  self.assertIsNotNone(ledger.blocked(current.state('round'),1,'new',{'quest':'new'}))
 def test_direct_friendly_primary_grant_uses_actual_native_tags(self):
  provider=next(p for p in tags.DATA['featcounter_shield_buff'] if p['unit']=='YOUNGCHEWBACCA')
  unit=dict(definition='YOUNGCHEWBACCA:SEVEN_STAR',skills={provider['skill']:2})
  import questcombat as qc
  proof=direct.proof(provider,unit,'featcounter_shield_buff',qc.DATA['units'][provider['unit']]['categories'])
  self.assertIsNotNone(proof);self.assertIn('shield_buff',proof['tags']);self.assertIn('featcounter_shield_buff',proof['tags'])
  self.assertIsNone(direct.proof(provider,dict(unit,skills={provider['skill']:True}),'featcounter_shield_buff',[]))
 def failed(self,route=None,state='no-progress'):
  journal=ledger.Journal();identifier=journal.begin('round',['old'],'target','old-run',1,route)
  journal.update('round',identifier,state,questState={'shield':dict(before=dict(current=0,claimed=False),after=dict(current=0,claimed=False))})
  return journal
 def test_old_failed_criteria_pause_only_matching_quest_and_route(self):
  j=self.failed();s=j.state('round')
  self.assertIsNotNone(ledger.blocked(s,1,'new-run',{'shield':'legacy-single-tag-v1'}))
  self.assertIsNone(ledger.blocked(s,1,'new-run',{'unique':'native-full-effect-tags-v1:special_buff'}))
  corrected={'shield':'native-full-effect-tags-v1:featcounter_shield_buff'}
  self.assertIsNone(ledger.blocked(s,1,'new-run',corrected))
  identifier=j.begin('round',['new'],'new-target','new-run',1,corrected)
  j.update('round',identifier,'no-progress',questState=s['attempts'][0]['questState'])
  self.assertIsNotNone(ledger.blocked(j.state('round'),1,'another-run',corrected))
  self.assertEqual(set(j.state('round')['used']),{'old','new'})
 def test_partial_success_still_pauses_unchanged_quest(self):
  j=self.failed({'shield':'corrected'},state='verified')
  self.assertIsNotNone(ledger.blocked(j.state('round'),1,'new',{'shield':'corrected'}))
 def test_uncertain_and_unknown_failures_block_every_route(self):
  for state in ('starting','started','finishing','finished','rejected'):
   self.assertIsNotNone(ledger.blocked(dict(attempts=[dict(state=state)]),1,'new',{'unique':'new'}))
  self.assertIsNotNone(ledger.blocked(dict(attempts=[dict(state='no-progress')]),1,'new',{'unique':'new'}))
 def test_unique_provider_exact_locked_skill_and_actual_tags(self):
  match=ga.overview(tournament(),'me',1000)[0]
  provider=rare.PROVIDERS[0]
  unit=dict(id='rare-owner',definition=provider['unit']+':SEVEN_STAR',skills={provider['skill']:2},level=85,gear=13)
  match['frozenRoster'].append(unit)
  row=dict(id='unique',description='Gain Unique buffs 20 times in Grand Arena',remaining=18,current=2,gacRequirement=gac.requirement('Gain Unique buffs 20 times in Grand Arena',set()))
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3')}}):plan,reason=gac.select_squad(match,[row])
  self.assertIsNone(reason);target=plan['targets'][0]
  self.assertEqual(target['gacProvider']['unit'],provider['unit'])
  tags={text(decode(raw),1) for raw in decode(gac.criteria(plan['targets'],plan['squad'],3)).get(3,[])}
  self.assertEqual(tags,set(rare.tags_for(provider,2)))
  self.assertTrue(all(first(decode(raw),2)==18 for raw in decode(gac.criteria(plan['targets'],plan['squad'],3)).get(3,[])))
  self.assertNotIn('featcounter_unique_buffs',tags)
  self.assertIn('native-full-effect-tags-v1:',gac.criteria_route(target))
  match['usedUnitIds'].append(unit['id'])
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3')}}):self.assertIsNone(gac.select_squad(match,[row])[0])

if __name__=='__main__':unittest.main()
