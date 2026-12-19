"""One genuine input entry, with native reply fixtures and temporary storage."""
import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from test_coliseum_entries import BattleSession, ColiseumEntries
from test_coliseum_upgrades import setUpModule
import coliseum
import coliseum_combat_inputs as capture
import coliseum_settings as settings
import runtime_config
from protocol import decode,field,first,text


class InputCapture(ColiseumEntries):
    # Only these focused cases exercise capture. Parent helpers supply the
    # fake journal/leaderboard and native server fixture.
    def test_capture_retreat_keeps_two_snapshots_and_excludes_account_records(self):
        session=BattleSession()
        with tempfile.TemporaryDirectory() as folder, patch.object(runtime_config,'data_directory',return_value=Path(folder)):
            _,report=coliseum.run(session,dict(captureInputs=True),lambda _:None)
            self.assertIsNone(report['error'],report)
            row=report['results'][0]
            self.assertTrue(row['retreatConfirmed'])
            record=json.loads(Path(row['captureFile']).read_text(encoding='utf8'))
            self.assertEqual(set(record['initial']),{'5','84'})
            self.assertEqual(record['kind'],'coliseum-combat-inputs')
            self.assertNotIn('fixture-id',json.dumps(record))
            self.assertTrue(base64.b64decode(record['battleData']))
        self.assertEqual(session.calls.count('GetInitialData'),2)
        self.assertEqual(session.calls.count('BattleStart'),1)
        self.assertEqual(session.calls.count('BattleFinish'),1)
        self.assertEqual(report['snapshotStats']['fallbacks'],0)

    def test_failed_archive_still_retreats_and_verifies_attempt(self):
        session=BattleSession()
        with patch.object(capture,'save_inputs',side_effect=OSError('fixture')):
            _,report=coliseum.run(session,dict(captureInputs=True),lambda _:None)
        self.assertIsNotNone(report['error'])
        self.assertTrue(report['results'][0]['retreatConfirmed'])
        self.assertEqual(session.calls.count('BattleFinish'),1)

    def test_native_catalogue_capture_never_enters_a_battle(self):
        session=BattleSession();original=session.rpc;requests=[]
        def rpc(service,method,payload=b''):
            if method!='GetGameData':return original(service,method,payload)
            session.calls.append(method);requests.append(decode(payload))
            return {1:[field(1,'SAWGERRERA:LOANED')+field(90,1)],14:[field(1,'native-skill')]}
        session.rpc=rpc
        with tempfile.TemporaryDirectory() as folder,patch.object(runtime_config,'data_directory',return_value=Path(folder)):
            _,report=coliseum.run(session,dict(captureCatalogue=True),lambda _:None)
            self.assertIsNone(report['error'],report)
            row=report['results'][0];self.assertEqual(row['loanedDefinitions'],1)
            self.assertEqual(json.loads(Path(row['captureFile']).read_text(encoding='utf8'))['kind'],'coliseum-unit-catalogue')
        self.assertEqual(session.calls,['GetInitialData','GetGameData','GetInitialData'])
        self.assertNotIn(3,requests[0])
        self.assertNotIn(1,requests[0])
        self.assertEqual(first(requests[0],5),137438953472)
        self.assertEqual(text(requests[0],2),'StandaloneWindows64')

    def test_native_settings_read_keeps_two_snapshots_and_spends_no_attempt(self):
        session=BattleSession();original=session.rpc
        def rpc(service,method,payload=b''):
            if method!='GetMetadata':return original(service,method,payload)
            session.calls.append(method)
            entries=[field(1,key)+field(2,value) for key,value in (
                ('reduce-coliseum-random','true'), ('decimal-scale','4'), ('stat-decimal-scale','8'),
                ('use-unique-ability-stacking-line','false'), ('OpponentPveAbilityAINodeChance','70'),
                ('era-overcharge-enabled','true'),
                ('OpponentColiseumAbilityAINodeChance','100'), ('ConditionPriorityDefaultTriggerValue','100000'),
                ('ConditionPriorityDefaultExpirationValue','100000'))]
            return {1:entries,10:[b'0.41.1:fixture']}
        session.rpc=rpc
        with patch.object(settings,'_read_metadata',wraps=settings._read_metadata) as metadata:
            _,report=coliseum.run(session,dict(captureSettings=True),lambda _:None)
        metadata.assert_called_once_with(session)
        self.assertIsNone(report['error'],report)
        self.assertEqual(session.calls,['GetInitialData','GetMetadata','GetInitialData'])
        self.assertEqual(report['battles'],0)
        self.assertTrue(report['results'][0]['reduceRandomness'])
        self.assertEqual(report['results'][0]['selectedSettingsSchema'],7)
        values=report['results'][0]['combatSettings']
        self.assertEqual((values['DecimalScale'],values['StatDecimalScale']),(4,8))
        self.assertIs(values['UseUniqueAbilityStackingLine'],False)
        self.assertIs(values['EraOverchargeEnabled'],True)
        self.assertEqual(values['OpponentColiseumAbilityAINodeChance'],100)
        self.assertEqual(values['ConditionPriorityDefaultTriggerValue'],100000)
        self.assertEqual(report['snapshotStats']['fallbacks'],0)


if __name__=='__main__':unittest.main()
