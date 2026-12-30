"""Independent synthetic replies; no real account, process or connection."""
from copy import deepcopy
import base64
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from protocol import decode,field,first,text
import galactic_war_daily as daily
import activities
from test_war import snapshot,ID,NOW

DAILY='daily_complete_galactic_war_battle_under_level_85'


def unit(identity,base='JEDIKNIGHTCONSULAR',level=50):
    return field(1,identity)+field(2,base+':THREE_STAR')+field(8,3)+field(9,level)+field(19,1)


def pools(identity='alive',health=50):
    return (field(1,identity)+field(5,str(health))+field(8,health)+field(11,100)
        +field(9,'50')+field(13,20)+field(16,10)+field(10,'25')
        +field(6,field(1,'basic')+field(2,2)))


def initial():
    result=snapshot(sim=False);war=decode(result[35][0]);war[3]=[pools(),pools('dead',0)]
    result[35]=[b''.join(field(tag,value) for tag,values in war.items() for value in values)]
    result[5]=[field(1,unit('dead',level=60))+field(1,unit('alive'))+field(1,unit('fresh','DARTHTALON'))]
    return result


class FakeSession:
    def __init__(self,credit=False):
        self._initial=initial();self._initial[1]=[b'war-test-player'];self.calls=[];self.credit=credit;self.change=False;self.omit=False;self.timeout=False
        self.profile=dict(serverTime=NOW,level=50,dailies=[dict(id=DAILY,current=0,target=1,claimed=False)])
        self.data=field(1,123)+field(10,0)+field(4,field(3,'1'))
    def account(self):return deepcopy(self.profile)
    def rpc(self,service,method,payload):
        self.calls.append((method,payload))
        if method=='BattleStart':return {1:[self.data]}
        if method!='BattleFinish':raise AssertionError('Unexpected action '+method)
        if self.timeout:raise TimeoutError('Synthetic reply lost')
        if self.credit:self.profile['dailies'][0]['current']=1
        if self.omit:return {}
        status=field(1,ID)+(field(2,pools(health=49)) if self.change else b'')
        return {17:[status]}


class GalacticWarDailyTests(unittest.TestCase):
    def test_valid_legacy_boosted_units_are_retained_without_changing_saved_roster(self):
        session=FakeSession();session._initial[5][0]+=field(1,unit('boosted','GEONOSIANSOLDIER',85))
        before=deepcopy(session._initial);planned=daily.plan(session._initial,session.account())
        self.assertEqual(set(planned['selected']),{'alive','fresh','boosted'})
        self.assertEqual(session._initial,before)
    def test_active_era_units_are_excluded_from_the_legacy_war_squad(self):
        session=FakeSession();session._initial[84]=[field(1,'ERA11_ROGUEONE')]
        session._initial[5][0]+=field(1,unit('era','GENERALMERRICK',85))
        planned=daily.plan(session._initial,session.account())
        self.assertNotIn('era',planned['selected'])
    def test_source_compiled_node_and_wire_types_and_living_owned_squad(self):
        session=FakeSession();planned=daily.plan(session._initial,session.account())
        request=decode(planned['request']);squad=decode(first(request,4))
        self.assertEqual(set(request),{4,6,7})
        self.assertEqual((text(request,6),first(request,7)),(ID+':0',3))
        self.assertEqual(first(squad,4),8)
        selected=[text(decode(raw),1) for raw in squad[1]]
        self.assertEqual(set(selected),{'alive','fresh'})
        self.assertNotIn('dead',selected)
        self.assertEqual(planned['roster']['alive'][8],50)

    def test_server_simulation_flag_is_not_replaced_by_a_local_guess(self):
        session=FakeSession();session._initial[35]=snapshot(sim=True)[35]
        with self.assertRaisesRegex(daily.UnsupportedWarDaily,'simulation/reset'):
            daily.plan(session._initial,session.account())
        self.assertEqual(session.calls,[])

    def test_wrong_or_ambiguous_native_node_is_rejected_before_entry(self):
        for state in (2,4,5):
            session=FakeSession();war=decode(session._initial[35][0]);node=decode(war[2][0]);node[3]=[state]
            war[2][0]=b''.join(field(tag,v) for tag,values in node.items() for v in values)
            session._initial[35]=[b''.join(field(tag,v) for tag,values in war.items() for v in values)]
            with self.subTest(state=state),self.assertRaises(daily.UnsupportedWarDaily):
                daily.plan(session._initial,session.account())
            self.assertEqual(session.calls,[])

    def test_retreat_uses_original_data_without_requested_health_win_stars_or_score(self):
        session=FakeSession();before=deepcopy(session._initial)
        profile,result=daily.attempt(session)
        self.assertIsNone(result['error'],result)
        self.assertEqual([row[0] for row in session.calls],['BattleStart','BattleFinish'])
        finish=decode(session.calls[1][1]);state=decode(first(finish,2))
        self.assertEqual((first(finish,3),first(finish,7),first(finish,13)),(3,3,1))
        self.assertEqual(set(finish),{2,3,7,13})
        self.assertEqual(first(state,4),session.data)
        self.assertEqual(set(state),{3,4})
        self.assertEqual(session._initial,before)
        row=result['results'][0]
        self.assertEqual(row['status'],'incomplete')
        self.assertTrue(row['retreatAccepted']);self.assertTrue(row['warRosterConfirmed'])
        self.assertFalse(row['dailyConfirmed']);self.assertEqual(profile['dailies'][0]['current'],0)

    def test_only_observed_native_daily_credit_can_report_completion(self):
        session=FakeSession(credit=True);profile,result=daily.attempt(session)
        self.assertIsNone(result['error'],result)
        self.assertEqual(result['results'][0]['status'],'completed')
        self.assertTrue(result['results'][0]['dailyConfirmed'])
        self.assertEqual(profile['dailies'][0]['current'],1)

    def test_one_attempt_per_job_node_does_not_spam_unchanged_quest(self):
        session=FakeSession()
        with patch.object(daily.job_control,'current',return_value=dict(id='same-job')):
            daily.attempt(session)
            with self.assertRaisesRegex(daily.UnsupportedWarDaily,'already attempted'):
                daily.attempt(session)
        self.assertEqual(len(session.calls),2)

    def test_lost_finish_reply_remains_pending_without_retry(self):
        for flag in ('timeout',):
            session=FakeSession();setattr(session,flag,True)
            _,result=daily.attempt(session)
            with self.subTest(flag=flag):
                self.assertTrue(result['error']);self.assertTrue(session._galactic_war_pending)
                with self.assertRaisesRegex(RuntimeError,'reconciliation'):
                    daily.attempt(session)
                self.assertEqual(len(session.calls),2)

    def test_native_omitted_status_retains_roster_and_requires_final_reconciliation(self):
        session=FakeSession();session.omit=True
        _,result=daily.attempt(session)
        self.assertIsNone(result['error'],result)
        self.assertTrue(session._galactic_war_final_rosters)
        daily.reconcile(session)
        self.assertFalse(session._galactic_war_final_rosters)
        self.assertEqual(len(session.calls),2)

    def test_omitted_status_cannot_hide_a_changed_final_retained_roster(self):
        session=FakeSession();session.omit=True
        daily.attempt(session)
        session._initial[35]=[]
        with self.assertRaises(RuntimeError):daily.reconcile(session)

    def test_native_fresh_percentages_are_100_not_fraction_one(self):
        for health,shield,turn,valid in (('100.0','100.0','0',True),('1','100','0',False),('99','100','0',False),('100','99','0',False),('100','100','1',False)):
            session=FakeSession(credit=True);original=session.rpc
            fresh=field(1,'fresh')+field(5,health)+field(9,shield)+field(10,turn)
            def reply(service,method,payload):
                result=original(service,method,payload)
                if method=='BattleFinish':result[17]=[field(1,ID)+field(2,fresh)]
                return result
            with patch.object(session,'rpc',side_effect=reply):_,result=daily.attempt(session)
            self.assertEqual(result['error'] is None,valid,(health,shield,turn,result))

    def test_omitted_status_final_snapshot_may_initialize_only_selected_full_health_units(self):
        session=FakeSession();session.omit=True;daily.attempt(session)
        war=decode(session._initial[35][0]);war[3].append(field(1,'fresh')+field(5,'100.0')+field(9,'100.0')+field(10,'0'))
        session._initial[35]=[b''.join(field(tag,value) for tag,values in war.items() for value in values)]
        daily.reconcile(session);self.assertFalse(session._galactic_war_final_rosters)

    def test_changed_actual_reply_pools_are_rejected_even_if_local_projection_stays_unchanged(self):
        session=FakeSession();session.change=True
        _,result=daily.attempt(session)
        self.assertIn('changed retained',result['error'])
        self.assertFalse(result['results'][0]['warRosterConfirmed'])
        self.assertTrue(session._galactic_war_pending)

    def test_private_archive_contains_exact_filtered_inputs_and_no_profile_or_auth(self):
        session=FakeSession();session._initial[111]=[b'secret-auth-fixture']
        _,result=daily.attempt(session)
        record=json.loads(Path(result['results'][0]['inputArchive']).read_text())
        self.assertEqual(set(record),{'schema','kind','warId','nodeId','battleType','nativeBattleType',
            'squad','battleData','warRoster','ownedUnits'})
        self.assertEqual(base64.b64decode(record['battleData']),session.data)
        owned=[decode(base64.b64decode(raw)) for raw in record['ownedUnits']]
        self.assertEqual({text(row,1) for row in owned},{'alive','fresh'})
        self.assertNotIn('secret-auth-fixture',json.dumps(record))

    def test_free_chest_claim_uses_the_next_real_unlocked_opponent(self):
        session=ChestSession(False)
        with self.assertRaisesRegex(RuntimeError,'saved node progress'):
            activities.run_galactic_war_daily(session)
        self.assertEqual([row[0] for row in session.calls],['ClaimWarChest','BattleStart','BattleFinish'])
        self.assertEqual(text(decode(session.calls[1][1]),6),ID+':2')

    def test_last_chest_allows_one_free_reset_then_stops_without_saved_battle_progress(self):
        session=ChestSession(True)
        with self.assertRaisesRegex(RuntimeError,'saved node progress'):
            activities.run_galactic_war_daily(session)
        self.assertEqual([row[0] for row in session.calls],['ClaimWarChest','ResetWar','BattleStart','BattleFinish'])
        self.assertEqual(text(decode(session.calls[2][1]),6),ID+':0')


class ChestSession(FakeSession):
    def __init__(self,last):
        super().__init__();self.last=last
        war=decode(self._initial[35][0])
        for index,raw in enumerate(war[2]):
            node=decode(raw);node[3]=[4 if index==23 else 5] if last else [5 if index==0 else 4 if index==1 else 2]
            war[2][index]=b''.join(field(tag,value) for tag,values in node.items() for value in values)
        self._initial[35]=[b''.join(field(tag,value) for tag,values in war.items() for value in values)]
    def rpc(self,service,method,payload):
        if method not in ('ClaimWarChest','ResetWar'):return super().rpc(service,method,payload)
        self.calls.append((method,payload))
        if method=='ResetWar':self._initial[35]=snapshot(sim=False,cap_used=1)[35];return {}
        war=decode(self._initial[35][0]);claim=23 if self.last else 1
        for index,raw in enumerate(war[2]):
            node=decode(raw)
            if index==claim:node[3]=[5]
            elif not self.last and index==2:node[3]=[3]
            war[2][index]=b''.join(field(tag,value) for tag,values in node.items() for value in values)
        self._initial[35]=[b''.join(field(tag,value) for tag,values in war.items() for value in values)]
        return {}


from snapshot_native_fixture import NativeFixture
import account_updates,free_rewards,smart


class NativeWarSession(NativeFixture):
    def __init__(self,credit):
        super().__init__();self.level=50;self.credit=credit;self.entries=[]
    def daily_row(self):return field(1,DAILY)+field(2,self.quest)+field(3,1)+field(4,int(self.claimed))
    def initial(self):
        value=super().initial();source=initial()
        value[35]=source[35];value[5]=[value[5][0]+source[5][0]];value[21]=[self.daily_row()]
        return value
    def rpc(self,service,method,payload=b''):
        if method not in ('BattleStart','BattleFinish'):return super().rpc(service,method,payload)
        self.calls.append(method);self.entries.append((method,payload));self._last_rpc_updates=[]
        if method=='BattleStart':return {1:[field(1,123)+field(10,0)+field(4,field(3,'1'))],5:[self.player()]}
        if self.credit:
            self.quest=1
            self._last_rpc_updates=[field(2,7)+field(3,field(1,self.daily_row()))]
        return {4:[self.player()],**({} if getattr(self,'omit',False) else {17:[field(1,ID)]})}


class SmartNativeWarBattleTests(unittest.TestCase):
    def run_daily(self,credit,omit=False,routine=True):
        from test_galactic_war_combat import ManualWar
        session=ManualWar(credit)
        session.omit=omit
        with patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),\
             patch.object(account_updates,'operation_scope',return_value='native-war-retreat-fixture'),\
             patch.dict(free_rewards.CATALOGUE,{'energy':[]}),patch('quest_history.record_claims',return_value=0):
            profile,result=smart.run(session,dict(steps=['dailies'],galacticWarRoutine=routine,coliseumRoutine=False,merrickRoutine=False,crystalLimit=0,
                autoEnergyRefills=False,autoResources=False,autoUpgrades=False),lambda _:None)
        return session,profile,result

    def test_native_challenge_push_is_claimed_with_only_two_snapshots(self):
        session,profile,result=self.run_daily(True)
        self.assertIsNone(result['error'],result)
        self.assertEqual(session.calls[0],'GetInitialData');self.assertEqual(session.calls[-1],'GetInitialData')
        self.assertEqual(session.calls.count('BattleStart'),12);self.assertEqual(session.calls.count('BattleFinish'),12)
        self.assertEqual(session.calls.count('ClaimWarChest'),12);self.assertEqual(session.calls.count('ClaimChallenge'),1)
        self.assertEqual((session.done,session.chests),(12,12))
        self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
        self.assertEqual(result['snapshotStats']['fallbacks'],0)
        self.assertTrue(session.claimed)
        self.assertTrue(next(row for row in profile['dailies'] if row['id']==DAILY)['claimed'])

    def test_missing_native_node_status_stops_after_one_battle_with_two_snapshots(self):
        for credit in (False,True):
            session,profile,result=self.run_daily(credit,omit=True)
            self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
            self.assertEqual(result['snapshotStats']['fallbacks'],0)
            self.assertTrue(result['error'],result)
            self.assertEqual(session.calls.count('BattleStart'),1)
            self.assertEqual(session.calls.count('BattleFinish'),1)
            self.assertEqual(session.calls.count('ClaimWarChest'),0)
            if session.claimed:self.assertTrue(credit)

    def test_won_node_without_daily_push_does_not_invent_daily_credit(self):
        session,profile,result=self.run_daily(False,routine=False)
        self.assertEqual(session.calls,['GetInitialData','BattleStart','BattleFinish','ClaimWarChest','GetInitialData'])
        self.assertEqual(result['snapshotStats']['remoteSnapshots'],2)
        self.assertEqual(result['snapshotStats']['fallbacks'],0)
        self.assertFalse(session.claimed)
        row=next(row for row in profile['dailies'] if row['id']==DAILY)
        self.assertEqual((row['current'],row['claimed']),(0,False))
        self.assertEqual(session.done,1)
        self.assertTrue(any(row.get('status')=='incomplete' and row.get('activity')=='Galactic War daily'
            for row in result['details']['Daily objectives first']['results']))


if __name__=='__main__':unittest.main()
