"""Two native reply shapes, modeled independently of the local bonus adapter.

Final public energy rows come from retained Brill/C3 reconciliation evidence.
The before/reply shapes and explicit receipt credits are constructed fixtures;
they do not claim that the live response bodies were retained or measured.
"""
import copy,unittest
from contextlib import ExitStack
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture,IDENTIFIER
from protocol import field,decode,first,account_snapshot
import account_updates,smart_snapshot as local,smart_task_failures


CASES=[dict(level=47,now=1797280240,maximum=106,rows={1:(1797287548,360,80,85),5:(1797330484,720,35,36)}),
       dict(level=44,now=1797280271,maximum=103,rows={1:(1797291324,360,70,72),5:(1797325536,720,35,40)})]


def energy(kind,maximum,full_at,rate):return field(1,kind)+field(2,full_at)+field(3,maximum)+field(4,rate)+field(6,0)


class LevelUpReplyFixture(NativeFixture):
 def __init__(self,case,shape='pre',method='ClaimChallenge',debit=0,advance=True):
  super().__init__();self.case=copy.deepcopy(case);self.shape=shape;self.method=method;self.debit=debit;self.advance=advance;self.level=case['level']-int(advance);self.server_time=case['now']-6
  self.reply_current=None
 def player(self,reply=False):
  case=self.case;maximum=case['maximum'];rows=[]
  for kind,(final_at,rate,bonus,_) in case['rows'].items():
   full_at=final_at
   if not self.claimed:full_at+=bonus*rate-(int(self.advance)+(self.debit if kind==1 else 0))*rate
   elif reply and self.shape=='pre':full_at+=bonus*rate
   if reply and kind==1 and self.reply_current is not None:full_at=case['now']-1+(maximum-self.reply_current)*rate
   rows.append(energy(kind,maximum-int(not self.claimed and self.advance),full_at,rate))
  return field(19,111222333)+field(3,self.level)+field(2,123)+field(7,'Fixture')+b''.join(field(4,row) for row in rows)
 def rpc(self,service,method,payload=b''):
  if method=='GetInitialData':self.server_time=self.case['now'] if self.claimed else self.case['now']-6
  if method!=self.method:return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[];self.claimed=True;self.level=self.case['level'];self.server_time=self.case['now']-1
  credit=b''.join(field(15,field(1,kind)+field(2,row[2])) for kind,row in self.case['rows'].items())
  delta,player=(2,3) if method=='RedeemGrindTicketsMulti' else (1,2)
  return {delta:[field(1,credit)],player:[self.player(reply=True)]}


class SmartLevelUpEnergyTests(unittest.TestCase):
 def setUp(self):
  stack=ExitStack();self.addCleanup(stack.close)
  for name in ('publish','publish_projection'):stack.enter_context(patch.object(account_updates,name))
  stack.enter_context(patch.object(account_updates,'operation_scope',return_value='levelup-energy-fixture'))
  stack.enter_context(patch('urllib.request.OpenerDirector.open',side_effect=AssertionError('Offline tests must never use transport')))
  stack.enter_context(patch('private_run_log.append'));stack.enter_context(patch('operation_log.emit'))
 def execute(self,session,callback):return local.tracked(callback,end_only=True)(session)
 def request(self,session):
  if session.method=='RedeemGrindTicketsMulti':return session.rpc('BattleRpc',session.method,field(1,field(1,IDENTIFIER)+field(2,2)))
  return session.rpc('ChallengeRpc',session.method,field(1,'fixture-quest'))

 def test_pre_bonus_and_already_included_player_replies_both_reconcile_exact_retained_row_shapes_with_two_snapshots(self):
  for case in CASES:
   for shape in ('pre','included'):
    with self.subTest(level=case['level'],shape=shape):
     session=LevelUpReplyFixture(case,shape)
     def run(session):
      account_snapshot(session);self.request(session);profile=account_snapshot(session)
      for kind,(full_at,_,_,current) in case['rows'].items():
       projected=next(row for row in profile['energy'] if row['type']==kind)
       self.assertEqual((projected['current'],projected['overflow'],projected['fullAt']),(current,0,full_at))
      return profile,dict(error=None)
     profile,result=self.execute(session,run)
     self.assertIsNone(result['error'],result);self.assertEqual(profile['level'],case['level'])
     self.assertEqual(session.calls,['GetInitialData','ClaimChallenge','GetInitialData']);self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
     self.assertEqual(result['snapshotStats']['fallbacks'],0)

 def test_known_sim_energy_debit_is_subtracted_before_classifying_the_bonus(self):
  for shape in ('pre','included'):
   session=LevelUpReplyFixture(CASES[0],shape,method='RedeemGrindTicketsMulti',debit=12)
   def run(session):
    account_snapshot(session);self.request(session);return account_snapshot(session),dict(error=None)
   with patch.object(local,'mission_cost',return_value=(1,12)):
    _,result=self.execute(session,run)
   self.assertIsNone(result['error'],result);self.assertEqual(session.calls,['GetInitialData','RedeemGrindTicketsMulti','GetInitialData'])

 def test_ordinary_same_level_returned_player_energy_remains_authoritative_without_double_credit(self):
  session=LevelUpReplyFixture(CASES[0],'included',advance=False)
  def run(session):account_snapshot(session);self.request(session);return account_snapshot(session),dict(error=None)
  _,result=self.execute(session,run)
  self.assertIsNone(result['error'],result);self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)

 def test_ambiguous_unknown_energy_or_unknown_sim_cost_stops_without_a_second_mutation_and_finishes_two_snapshots(self):
  for failure in ('ambiguous','unknown','cost'):
   with self.subTest(failure=failure):
    session=LevelUpReplyFixture(CASES[0],method='RedeemGrindTicketsMulti' if failure=='cost' else 'ClaimChallenge')
    if failure=='ambiguous':
     regular=list(session.case['rows'][1]);regular[0]+=79*regular[1];regular[2]=1;session.case['rows'][1]=tuple(regular);session.reply_current=6
    elif failure=='unknown':session.reply_current=40
    def run(session):
     profile=account_snapshot(session);self.request(session)
     self.assertFalse(session._smart_snapshot.valid)
     with self.assertRaises(local.LocalStateUnavailable):session.rpc('StoreRpc','BuyItem',field(1,'must-not-submit'))
     return profile,dict(error=None)
    with patch.object(local,'mission_cost',return_value=None if failure=='cost' else (1,12)):
     _,result=self.execute(session,run)
    self.assertTrue(result['error']);self.assertNotIn('BuyItem',session.calls);self.assertEqual(session.calls.count('GetInitialData'),2)
    self.assertIn({'ambiguous':'ambiguous','unknown':'does not match','cost':'debit is unavailable'}[failure],result['snapshotIssue'])


if __name__=='__main__':unittest.main()
