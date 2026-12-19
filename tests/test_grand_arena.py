import sys,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import grand_arena
from unittest.mock import patch

def status(phase=2,missing=0,home_player='me',joined=True,enemy_count=1):
 def zone(id,count,enemy=False):
  squad=field(1,'opponent')+field(2,'Opponent squad')+field(5,'enemy-squad')+field(6,1)
  return field(1,field(1,id)+field(2,2))+field(2,1)+field(4,count)+(field(3,squad) if enemy else b'')
 own=field(1,'me')+field(3,zone('home',1-missing));enemy=field(1,'opponent')+field(3,zone('away',enemy_count,True) if enemy_count else zone('away',0))
 home,away=(own,enemy) if home_player=='me' else (enemy,own)
 match=field(1,'map')+field(2,home)+field(3,away)+field(5,1)+field(6,2000)+field(8,7)+field(11,phase)
 return {4:[field(1,'event')+field(2,match)+field(3,7)+field(5,int(joined))]}

class GrandArenaTests(unittest.TestCase):
 def setUp(self):
  data=patch.dict(grand_arena.DATA,dict(maps={'map':dict(configId='5v5',zones={'home':0})}));data.start();self.addCleanup(data.stop)

 def test_saved_defenses_are_not_mistaken_for_empty_match_slots_during_setup(self):
  match=grand_arena.overview(status(phase=1,missing=1),'me',1000)[0]
  squad=field(1,field(1,'WAMPA')+field(2,2))
  for action,config,missing in ((1,'5v5',0),(4,'5v5',1),(1,'3v3',1)):
   initial={76:[field(1,config)+field(2,field(1,0)+field(2,squad+field(3,action))+field(3,1))]}
   result=grand_arena.assess_defenses(initial,match);self.assertTrue(result['known']);self.assertEqual(result['missing'],missing)
  match['mapId']='unknown'
  self.assertFalse(grand_arena.assess_defenses({},match)['known'])
 def test_native_phase_and_actual_participant_choose_own_defenses_and_enemy_squads(self):
  for home in ('me','opponent'):
   row=grand_arena.overview(status(missing=1,home_player=home),'me',1000)[0]
   self.assertTrue(row['active']);self.assertEqual(row['missingDefenses'],1);self.assertEqual(row['defenses'][0]['id'],'home');self.assertEqual(row['targets'][0]['remainingSquads'],['enemy-squad'])
  self.assertFalse(grand_arena.overview(status(),'me',2001)[0]['active'])
  self.assertFalse(grand_arena.overview(status(joined=False),'me',1000)[0]['active'])

 def test_complete_defense_is_preserved_and_native_loss_is_confirmed(self):
  for phase,missing in ((1,0),(1,1),(3,0)):
   class Session:
    _initial={1:[b'me']}
    calls=[]
    def account(self):return dict(serverTime=1000)
    def rpc(self,service,method,request):
     self.calls.append(method);assert (service,method)==('TerritoryRpc','GetTerritoryMapStatuses');assert first(decode(request),1)==10;return status(phase,missing)
   s=Session();s.calls=[];_,result=grand_arena.run(s,{},lambda _:None)
   self.assertEqual(s.calls,['GetTerritoryMapStatuses']);self.assertIsNone(result['error'])
   if phase in (1,2):self.assertEqual(result['results'][0]['status'],'blocked' if missing else 'complete')
   else:self.assertEqual(result['results'][0]['status'],'skipped')

  class BattleSession:
   _initial={1:[b'me']};calls=[];status_calls=0
   def account(self):return dict(serverTime=1000)
   def rpc(self,service,method,request):
    self.calls.append((service,method,request))
    if method=='GetTerritoryMapStatuses':
     self.status_calls+=1
     return status(enemy_count=1 if self.status_calls==1 else 0)
    if method=='GetPlayerArenaProfile':
     squad=field(1,field(1,'unit')+field(2,'UNIT')+field(3,0)+field(12,2))+field(4,1)
     return {5:[field(1,1)+field(3,squad)]}
    if method=='BattleStart':return {1:[field(1,'battle')+field(10,0)]}
    if method=='BattleFinish':return {}
    raise AssertionError(method)
  s=BattleSession();_,result=grand_arena.run(s,{},lambda _:None)
  self.assertIsNone(result['error'])
  methods=[method for _,method,_ in s.calls]
  self.assertEqual(methods,['GetTerritoryMapStatuses','GetPlayerArenaProfile','BattleStart','BattleFinish','GetTerritoryMapStatuses'])
  start=decode(s.calls[2][2]);self.assertEqual(first(start,7),9);self.assertEqual(text(start,8),'enemy-squad');self.assertEqual(text(start,9),'away');self.assertEqual(text(start,11),'7');self.assertEqual(text(start,6),'event')
  finish=decode(s.calls[3][2]);self.assertEqual(first(finish,3),3);self.assertEqual(first(finish,7),9)
  # A disappearing target without a changed native result is not proof.
  self.assertEqual(next(row for row in result['results'] if row['activity']=='Grand Arena attacks')['status'],'unverified');json.dumps(result)
  self.assertNotIn('squad',result['matches'][0]['targets'][0]['remainingSquadRows'][0])

 def test_no_defense_zone_data_does_not_claim_defenses_complete(self):
  response=status();event=decode(response[4][0]);match=decode(event[2][0]);match[2]=[field(1,'me')]
  rebuilt=b''.join(field(k,v) for k,values in match.items() for v in values)
  event[2]=[rebuilt];response={4:[b''.join(field(k,v) for k,values in event.items() for v in values)]}
  row=grand_arena.overview(response,'me',1000)[0];self.assertEqual(row['defenses'],[])

 def test_rejected_participation_is_not_counted_as_a_sent_or_confirmed_battle(self):
  from protocol import RpcError
  class Session:
   _initial={1:[b'me']}
   def account(self):return dict(serverTime=1000)
   def rpc(self,service,method,request):
    self.assert_method=method
    if method!='GetTerritoryMapStatuses':raise AssertionError(method)
    return status()
  with patch.object(grand_arena,'_arena_squad',return_value=b'squad'),patch.object(grand_arena,'_record_loss',side_effect=RpcError(9)):
   _,result=grand_arena.run(Session(),dict(maxLosses=1),lambda _:None)
  attacks=[r for r in result['results'] if r['activity']=='Grand Arena attacks']
  self.assertEqual(len(attacks),1);self.assertEqual(attacks[0]['status'],'blocked');self.assertEqual(attacks[0]['attempts'],0)

 def test_explicit_quest_queue_adapter_passes_exact_id_and_one_battle(self):
  import grand_arena_quests
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1000)
   def rpc(self,*args,**kwargs):raise AssertionError('Adapter must not enter participation or other native work')
  session=Session();profile=session.account();progress=lambda value:None
  receipt=dict(results=[dict(status='progress verified')],battles=1,error=None)
  with patch.object(grand_arena_quests,'pending',return_value=[{'id':'selected-quest'}]) as pending,patch.object(grand_arena_quests,'run',return_value=(profile,receipt)) as run,patch.object(grand_arena,'assess_defenses',side_effect=AssertionError('No defense path')):
   _,result=grand_arena.run(session,dict(questId='selected-quest',maxQuestBattles=1),progress)
  pending.assert_called_once_with(session,profile,'selected-quest')
  run.assert_called_once_with(session,profile,maximum=1,quest_id='selected-quest',progress=progress)
  self.assertEqual(result['battles'],1);self.assertFalse(result['running'])

 def test_explicit_quest_missing_or_unmapped_never_falls_back_to_loss(self):
  import grand_arena_quests
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1000)
   def rpc(self,*args,**kwargs):raise AssertionError('No native mutation or participation fallback')
  with patch.object(grand_arena_quests,'pending',return_value=[]) as pending,patch.object(grand_arena_quests,'run',side_effect=AssertionError('No quest run when absent')),patch.object(grand_arena,'_arena_squad',side_effect=AssertionError('No loss path')):
   _,result=grand_arena.run(Session(),dict(questId='missing-quest',maxQuestBattles=1),lambda _:None)
  self.assertEqual(result['battles'],0);self.assertEqual(result['results'][0]['questId'],'missing-quest');self.assertIn('no battle sent',result['results'][0]['reason'])

 def test_explicit_quest_options_reject_mixed_unbounded_and_invalid_input_before_reads(self):
  class Session:
   def account(self):raise AssertionError('Invalid options must fail before account reads')
  invalid=[dict(questId='q'),dict(maxQuestBattles=1),dict(questId='q',maxQuestBattles=1,maxLosses=0),dict(questId='q',maxQuestBattles=1,crystalLimit=0)]
  invalid += [dict(questId='q',maxQuestBattles=n) for n in (0,2,20,True,'1',None)]
  invalid += [dict(questId=q,maxQuestBattles=1) for q in ('','q'*301,None,7)]
  for payload in invalid:
   with self.subTest(payload=payload),self.assertRaises(ValueError):grand_arena.run(Session(),payload,lambda _:None)

 def test_read_inspection_rejects_mutation_options_before_account_reads(self):
  class Session:
   def account(self):raise AssertionError('Invalid options must fail before account reads')
  for payload in (dict(inspectOnly=False),dict(inspectOnly=1),dict(inspectOnly=True,maxQuestBattles=1),dict(inspectOnly=True,maxLosses=1),dict(inspectOnly=True,questId='')):
   with self.subTest(payload=payload),self.assertRaises(ValueError):grand_arena.run(Session(),payload,lambda _:None)

 def test_auto_setup_dispatches_only_explicit_flag(self):
  import gac_auto_setup
  class Session:
   def account(self):return {'serverTime':1000,'name':'Wonky'}
  receipt=dict(results=[],plans=[],running=False,error=None)
  with patch.object(gac_auto_setup,'run',return_value=(Session().account(),receipt)) as run, \
       patch.object(grand_arena,'finish_snapshot',side_effect=lambda session,profile: profile):
   profile,result=grand_arena.run(Session(),{'autoSetup':True},lambda _:None)
  run.assert_called_once()
  self.assertEqual(profile['name'],'Wonky');self.assertFalse(result['running'])

 def test_auto_setup_rejects_mixed_options_before_account_read(self):
  class Session:
   def account(self):raise AssertionError('Invalid auto-setup options must fail before account reads')
  for payload in ({'autoSetup':False},{'autoSetup':1},{'autoSetup':True,'maxLosses':1},{'autoSetup':True,'questId':'q'}):
   with self.subTest(payload=payload),self.assertRaises(ValueError):grand_arena.run(Session(),payload,lambda _:None)

if __name__=='__main__':unittest.main()
