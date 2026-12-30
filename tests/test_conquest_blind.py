"""Blind targets, owned rank preparation and saved-counter replay contracts."""
import copy,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import conquest,conquest_blind as blind,conquest_combat as combat,questskills
from protocol import field,decode,first,text
from smart_snapshot import encode

EVENT='CONQUEST_VOL26:blind-fixture';ROOT='CONQUEST:CONQUEST_VOL26:I_DIFF'
FEAT='CONQUEST_VOL26_SECTOR_BLIND_I_DIFF_S3';SKILL='specialskill_EIGHTHBROTHER01'
JEDI=('LUMINARAUNDULI','KITFISTO','BARRISSOFFEE','AHSOKATANO','PLOKOON')

def unit(base,tier=None):
 skills=field(16,field(1,SKILL)+field(2,tier)) if base=='EIGHTHBROTHER' and tier is not None else b''
 if base=='MARAJADE':skills=field(16,field(1,'uniqueskill_MARAJADE01')+field(2,4))
 return field(1,base+'-owned')+field(2,base+':SEVEN_STAR')+field(8,7)+field(9,1 if base=='EIGHTHBROTHER' else 85)+field(19,1 if base=='EIGHTHBROTHER' else 9)+skills

def challenge(current=0,claimed=False):return field(1,FEAT)+field(2,current)+field(3,7)+field(4,int(claimed))+field(6,EVENT)+field(7,ROOT+':S3')

def packet(bases):
 cells=b''.join(field(1,field(1,'enemy'+str(i))+field(2,b+':SEVEN_STAR')+field(3,i)) for i,b in enumerate(bases))
 return field(1,1)+field(4,field(1,cells))

def counts(raw):return {text(decode(v),1):first(decode(v),2) for v in decode(raw).get(3,[])}

class Session:
 def __init__(self,tier=None,energy=30):
  self.calls=[];self.credit=100000;self.materials={k:100 for k in ('ability_mat_A','ability_mat_B','ability_mat_C')};self.current=0;self.claimed=False
  self.units=[unit('MARAJADE'),unit('EIGHTHBROTHER',tier),unit('CASSIANANDOR'),unit('LUKESKYWALKER'),unit('BOBAFETT')]
  self._initial={71:[field(6,EVENT)+field(7,8)+field(8,'CONQUEST_VOL26')+b''.join(field(11,field(1,7)+field(2,n)+field(3,'S3')) for n in ('N2A','N19A'))]}
  self.profile=dict(level=85,serverTime=1800000000,allyCode='fixture',currencies=[],energy=[dict(type=7,current=energy)])
  self.previews={'N2A':('GRANDMOFFTARKIN','APPO','SCORCH','DISGUISEDCLONETROOPER','OPERATIVE'),'N19A':JEDI};self.update()
 def update(self):
  self._initial[5]=[b''.join(field(1,r) for r in self.units)+b''.join(field(5,field(1,k)+field(2,v)) for k,v in self.materials.items())]
  self._initial[21]=[challenge(self.current,self.claimed)];self.profile['currencies']=[dict(type=1,quantity=self.credit),dict(type=2,quantity=20)]
 def account(self):return self.profile
 def rpc(self,service,method,payload=b''):
  self.calls.append((method,decode(payload)));request=decode(payload)
  if method=='GetConquestDynamicPreview':
   self._conquest_previews=getattr(self,'_conquest_previews',{})
   root=text(request,1)
   for raw in request.get(2,[]):
    node=raw.decode();identity=root+':'+node
    self._conquest_previews[identity]=decode(field(1,identity)+b''.join(field(2,field(1,field(1,b)+field(2,2))) for b in self.previews.get(node,('STORMTROOPER',))))
  elif method=='CraftSkill':
   assert service=='UnitRpc' and text(request,1)=='EIGHTHBROTHER-owned' and text(request,2)==SKILL
   tier=first(request,3);recipe=questskills.DATA['recipes'][questskills.DATA['skills'][SKILL]['tier'][tier]['recipeId']]
   for debit in recipe['ingredients']:
    if debit['type']==3:self.credit-=debit['minQuantity']
    else:self.materials[debit['id']]-=debit['minQuantity']
   self.units[1]=unit('EIGHTHBROTHER',tier);self.update()
  elif method=='ClaimChallenge':self.claimed=True;self.update()
  elif method=='ClaimImmediateReward':self._initial[71][0]+=field(18,first(request,2))
  else:raise AssertionError('Unexpected RPC '+method)
  return {}

class BlindTests(unittest.TestCase):
 def quote(self,s):
  q=conquest.overview(s._initial);blind.refresh(s,s.profile,q);return q
 def test_cassian_copy_is_not_an_unconditional_blind_provider(self):
  s=Session();providers=combat.providers(s._initial,combat.condition(dict(description='Attempt to inflict Blind 7 times')))
  self.assertEqual([p['unit'] for p in providers],['MARAJADE'])
 def test_eighth_brother_blind_unlocks_at_displayed_rank_four(self):
  for tier,expected in ((None,False),(0,False),(1,False),(2,True)):
   s=Session(tier);providers=combat.providers(s._initial,combat.condition(dict(description='Attempt to inflict Blind 7 times')))
   self.assertEqual(any(p['unit']=='EIGHTHBROTHER' for p in providers),expected)
 def test_mara_jade_requires_an_actual_enemy_jedi_knight_luke(self):
  s=Session();q=self.quote(s);strategy=conquest.conquest_feats.condition(q['feats'][0]);p=combat.providers(s._initial,strategy)[0]
  self.assertFalse(blind.matches(p,[dict(base=b,categories=combat.UNITS[b]['categories']) for b in JEDI]))
  victims=[dict(base='JEDIKNIGHTLUKE',categories=combat.UNITS['JEDIKNIGHTLUKE']['categories'])]
  self.assertTrue(blind.matches(p,victims));self.assertEqual(len(list(combat.rule_options(s._initial,strategy,victims=victims))),1)
 def test_planner_uses_matching_jedi_preview_instead_of_first_cleared_node(self):
  s=Session(2);q=self.quote(s);p=conquest.feat_plan(s,s.profile,q)[0]
  self.assertTrue(p['available']);self.assertEqual(p['node']['node'],'N19A')
  s=Session();q=self.quote(s);p=conquest.feat_plan(s,s.profile,q)[0]
  self.assertFalse(p['available']);self.assertIn('Blind ability preparation',p['reason'])
 def test_mara_does_not_shadow_eighth_brother_and_actual_entered_targets_bound_count(self):
  s=Session(2);q=self.quote(s);row=conquest.feat_plan(s,s.profile,q)[0]['node'];team,selected=conquest.feat_team(s,s.profile,q,row)
  raw,proof=combat.criteria(s._initial,team,selected,row,packet(JEDI[:2]+('STORMTROOPER',)))
  self.assertEqual(counts(raw)[blind.TAG],2);self.assertEqual(proof[0]['unit'],'EIGHTHBROTHER');self.assertEqual(proof[0]['abilityCatalogueTier'],3)
  raw,_=combat.criteria(s._initial,team,selected,row,packet(('STORMTROOPER',)))
  self.assertEqual(counts(raw),{})
 def test_preview_reads_are_cached_and_event_difficulty_bound(self):
  s=Session(2);q=self.quote(s);n=len(s.calls);before=copy.deepcopy(s._initial)
  blind.refresh(s,s.profile,q);self.assertEqual(len(s.calls),n)
  blind.refresh(s,s.profile,dict(q,event='new-instance'));self.assertGreater(len(s.calls),n)
  self.assertEqual(s._initial,before);self.assertTrue(all(method=='GetConquestDynamicPreview' for method,_ in s.calls))
  s.previews['N19A']=('UNKNOWN_UNIT',);blind.refresh(s,s.profile,dict(q,difficulty=9))
  self.assertNotIn(ROOT.replace('I_DIFF','II_DIFF')+':S3:N19A',s._conquest_feat_enemies)
 def test_stale_or_missing_native_preview_never_admits_a_blind_plan(self):
  s=Session(2);q=self.quote(s);s._conquest_feat_enemies={};s._conquest_feat_enemy_context=None
  with patch.object(s,'rpc',return_value={}):blind.refresh(s,s.profile,q)
  self.assertFalse(conquest.feat_plan(s,s.profile,q)[0]['available'])
 def test_saved_preview_cannot_cross_an_event_instance_and_missing_reads_can_recover(self):
  s=Session(2);q=self.quote(s);node=conquest.feat_plan(s,s.profile,q)[0]['node'];self.assertTrue(blind.preview(s,node))
  state=decode(s._initial[71][0]);state[6]=[b'CONQUEST_VOL26:new-instance'];s._initial[71]=[encode(state)]
  self.assertIsNone(blind.preview(s,node))
  s=Session(2);q=conquest.overview(s._initial)
  with patch.object(s,'rpc',return_value={}):blind.refresh(s,s.profile,q)
  self.assertFalse(conquest.feat_plan(s,s.profile,q)[0]['available'])
  s.profile['serverTime']+=900;blind.refresh(s,s.profile,q);self.assertTrue(conquest.feat_plan(s,s.profile,q)[0]['available'])
 def test_preparation_requires_owned_materials_matching_enemies_and_whole_credit_chain(self):
  s=Session();q=self.quote(s);before=copy.deepcopy(s._initial)
  p=blind.preparation_quote(s,s.profile,q,q['feats'][0],100000)
  self.assertEqual((p['base'],p['skillId'],p['beforeRank'],p['rank']),('EIGHTHBROTHER',SKILL,1,4));self.assertEqual([x['tier'] for x in p['steps']],[0,1,2]);self.assertEqual(p['credits'],7600)
  self.assertEqual(s._initial,before);self.assertIsNone(blind.preparation_quote(s,s.profile,q,q['feats'][0],p['credits']-1))
  s.materials={k:0 for k in s.materials};s.update();self.assertIsNone(blind.preparation_quote(s,s.profile,q,q['feats'][0],100000))
  s=Session();s.previews['N19A']=('STORMTROOPER',);q=self.quote(s);self.assertIsNone(blind.preparation_quote(s,s.profile,q,q['feats'][0],100000))
 def test_resource_shortfall_is_reported_without_spending_or_admitting_rank(self):
  s=Session();s.credit=58;s.update();q=self.quote(s);plan=conquest.feat_plan(s,s.profile,q)[0]
  self.assertFalse(plan['available']);self.assertIn('7,600 credits (58 available; 7,542 more needed)',plan['reason'])
  required=blind.preparation_quote(s,s.profile,q,q['feats'][0],58,requirements_only=True)
  self.assertFalse(required['affordable']);self.assertEqual(required['creditsShortfall'],7542);self.assertEqual(required['missingMaterials'],{})
  _,result=questskills.craft_quote(s,s.profile,required)
  self.assertIn('quote changed',result['error']);self.assertTrue(all(m=='GetConquestDynamicPreview' for m,_ in s.calls))
 def test_read_only_diagnostic_cannot_upgrade_claim_or_enter_a_battle(self):
  import runtime_config
  s=Session();before=copy.deepcopy(s._initial)
  with tempfile.TemporaryDirectory() as tmp,patch.object(runtime_config,'data_directory',return_value=Path(tmp)):
   _,result=conquest.execute(s,dict(diagnoseFeatId=FEAT),lambda _:None,'scan');audit=json.loads(Path(result['captureFile']).read_text())
  self.assertTrue(result['readOnly']);self.assertEqual(audit['preparation']['rank'],4);self.assertEqual(s._initial,before)
  self.assertTrue(all(m=='GetConquestDynamicPreview' for m,_ in s.calls))
 def test_focused_preparation_stops_at_energy_wait_without_other_battles(self):
  s=Session(energy=0)
  with patch('battles.enter_and_report_win') as battle:
   _,r=conquest.execute(s,dict(featId=FEAT,autoPrepareFeats=True,prepareCreditLimit=7600,maxBattles=1,crystalLimit=0),lambda _:None,'run')
  battle.assert_not_called();self.assertIsNone(r['error']);self.assertEqual(r['waitingFor'],'energy');self.assertEqual(r['creditsSpent'],7600);self.assertEqual(r['crystalsSpent'],0)
  self.assertEqual([first(p,3) for method,p in s.calls if method=='CraftSkill'],[0,1,2]);self.assertEqual(s.current,0)
 def test_no_auto_upgrade_or_insufficient_cap_does_not_spend_or_choose_unrelated_frontier(self):
  for options in (dict(autoPrepareFeats=False,prepareCreditLimit=7600),dict(autoPrepareFeats=True,prepareCreditLimit=7599)):
   s=Session()
   with patch('battles.enter_and_report_win') as battle:_,r=conquest.execute(s,dict(featId=FEAT,maxBattles=1,crystalLimit=0,**options),lambda _:None,'run')
   battle.assert_not_called();self.assertEqual(r['creditsSpent'],0);self.assertFalse(any(m=='CraftSkill' for m,_ in s.calls))
 def test_replay_continues_only_after_saved_progress_and_claims_earned_keycards(self):
  s=Session();battles=[]
  def win(session,start,battle_type,stars,criteria):
   node=text(decode(first(decode(start),1)),5);self.assertEqual(node,'N19A');self.assertEqual((battle_type,stars),(10,3))
   value=criteria(packet(JEDI));battles.append(counts(value)[blind.TAG]);s.current=min(7,s.current+battles[-1]);s.profile['energy'][0]['current']-=15;s.update();return s.profile,{}
  with patch('battles.enter_and_report_win',side_effect=win):
   _,r=conquest.execute(s,dict(featId=FEAT,autoPrepareFeats=True,prepareCreditLimit=7600,maxBattles=3,crystalLimit=0),lambda _:None,'run')
  self.assertEqual(battles,[5,5]);self.assertEqual(s.current,7);self.assertTrue(s.claimed);self.assertIsNone(r['error']);self.assertEqual(r['quote']['bonusKeycards'],10)
 def test_unchanged_saved_counter_still_pauses_after_one_attempt(self):
  s=Session(2);calls=[]
  def win(*args,criteria,**kwargs):calls.append(criteria(packet(JEDI)));return s.profile,{}
  with patch('battles.enter_and_report_win',side_effect=win):_,r=conquest.execute(s,dict(featId=FEAT,maxBattles=10,crystalLimit=0),lambda _:None,'run')
  self.assertEqual(len(calls),1);self.assertFalse(s.claimed);self.assertEqual(s.current,0);self.assertEqual(r['results'][0]['status'],'no feat progress')

if __name__=='__main__':unittest.main()
