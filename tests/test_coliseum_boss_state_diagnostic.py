"""Safe selected native boss-state evidence; no session/account operations."""
from dataclasses import dataclass
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
import coliseum_combat_inputs as capture
import coliseum_settings as settings
from protocol import field


def initial(*records):
    return {1:[b'PRIVATE_PLAYER'],4:[b'PRIVATE_OVERRIDE'],84:[field(1,'ERA11_ROGUEONE')+
        field(2,b''.join(field(1,row) for row in records))+field(3,b'PRIVATE_UNIT_STATUS')]}


class BossStateDiagnostic(unittest.TestCase):
    def test_native_id_current_index_and_best_score_are_read_at_exact_tags(self):
        state=initial(field(1,'TERENTATEK')+field(2,3)+field(6,2234)+field(29,b'PRIVATE_EXTENSION'))
        value=capture.boss_state_records(state)
        self.assertEqual(value['records'],[dict(id='TERENTATEK',currentTier=3,bestTierScore=2234,
            fieldCounts={'1':1,'2':1,'6':1,'29':1})])
        self.assertEqual(value['eraId'],'ERA11_ROGUEONE')
        self.assertEqual(value['eraFieldCounts'],{'1':1,'2':1,'3':1})
        self.assertEqual(value['coliseumFieldCounts'],{'1':1})
        self.assertEqual(value['errors'],[])
        self.assertNotIn('PRIVATE',json.dumps(value))

    def test_absent_native_integer_defaults_are_distinct_from_absent_boss_records(self):
        value=capture.boss_state_records(initial(field(1,'TERENTATEK')))
        self.assertEqual(value['records'],[dict(id='TERENTATEK',currentTier=0,bestTierScore=0,fieldCounts={'1':1})])
        absent=capture.boss_state_records(initial())
        self.assertEqual((absent['bossRecordCount'],absent['records']),(0,[]))
        self.assertEqual(absent['errors'],[])

    def test_unknown_safe_boss_id_is_retained_for_lookup_diagnosis(self):
        value=capture.boss_state_records(initial(field(1,'ERA11_TERENTATEK')+field(2,1)+field(6,14000)))
        self.assertEqual(value['records'][0]['id'],'ERA11_TERENTATEK')
        self.assertEqual(value['records'][0]['bestTierScore'],14000)

    def test_repeated_or_malformed_selected_fields_are_reported_without_raw_values(self):
        value=capture.boss_state_records(initial(field(1,'TERENTATEK')+field(2,1)+field(2,2)+field(6,b'PRIVATE')))
        self.assertIsNone(value['records'][0]['currentTier'])
        self.assertIsNone(value['records'][0]['bestTierScore'])
        self.assertTrue(value['errors'])
        self.assertNotIn('PRIVATE',json.dumps(value))

    def test_settings_capture_includes_projection_without_another_read_or_battle(self):
        @dataclass
        class Source:version:str='fixture'
        session=SimpleNamespace(_initial=initial(field(1,'TERENTATEK')+field(6,3286)))
        metadata=dict(schema=7,metadataVersion='fixture-version')
        constants=SimpleNamespace(player_auto_targeting_tactic_type='fixture-tactic',
            player_auto_targeting_weight_set_id='fixture-weights',reduce_coliseum_random=True)
        profile=dict(serverTime=123)
        with patch.object(settings,'_read_metadata',return_value=metadata) as read, \
             patch.object(settings,'resolve',return_value=constants), \
             patch.object(settings,'resolve_source_damage_settings',return_value=Source()), \
             patch.object(settings,'resolve_combat_settings',return_value=SimpleNamespace(values={})), \
             patch.object(settings,'resolve_finish_settings',return_value=SimpleNamespace(values={})):
            actual,report=capture.capture_settings(session,profile,None)
        self.assertIs(actual,profile)
        read.assert_called_once_with(session)
        self.assertEqual(report['battles'],0)
        self.assertEqual(report['results'][0]['bossStateRecords']['records'][0]['bestTierScore'],3286)


if __name__ == '__main__':unittest.main()
