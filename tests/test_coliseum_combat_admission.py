"""Exact captured boss references must all pass combat admission."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from test_coliseum_upgrades import setUpModule
import coliseum_combat_admission as admission
import journey_stats


class CombatAdmission(unittest.TestCase):
 def state(self):
  source=json.loads((Path(__file__).parent/'fixtures/coliseum-dryax-tier1.json').read_text(encoding='utf8'))
  return dict(battleType=11,playerCells=[],definitions=source['definitions'],encounters=source['enemyEncounters'])

 def test_every_actual_boss_reference_including_generic_passives_is_inspected(self):
  state=self.state();result=admission.inspect(state,{},b'',1797200000)
  actual={(row['definition'],ref['id']) for encounter in state['encounters'] for row in encounter['cells']
          for definition in state['definitions'] if definition['id']==row['definition']
          for ref in definition['abilityReferences']}
  self.assertEqual({(r['unit'],r['ability']) for r in result['abilities']},actual)
  self.assertTrue(any(r['ability']=='uniqueability_coliseumboss01' for r in result['abilities']))
  self.assertTrue(any(r['ability']=='uniqueability_coliseumboss_heroability01_era10_t1tot4' for r in result['abilities']))
  self.assertFalse(result['combatReady'])
  self.assertTrue(all(row['nativeKnown'] for row in result['enemyInputs']))
  self.assertTrue(all(row['nativeEraLevel']==10 for row in result['enemyInputs']))
  self.assertFalse(any(row['kind']=='enemy-input' for row in result['issues']))

 def test_reachable_later_branch_is_not_hidden_by_an_earlier_failure(self):
  original=admission.combat.catalogue()
  data=dict(original,effect=dict(original['effect']))
  for identity in ('uniqueability_coliseumboss01_modifydamage_incoming_CE','uniqueability_coliseumboss01_modifydamage_outgoing_CE'):
   data['effect'][identity]=dict(data['effect'][identity],type=999)
  issues=admission.graph_issues('uniqueability_coliseumboss01',-1,data=data,passive=True)
  ids={row.get('effect') for row in issues}
  self.assertIn('uniqueability_coliseumboss01_modifydamage_incoming_CE',ids)
  self.assertIn('uniqueability_coliseumboss01_modifydamage_outgoing_CE',ids)
  self.assertNotIn('uniqueability_coliseumboss01_points_set',ids)

 def test_incomplete_player_constructor_does_not_hide_enemy_mechanic_failures(self):
  unavailable=dict(units=[dict(base='SAWGERRERA',abilities=None)],blockers=['Loaned definition unavailable'])
  issue=dict(kind='effect',reason='fixture unavailable enemy effect')
  with patch.object(admission.coliseum_era_inputs,'resolve',return_value=unavailable),patch.object(admission,'graph_issues',return_value=[issue]):
   report=admission.inspect(self.state(),{},b'',1797200000)
  self.assertEqual(len(report['enemyInputs']),2)
  self.assertIn(issue,report['issues'])
  self.assertTrue(any(r.get('reason')=='Loaned definition unavailable' for r in report['issues']))

 def test_plain_owned_cells_cannot_bypass_era_stat_construction(self):
  from test_coliseum_era_inputs import fixture,squad,NOW
  from journey_state import adapt
  state=adapt(b'',squad(),battle_type=11)
  result=journey_stats.resolve(state,fixture())
  self.assertFalse(result['playerStatsReady'])
  self.assertIn('Era-aware',result['players'][0]['reason'])


if __name__=='__main__':unittest.main()
