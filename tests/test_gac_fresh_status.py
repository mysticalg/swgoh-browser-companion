"""Offline map handoff fixtures. Saved-account access is forbidden before imports."""
import copy,sys,threading,types,unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

def forbidden_vault(*args,**kwargs):
 raise AssertionError('Saved-account access is forbidden in GAC map tests')

vault=types.ModuleType('session_store')
vault.StoreError=RuntimeError
for name in ('load','save','list_accounts','forget','available','validate','normalize_ally_code','_store'):
 setattr(vault,name,forbidden_vault)
sys.modules['session_store']=vault
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'helper'),str(Path(__file__).resolve().parent)]

import gac_fresh_status as fresh,grand_arena as ga,grand_arena_quests as quests
import gac_quest_journal as ledger,job_control,questcombat as qc,smart_snapshot
from protocol import field,decode,first,text
from test_grand_arena_quests import Session,tournament,rows
import test_gac_smart_attack as smart_tests
from test_gac_smart_attack import GacFixture,pack


def next_round(response):
 event=decode(response[4][0]);match=decode(event[2][0]);match[8]=[8];match[5]=[2]
 event[2]=[pack(match)];event[3]=[8]
 return {4:[pack(event)]}


class FreshStatusTests(unittest.TestCase):
 @contextmanager
 def fixture(self):
  session=Session();profile=session.account();profile['snapshotRevision']='fixture-native:1'
  response=tournament();session._initial[56]=list(response[4]);session.server_time=1000
  local=smart_snapshot.LocalSnapshot(session,end_only=True);local.profile=copy.deepcopy(profile);local.valid=True;local.stats['remoteSnapshots']=1
  session._smart_snapshot=local;job=dict(id='gac-map-fixture',event=threading.Event());journal=ledger.Journal()
  with job_control.attach(job),patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3',zones={'home':0})}}),patch.object(ledger,'for_session',return_value=journal),patch.object(qc,'conditions',side_effect=lambda initial,profile:rows(session.counts)):
   yield session,profile,response,local,job,journal

 def capture(self,session,profile,response):
  clock=fresh._server_clock(session,profile);match,_=ga._find_match(response,session,profile,_now=clock())
  return fresh._capture(session,profile,response,match,clock)

 def test_native_bytes_are_owned_and_handoff_is_single_consumption(self):
  with self.fixture() as (s,p,response,local,job,journal),patch.object(fresh,'monotonic',return_value=0):
   carrier=self.capture(s,p,response);self.assertIsNotNone(carrier)
   response[4][:]=next_round(response)[4]
   borrowed,match=fresh._take(carrier,s,p)
   self.assertIs(borrowed,carrier);self.assertEqual(match['matchId'],7)
   self.assertEqual(fresh._take(carrier,s,p),(None,None))
   self.assertFalse(fresh._still_current(borrowed,s,p,dict(match,round=2)))
   self.assertFalse(hasattr(s,'_gac_fresh_status'))

 def test_account_snapshot_revision_job_and_round_changes_never_borrow(self):
  changes={
   'account':lambda s,p,r,l,j:s._initial.update({1:[b'other']}),
   'snapshot-object':lambda s,p,r,l,j:setattr(s,'_initial',copy.deepcopy(s._initial)),
   'snapshot-revision':lambda s,p,r,l,j:l.profile.update(snapshotRevision='changed'),
   'profile-revision':lambda s,p,r,l,j:p.update(snapshotRevision='changed'),
   'local-revision':lambda s,p,r,l,j:setattr(l,'revision','changed'),
   'local-serial':lambda s,p,r,l,j:setattr(l,'serial',l.serial+1),
   'remote-snapshot':lambda s,p,r,l,j:l.stats.update(remoteSnapshots=2),
   'local-invalid':lambda s,p,r,l,j:setattr(l,'valid',False),
   'not-end-only':lambda s,p,r,l,j:setattr(l,'end_only',False),
   'job-id':lambda s,p,r,l,j:j.update(id='another-job'),
   'native-round-in-place':lambda s,p,r,l,j:s._initial[56].__setitem__(slice(None),next_round(r)[4]),
  }
  for name,change in changes.items():
   with self.subTest(name=name),self.fixture() as (s,p,r,l,j,journal),patch.object(fresh,'monotonic',return_value=0):
    carrier=self.capture(s,p,r);change(s,p,r,l,j)
    self.assertEqual(fresh._take(carrier,s,p),(None,None))
  for changed in ('session','local-owner','job-object'):
   with self.subTest(name=changed),self.fixture() as (s,p,r,l,j,journal),patch.object(fresh,'monotonic',return_value=0):
    carrier=self.capture(s,p,r)
    if changed=='session':
     other=Session();other._initial=s._initial;other._smart_snapshot=l
     self.assertEqual(fresh._take(carrier,other,p),(None,None))
    elif changed=='local-owner':
     replacement=smart_snapshot.LocalSnapshot(s,end_only=True);replacement.__dict__.update(l.__dict__);s._smart_snapshot=replacement
     self.assertEqual(fresh._take(carrier,s,p),(None,None))
    else:
     with job_control.attach(dict(j)):
      self.assertEqual(fresh._take(carrier,s,p),(None,None))

 def test_expired_or_changed_carrier_refreshes_before_any_squad_selection(self):
  for changed in ('round','deadline','payload-dict'):
   with self.subTest(changed=changed),self.fixture() as (s,p,r,l,j,journal):
    elapsed=[0]
    with patch.object(fresh,'monotonic',side_effect=lambda:elapsed[0]):
     carrier=self.capture(s,p,r)
     if changed=='round':s._initial[56][:]=next_round(r)[4]
     elif changed=='deadline':elapsed[0]=1001
     else:carrier={'response':r,'session':s}
     original=s.rpc
     def rpc(service,method,payload=b''):
      if method=='GetTerritoryMapStatuses':s.calls.append((service,method,payload));return tournament(phase=1)
      return original(service,method,payload)
     s.rpc=rpc
     with patch.object(quests,'select_squad',side_effect=AssertionError('Closed fresh phase must not choose the old squad')):
      _,result=quests.run(s,p,maximum=1,_fresh_status=carrier)
     self.assertEqual(result['battles'],0);self.assertEqual([m for _,m,_ in s.calls],['GetTerritoryMapStatuses'])
     self.assertEqual(journal.memory,{})

 def test_deadline_crossed_during_planning_stops_before_journal_and_dispatch(self):
  with self.fixture() as (s,p,r,l,j,journal):
   elapsed=[0]
   with patch.object(fresh,'monotonic',side_effect=lambda:elapsed[0]):
    carrier=self.capture(s,p,r);select=quests.select_squad
    def slow_plan(*args,**kwargs):
     result=select(*args,**kwargs);elapsed[0]=1001;return result
    with patch.object(quests,'select_squad',side_effect=slow_plan):_,result=quests.run(s,p,maximum=1,_fresh_status=carrier)
   self.assertTrue(result['admissionChanged']);self.assertEqual(result['battles'],0);self.assertEqual(s.calls,[]);self.assertEqual(journal.memory,{})

 def test_invalid_old_round_replans_from_fresh_locked_roster_and_match(self):
  with self.fixture() as (s,p,r,l,j,journal),patch.object(fresh,'monotonic',return_value=0):
   carrier=self.capture(s,p,r);new=next_round(r);event=decode(new[4][0]);status=decode(event[8][0]);units=[]
   for raw in status.get(3,[]):
    unit=decode(raw);unit[14]=[('fresh-'+text(unit,14)).encode()];units.append(pack(unit))
   status[3]=units;event[8]=[pack(status)];new={4:[pack(event)]};s._initial[56][:]=new[4]
   original=s.rpc
   def rpc(service,method,payload=b''):
    if method=='GetTerritoryMapStatuses':s.calls.append((service,method,payload));return new
    return original(service,method,payload)
   s.rpc=rpc;_,result=quests.run(s,p,maximum=1,_fresh_status=carrier)
   self.assertEqual(result['battles'],1)
   request=decode(next(payload for _,method,payload in s.calls if method=='BattleStart'))
   self.assertEqual(text(request,11),'8')
   self.assertTrue(all(text(decode(cell),1).startswith('fresh-') for cell in decode(first(request,4)).get(1,[])))
   self.assertEqual([method for _,method,_ in s.calls].count('GetTerritoryMapStatuses'),1)

 def test_deadline_crossed_during_journal_write_records_known_unsent_entry(self):
  with self.fixture() as (s,p,r,l,j,journal):
   elapsed=[0]
   with patch.object(fresh,'monotonic',side_effect=lambda:elapsed[0]):
    carrier=self.capture(s,p,r);begin=journal.begin
    def slow_begin(*args,**kwargs):
     identifier=begin(*args,**kwargs);elapsed[0]=1001;return identifier
    with patch.object(journal,'begin',side_effect=slow_begin):_,result=quests.run(s,p,maximum=1,_fresh_status=carrier)
   self.assertTrue(result['admissionChanged']);self.assertEqual(s.calls,[])
   state=next(iter(journal.memory.values()));self.assertEqual(state['used'],[])
   self.assertEqual(state['attempts'][0]['state'],'not-entered');self.assertFalse(state['attempts'][0]['entryDispatched'])
   self.assertIsNotNone(ledger.blocked(state,1,j['id']))

 def test_standalone_keeps_initial_and_post_mutation_map_reads_and_payload_cannot_inject(self):
  session=Session()
  with patch.dict(ga.DATA,{'maps':{'map':dict(configId='3v3',zones={'home':0})}}),patch.object(qc,'conditions',side_effect=lambda initial,profile:rows(session.counts)):
   _,result=quests.run(session,session.account())
  self.assertEqual(result['battles'],1)
  methods=[m for _,m,_ in session.calls];self.assertEqual(methods.count('GetTerritoryMapStatuses'),2)
  self.assertGreater(methods.index('GetTerritoryMapStatuses',methods.index('BattleFinish')),methods.index('BattleFinish'))
  with self.assertRaises(ValueError):ga.automatic(session,{'_fresh_status':{}},lambda _:None)

 def test_changed_admission_does_not_fall_through_to_participation_or_reward_writes(self):
  import free_rewards,objectives
  for participation in (False,True):
   with self.subTest(participation=participation),self.fixture() as (s,p,r,l,j,journal):
    stopped=dict(results=[],battles=0,error=None,admissionChanged=True)
    with patch('gac_enrollment_admission.feature_admission',return_value={'eligible':True}),patch.object(quests,'pending',return_value=[] if participation else rows()),patch.object(quests,'run',return_value=(p,stopped)) as run,patch.object(objectives,'overview',return_value=[dict(id='ready',ready=True)]),patch.object(quests,'related_reward',return_value=True),patch.object(free_rewards,'claim_all_free',side_effect=AssertionError('Changed account/phase admission must not claim')):
     _,result=ga.automatic(s,{},lambda _:None)
    self.assertTrue(result['admissionChanged']);run.assert_called_once()


class SmartFreshStatusTests(unittest.TestCase):
 def run_smart(self,**options):
  job=dict(id='gac-smart-map-fixture',event=threading.Event())
  with job_control.attach(job):return smart_tests.SmartAttackTests().run_case(**options)

 def test_smart_reuses_one_map_lookup_and_retains_exactly_two_full_snapshots(self):
  session,result,journal=self.run_smart()
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls.count('GetTerritoryMapStatuses'),1)
  self.assertEqual(session.calls.count('GetInitialData'),2);self.assertEqual(session.calls.count('BattleStart'),1)
  self.assertEqual(result['snapshotStats']['fallbacks'],0)

 def test_smart_score_fallback_uses_one_lookup_and_consumed_handoff_is_not_reused(self):
  class ParticipationFixture(GacFixture):
   def initial(self):
    initial=super().initial()
    if self.quest:
     event=decode(initial[56][0]);match=decode(event[2][0]);away=decode(match[3][0]);zone=decode(away[3][0]);target=decode(zone[3][0]);target[8 if self.options.get('nativeScoreLoss') else 6]=[1 if self.options.get('nativeScoreLoss') else 3]
     zone[3]=[pack(target)];away[3]=[pack(zone)];match[3]=[pack(away)]
     own=decode(match[2][0]);home_zone=decode(own[3][0]);status=decode(home_zone[1][0]);status[3]=[0 if self.options.get('nativeScoreLoss') else 169];home_zone[1]=[pack(status)];own[3]=[pack(home_zone)];match[2]=[pack(own)];event[2]=[pack(match)];initial[56]=[pack(event)]
    return initial
  for skip_quest,loss in ((True,False),(False,False),(True,True)):
   with self.subTest(skip_quest=skip_quest,loss=loss),patch('test_gac_smart_attack.GacFixture',ParticipationFixture):
    select=quests.select_squad
    def plan(match,rows,excluded=()):
     if not rows[0]['gacRequirement'].get('scoreOnly'):return None,'No compatible quest squad in fixture'
     return select(match,rows,excluded)
    with patch.object(quests,'select_squad',side_effect=plan):
     if skip_quest:
      with patch.object(quests,'pending',return_value=[]):session,result,journal=self.run_smart(nativeScoreLoss=loss)
     else:session,result,journal=self.run_smart()
    self.assertIsNone(result['error'],result);self.assertEqual(session.calls.count('GetInitialData'),2)
    self.assertEqual(session.calls.count('GetTerritoryMapStatuses'),1 if skip_quest else 2)
    self.assertEqual(session.calls.count('BattleStart'),1)
    scored=next(r for r in result['details']['Grand Arena setup and attack quests']['results'] if r.get('questId')=='@score')
    self.assertEqual(scored['status'],'attack verified; no score' if loss else 'score verified');self.assertEqual((scored['scoreBefore'],scored['scoreAfter']),(0,0 if loss else 169))
    self.assertEqual(next(iter(journal.memory.values()))['attempts'][0]['nativeOutcome'],'defeat' if loss else 'win')

 def test_smart_expiry_stops_participation_fallback_and_sends_no_entry(self):
  elapsed=[0];select=quests.select_squad
  def slow_plan(*args,**kwargs):
   result=select(*args,**kwargs);elapsed[0]=1001;return result
  with patch.object(fresh,'monotonic',side_effect=lambda:elapsed[0]),patch.object(quests,'select_squad',side_effect=slow_plan):session,result,journal=self.run_smart()
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls.count('GetInitialData'),2)
  self.assertEqual(session.calls.count('GetTerritoryMapStatuses'),1);self.assertNotIn('BattleStart',session.calls);self.assertEqual(journal.memory,{})
  self.assertTrue(result['details']['Grand Arena setup and attack quests']['admissionChanged'])


if __name__=='__main__':unittest.main()
