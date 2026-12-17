import sys,unittest,copy
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,first,text,field,RpcError
import war,events,activities
from job_control import begin,scope,cancel,JobCancelled

ID='test.WAR';N0=ID+':0';N1=ID+':1';N2=ID+':2';NOW=1796400000
DEFINITION={'brackets':[{'min':0,'max':0,'nodes':{N0:1,N1:2,N2:1}}]}
def initial():
 unit=lambda id,base,level:field(1,id)+field(2,base+':ONE_STAR')+field(9,level)+field(8,1)+field(19,1)
 inventory=field(1,unit('alive','TEST_A',40))+field(1,unit('dead','TEST_B',85))+field(1,unit('ship','TEST_SHIP',85))
 states=field(3,field(1,'alive')+field(5,'70')+field(9,'25')+field(8,700)+field(11,1000))+field(3,field(1,'dead')+field(5,'0'))
 nodes=field(2,field(1,N0)+field(3,3))+field(2,field(1,N1)+field(3,2))+field(2,field(1,N2)+field(3,2))
 return {5:[inventory],35:[field(1,ID)+field(5,40)+states+nodes]}
def status(*nodes,unit=None,id=ID):
 return field(1,id)+b''.join(field(3,field(1,n)+field(2,s)) for n,s in nodes)+(field(2,unit) if unit else b'')
class Session:
 def __init__(self,receipt=True,advance=True):self._initial=initial();self.calls=[];self.reads=0;self.receipt=receipt;self.advance=advance;self.states={N0:3,N1:2,N2:2}
 def account(self):
  self.reads+=1;old=decode(self._initial[35][0]);old[2]=[field(1,n)+field(3,s) for n,s in self.states.items()]
  self._initial[35]=[b''.join(field(k,v) for k,vs in old.items() for v in vs)]
  return {'serverTime':NOW,'dailies':[dict(id='complete_galactic_war',current=1,target=1,claimed=False)]}
 def rpc(self,service,method,payload):
  self.calls.append((method,decode(payload)))
  if method=='BattleStart':self.node=text(decode(payload),6);return {1:[field(1,'battle')+field(10,1)]}
  if method=='BattleFinish':
   if self.advance:
    self.states[self.node]=5
    if self.node==N0:self.states[N1]=4
   receipt=status(*self.states.items())
   return {17:[receipt]} if self.receipt else {}
  if method=='ClaimWarChest':
   self.states[N1]=5;self.states[N2]=3
   return {4:[status((N1,5),(N2,3))],2:[field(1,field(1,field(1,1)+field(2,100)))]}
  raise AssertionError(method)
class WarBattlesTest(unittest.TestCase):
 def setUp(self):
  self.wars=patch.dict(war.WARS,{ID:DEFINITION});self.wars.start()
  self.units=patch.dict(events.UNITS,{'TEST_A':{'type':1},'TEST_B':{'type':1},'TEST_SHIP':{'type':2}});self.units.start()
 def tearDown(self):self.units.stop();self.wars.stop()
 def test_native_war_packet_survivors_and_wounded_state(self):
  session=Session();_,result=war.run(session,{'warId':ID,'maxBattles':1},lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['battles'],1);self.assertEqual(session.reads,2)
  start=session.calls[0][1];self.assertEqual(text(start,6),N0);self.assertEqual(first(start,7),3);self.assertNotIn(1,start)
  squad=decode(first(start,4));self.assertEqual(first(squad,4),8);self.assertEqual(len(squad[1]),1)
  self.assertEqual(text(decode(squad[1][0]),1),'alive')
  state=decode(first(session.calls[1][1],2));survivor=decode(first(state,6))
  self.assertEqual(text(survivor,5),'70');self.assertEqual(text(survivor,9),'25');self.assertEqual(first(survivor,8),700)
  self.assertEqual([m for m,_ in session.calls],['BattleStart','BattleFinish','ClaimWarChest'])
  self.assertEqual(result['rewards'][0]['quantity'],100)
 def test_two_battles_use_receipts_and_only_one_final_snapshot(self):
  session=Session();_,result=war.run(session,{'warId':ID,'maxBattles':2},lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['battles'],2);self.assertEqual(session.reads,2)
  self.assertEqual([text(p,6) for m,p in session.calls if m=='BattleStart'],[N0,N2])
 def test_missing_receipt_falls_back_to_saved_progress(self):
  session=Session(receipt=False);_,result=war.run(session,{'warId':ID,'maxBattles':1},lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(session.reads,3)
 def test_stalled_node_stops_without_repeating(self):
  session=Session(advance=False);_,result=war.run(session,{'warId':ID},lambda _:None)
  self.assertIn('did not advance',result['error']);self.assertEqual(result['battles'],1)
  self.assertEqual(len([m for m,_ in session.calls if m=='BattleStart']),1)
 def test_foreign_and_regressive_receipts_are_rejected(self):
  ctx=war.battle_context(initial(),ID)
  self.assertIsNone(war.apply_war_receipt(ctx,status((N0,5),id='foreign')))
  ctx=war.apply_war_receipt(ctx,status((N0,5)))
  self.assertIsNone(war.apply_war_receipt(ctx,status((N0,3))))
 def test_receipt_roster_updates_prevent_reusing_newly_dead_units(self):
  ctx=war.battle_context(initial(),ID);ctx=war.apply_war_receipt(ctx,status((N0,5),unit=field(1,'alive')+field(5,'0')))
  self.assertIsNone(war.war_squad(initial(),ctx))
 def test_bounds_and_unknown_fields_cannot_issue_a_request(self):
  for payload in ({'warId':ID,'maxBattles':True},{'warId':ID,'maxBattles':13},{'warId':ID,'maxBattles':0},{'warId':ID,'node':'other'},{'warId':'other'}):
   session=Session()
   with self.assertRaises(ValueError):war.run(session,payload,lambda _:None)
   self.assertEqual(session.calls,[])
 def test_cancellation_is_not_swallowed_or_retried(self):
  session=Session();token=begin()
  with scope(token):
   cancel(token['id'])
   with self.assertRaises(JobCancelled):war.run(session,{'warId':ID},lambda _:None)
  self.assertEqual(session.calls,[])
 def test_daily_uses_non_sim_path_for_incomplete_war_even_after_daily_is_done(self):
  session=Session()
  with patch.object(war,'run',return_value=({'serverTime':NOW,'dailies':[]},{'results':[],'error':None})) as run:
   activities.run_galactic_war_daily(session)
  run.assert_called_once()
 def test_daily_native_sim_is_still_preferred(self):
  session=Session();session._initial[35][0]+=field(6,1)
  with patch.object(war,'execute',return_value=({'serverTime':NOW,'dailies':[]},{'results':[],'error':None})) as sim,patch.object(war,'run') as run:
   activities.run_galactic_war_daily(session)
  sim.assert_called_once();self.assertEqual(sim.call_args.args[-1],'sim');run.assert_not_called()
 def test_completed_daily_and_war_do_not_trigger_another_restart(self):
  session=Session();session.states={node:5 for node in session.states}
  with patch.object(war,'execute') as execute,patch.object(war,'run') as run:
   _,results=activities.run_galactic_war_daily(session)
  self.assertEqual(results,[]);execute.assert_not_called();run.assert_not_called()
if __name__=='__main__':unittest.main()
