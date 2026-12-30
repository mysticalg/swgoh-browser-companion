import copy
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from protocol import decode,field,first,text
from snapshot_native_fixture import NativeFixture,NOW
from test_war import snapshot,ID
from test_galactic_war_daily import initial as owned_initial,DAILY
import account_updates,actions,free_rewards,smart,smart_snapshot,war
import galactic_war_journal as journals


class ManualWar(NativeFixture):
 def __init__(self,credit=True):
  super().__init__();self.level=64;self.done=0;self.chests=0;self.wins=1;self.used=1
  self.credit=credit;self.omit=False;self.timeout=False;self.no_progress=False;self.final_damage=False
  self.entries=[];self.reads=0;self.quest=0
 def daily_row(self):return field(1,DAILY)+field(2,self.quest)+field(3,1)+field(4,int(self.claimed))
 def war(self):
  result=decode(snapshot(sim=False,cap_used=self.used,expiry=NOW+3600)[35][0]);result[7]=[self.wins]
  nodes=[]
  for index,raw in enumerate(result[2]):
   node=decode(raw);number=index//2
   if index%2:state=5 if number<self.chests else 4 if number<self.done else 2
   else:state=5 if number<self.done else 3 if number==self.done and self.chests==self.done else 2
   node[3]=[state];nodes.append(smart_snapshot.encode(node))
  result[2]=nodes;result[3]=decode(owned_initial()[35][0])[3]
  if self.final_damage and self.reads>=2:result[3]=[]
  return result
 def initial(self):
  result=super().initial();own=owned_initial()
  result[5]=[result[5][0]+own[5][0]];result[35]=[smart_snapshot.encode(self.war())]
  result[33]+=snapshot(sim=False,cap_used=self.used,expiry=NOW+3600)[33]
  result[21]=[self.daily_row()];return result
 def update(self):
  row=self.war()
  return field(1,ID)+b''.join(field(3,field(1,text(decode(raw),1))+field(2,first(decode(raw),3))) for raw in row[2])+field(4,self.wins)
 def rpc(self,service,method,payload=b''):
  if method=='GetInitialData':self.reads+=1
  if method not in ('BattleStart','BattleFinish','ClaimWarChest','ResetWar'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[];self.entries.append((method,decode(payload)))
  if method=='BattleStart':
   return {1:[field(1,123)+field(10,0)+field(4,field(3,'1'))],5:[self.player()]}
  if method=='BattleFinish':
   request=decode(payload);assert first(request,3)==1 and first(request,7)==3
   state=decode(first(request,2));assert 6 not in state and 7 not in state
   if not self.no_progress:self.done+=1
   if self.done==12:self.wins+=1
   if self.credit:
    self.quest=1;self._last_rpc_updates=[field(2,7)+field(3,field(1,self.daily_row()))]
   if self.timeout:raise TimeoutError('Synthetic lost finish reply')
   return {4:[self.player()],**({} if self.omit else {17:[self.update()]})}
  if method=='ClaimWarChest':
   self.chests+=1;return {2:[b''],4:[self.update()]}
  assert self.done==self.chests==12 and self.used==0
  self.done=self.chests=0;self.used=1;return {2:self.initial()[35]}


class GalacticWarCombatTests(unittest.TestCase):
 def setUp(self):
  for name in ('publish','publish_projection'):
   p=patch.object(account_updates,name);p.start();self.addCleanup(p.stop)
 def test_standalone_non_sim_map_advances_all_twelve_and_claims_chests(self):
  s=ManualWar();_,r=war.execute(s,dict(warId=ID),lambda _:None,'run')
  self.assertIsNone(r['error'],r);self.assertEqual((r['battles'],r['sims'],r['crystalsSpent']),(12,0,0))
  self.assertEqual((s.done,s.chests),(12,12))
  self.assertEqual([text(request,6) for method,request in s.entries if method=='BattleStart'],[ID+':'+str(n) for n in range(0,24,2)])
  self.assertTrue(all(row['state']=='verified' for row in journals.for_session(s).read().values()))
 def test_one_battle_limit_and_different_lower_levels_share_the_same_route(self):
  for level in (40,50,64,65,84):
   s=ManualWar();s.level=level
   _,r=war.execute(s,dict(warId=ID,maxBattles=1),lambda _:None,'run')
   self.assertEqual((r['battles'],s.done,s.chests),(1,1,1));self.assertFalse(war.war_quotes(s._initial,NOW)[0]['simUnlocked'])
 def test_smart_uses_two_reads_and_checks_retained_roster(self):
  s=ManualWar()
  with patch.object(account_updates,'operation_scope',return_value='gw-manual-owner'),patch.dict(free_rewards.CATALOGUE,{'energy':[]}):
   _,r=smart.run(s,dict(steps=['galacticWar'],crystalLimit=0,autoEnergyRefills=False,autoResources=False,autoUpgrades=False),lambda _:None)
  self.assertIsNone(r['error'],r);self.assertEqual(r['snapshotStats']['remoteSnapshots'],2)
  self.assertEqual((s.done,s.chests),(12,12));self.assertEqual(s.calls.count('BattleStart'),12)
  self.assertTrue(all(row['state']=='verified' for row in journals.for_session(s).read().values()))
 def test_unknown_finish_is_not_replayed_and_fresh_progress_reconciles_it(self):
  s=ManualWar();s.timeout=True
  _,r=war.execute(s,dict(warId=ID,maxBattles=1),lambda _:None,'run')
  self.assertTrue(r['error']);self.assertEqual(s.calls.count('BattleStart'),1)
  s.timeout=False
  _,r=war.execute(s,dict(warId=ID,maxBattles=1),lambda _:None,'run')
  self.assertIsNone(r['error'],r)
  self.assertEqual([text(request,6) for method,request in s.entries if method=='BattleStart'],[ID+':0',ID+':2'])
 def test_unchanged_native_progress_pauses_identical_attempt(self):
  s=ManualWar();s.no_progress=True
  _,r=war.execute(s,dict(warId=ID,maxBattles=1),lambda _:None,'run')
  self.assertTrue(r['error']);before=s.calls.count('BattleStart')
  war.execute(s,dict(warId=ID,maxBattles=1),lambda _:None,'run')
  self.assertEqual(s.calls.count('BattleStart'),before)
 def test_final_roster_mismatch_does_not_verify_accepted_results(self):
  s=ManualWar();s.final_damage=True
  with patch.object(account_updates,'operation_scope',return_value='gw-final-damage'),patch.dict(free_rewards.CATALOGUE,{'energy':[]}):
   _,r=smart.run(s,dict(steps=['galacticWar'],crystalLimit=0,autoEnergyRefills=False,autoResources=False,autoUpgrades=False),lambda _:None)
  self.assertTrue(r.get('error'));self.assertTrue(any(row['state']=='acknowledged' for row in journals.for_session(s).read().values()))
 def test_persistent_quarantine_survives_new_journal_instance(self):
  with tempfile.TemporaryDirectory() as root:
   path=Path(root)/'journal.json';j=journals.Journal(path)
   context=dict(warId=ID,nodeId=ID+':0',wins=1,battle=0,run='job',fingerprint='a'*64)
   token=j.begin(context,b'bounded-request');j.update(token,'uncertain')
   with self.assertRaises(journals.PendingAttempt):journals.Journal(path).begin(context,b'bounded-request')
   native=dict(id=ID,warsCompleted=1,battlesCompleted=1)
   other=journals.Journal(path);other.begin(dict(context,nodeId=ID+':2',battle=1),b'next-request',native=native)
   self.assertEqual(other.read()[token]['state'],'verified')
 def test_corrupt_history_is_preserved_without_admitting_a_new_attempt(self):
  with tempfile.TemporaryDirectory() as root:
   path=Path(root)/'journal.json'
   context=dict(warId=ID,nodeId=ID+':0',wins=1,battle=0,run='job',fingerprint='a'*64)
   for raw in ('bad json','{"schema":true,"attempts":{}}','{"schema":1,"schema":1,"attempts":{}}'):
    path.write_text(raw)
    with self.assertRaises(ValueError):journals.Journal(path).begin(context,b'bounded-request')
    self.assertEqual(path.read_text(),raw)
