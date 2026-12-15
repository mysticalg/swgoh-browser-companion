import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text,RpcError
import grand_arena as ga,grand_arena_quests as gac,questcombat as qc
from test_grand_arena import status

DESCRIPTIONS={'han':'Win 10 battles on offense in Grand Arena with Han Solo in your squad','shield':'Gain Protection Up 10 times in Grand Arena'}
def rows(counts=None):
 counts=counts or {}
 return [dict(id=key,parentId=key,description=description,current=counts.get(key,0),target=10,remaining=10-counts.get(key,0),kind='manual-gac',base=None,requiredBases=[],available=False,reason='Handled by Grand Arena quest attacks') for key,description in DESCRIPTIONS.items() if counts.get(key,0)<10]

def tournament(phase=2,used=(),defended=(),roster=True):
 response=status(phase=phase);event=decode(response[4][0]);match=decode(event[2][0]);away=decode(match[3][0]);zone=decode(away[3][0]);enemy=decode(zone[3][0]);enemy[4]=[field(1,field(1,'enemy-unit')+field(2,'VADER:SEVEN_STAR'))]
 pack=lambda value:b''.join(field(k,v) for k,values in value.items() for v in values)
 zone[3]=[pack(enemy)];away[3]=[pack(zone)];match[3]=[pack(away)];event[2]=[pack(match)]
 units=b''.join(field(3,field(13,base+':SEVEN_STAR')+field(14,uid)+field(8,85)+field(9,13)+(field(11,field(1,'specialskill_PADMEAMIDALA01')+field(2,6)) if base=='PADMEAMIDALA' else b'')) for uid,base in [('han-id','HANSOLO'),('padme-id','PADMEAMIDALA'),('anakin-id','ANAKINKNIGHT')]) if roster else b''
 event[8]=[units+b''.join(field(2,field(1,uid)+field(2,'deployed')) for uid in used)]
 return {4:[pack(event)]}

class Session:
 def __init__(self,advance=True,phase=2,missing_roster=False,reject=None):self._initial={1:[b'me']};self.calls=[];self.counts={};self.advance=advance;self.phase=phase;self.missing_roster=missing_roster;self.reject=reject
 def account(self):
  self._initial[21]=[field(1,key)+field(2,self.counts.get(key,0))+field(3,10) for key in DESCRIPTIONS]
  return dict(serverTime=1000,roster=[dict(definition=base) for base in ('HANSOLO','PADMEAMIDALA','ANAKINKNIGHT')])
 def rpc(self,service,method,request=b''):
  self.calls.append((service,method,request))
  if method=='GetTerritoryMapStatuses':return tournament(self.phase,roster=not self.missing_roster)
  if method=='BattleStart':
   if self.reject:raise RpcError(self.reject)
   return {1:[field(1,123)+field(10,1)+field(4,field(1,field(1,field(1,'enemy-unit')+field(2,'VADER:SEVEN_STAR')))+field(3,'1'))]}
  if method=='BattleFinish':
   if self.advance:self.counts={'han':1,'shield':10}
   return {}
  raise AssertionError(method)

class GacQuestTests(unittest.TestCase):
 def setUp(self):
  self.stack=[]
  for item in [patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3',zones={'home':0})}}),patch.object(qc,'conditions',side_effect=lambda initial,profile:rows(self.session.counts))]:item.start();self.stack.append(item)
  self.addCleanup(lambda:[item.stop() for item in reversed(self.stack)])
 def run_quests(self,**options):self.session=Session(**options);return gac.run(self.session,self.session.account())
 def test_native_gac_transport_and_actual_saved_progress_are_required(self):
  profile,result=self.run_quests();self.assertEqual(result['battles'],1);self.assertIsNone(result['error'])
  verified=[r for r in result['results'] if r['status']=='progress verified'];self.assertEqual([(r['questId'],r['current']) for r in verified],[('han',1),('shield',10)])
  starts=[decode(payload) for _,method,payload in self.session.calls if method=='BattleStart'];self.assertEqual(len(starts),1);start=starts[0];self.assertEqual(text(start,11),'7');self.assertEqual(text(start,6),'event');self.assertEqual(first(start,7),9);self.assertEqual(text(start,8),'enemy-squad');self.assertNotIn(5,start)
  squad=decode(first(start,4));self.assertEqual(first(squad,4),55);self.assertIn('HANSOLO:SEVEN_STAR',[text(decode(c),2) for c in squad[1]])
  finish=next(decode(p) for _,m,p in self.session.calls if m=='BattleFinish');self.assertEqual(first(finish,3),1);self.assertNotIn(11,finish)
  criteria=decode(first(finish,10));self.assertEqual(first(criteria,10),3);effects={text(decode(raw),1):first(decode(raw),2) for raw in criteria.get(3,[])};self.assertEqual(effects['featcounter_shield_buff'],10);self.assertEqual(effects['shield_buff'],10)
  self.assertTrue(any(r['status']=='waiting' and r['questId']=='han' for r in result['results']))
 def test_closed_phase_or_missing_locked_roster_never_starts_a_battle(self):
  for options in [dict(phase=1),dict(missing_roster=True)]:
   _,result=self.run_quests(**options);self.assertEqual(result['battles'],0);self.assertFalse(any(m=='BattleStart' for _,m,_ in self.session.calls))
 def test_no_progress_and_rejection_never_repeat_a_target(self):
  _,result=self.run_quests(advance=False);self.assertEqual(result['battles'],1);self.assertTrue(all(r['status']=='no quest progress' for r in result['results']));self.assertEqual(len([m for _,m,_ in self.session.calls if m=='BattleStart']),1)
  _,result=self.run_quests(reject=9);self.assertIsNone(result['error']);self.assertEqual(result['results'][0]['status'],'server-declined');self.assertFalse(any(m=='BattleFinish' for _,m,_ in self.session.calls))
 def test_used_units_are_excluded_and_han_variants_do_not_substitute(self):
  match=ga.overview(tournament(used=['han-id']),'me',1000)[0];self.assertNotIn('HANSOLO',[u['base'] for u in gac.eligible_roster(match)])
  han=gac.requirement(DESCRIPTIONS['han'],{'STORMTROOPERHAN'});self.assertEqual(han['unitDefinition'],'HANSOLO');self.assertFalse(han['owned'])
 def test_code3_retains_entry_phase_and_stops_without_a_finish_or_quest_confirmation(self):
  _,result=self.run_quests(reject=3)
  self.assertEqual(result['battles'],0);self.assertIn('server error (code 3)',result['error']);self.assertIn('no finish',result['error'])
  row=result['results'][-1];self.assertEqual(row['requestPhase'],'BattleStart');self.assertEqual(row['responseCode'],3);self.assertFalse(row['battleEntryConfirmed']);self.assertEqual(row['status'],'unverified');self.assertIn('HANSOLO',row['unitBases']);self.assertEqual(set(row['questIds']),{'han','shield'})
  self.assertEqual(sum(method=='BattleStart' for _,method,_ in self.session.calls),1);self.assertFalse(any(method=='BattleFinish' for _,method,_ in self.session.calls));self.assertEqual(self.session.counts,{})
 def test_missing_named_hero_skips_even_the_tournament_status_request(self):
  self.session=Session();profile=self.session.account();profile['roster']=[dict(definition='STORMTROOPERHAN')]
  with patch.object(qc,'conditions',return_value=rows()[:1]):
   _,result=gac.run(self.session,profile)
  self.assertEqual(self.session.calls,[]);self.assertEqual(result['battles'],0);self.assertIn('Requires an unlocked Han Solo',result['results'][0]['reason'])
 def test_complete_quests_routes_gac_before_campaigns_and_obeys_total_battle_limit(self):
  self.session=Session();profile=self.session.account();entry=dict(results=[],battles=1,error=None)
  with patch.object(gac,'pending',return_value=rows()),patch.object(gac,'run',return_value=(profile,entry)) as run,patch.object(qc,'battle_plan',side_effect=AssertionError('Battle allowance already used by GAC')):
   _,result=qc.run(self.session,dict(maxBattles=1),lambda value:None)
  run.assert_called_once();self.assertIsNone(result['error'])
 def test_unconfirmed_gac_stops_before_any_campaign_spending(self):
  self.session=Session();profile=self.session.account();entry=dict(results=[],battles=1,error='Unconfirmed GAC finish')
  with patch.object(gac,'pending',return_value=rows()),patch.object(gac,'run',return_value=(profile,entry)),patch.object(qc,'battle_plan',side_effect=AssertionError('Unconfirmed GAC must stop')):
   _,result=qc.run(self.session,dict(maxBattles=20),lambda value:None)
  self.assertEqual(result['error'],'Unconfirmed GAC finish')
 def test_smart_gac_handler_prioritizes_quest_attacks_over_participation_retreat(self):
  self.session=Session();profile=self.session.account()
  with patch.object(gac,'pending',return_value=rows()),patch.object(gac,'run',return_value=(profile,dict(results=[],battles=1,error=None))) as run:
   _,result=ga.run(self.session,{},lambda value:None)
  run.assert_called_once();self.assertEqual(result['battles'],1);self.assertEqual(self.session.calls,[])

if __name__=='__main__':unittest.main()
