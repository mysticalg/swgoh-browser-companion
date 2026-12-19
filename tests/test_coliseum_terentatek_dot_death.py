"""Seed8 exercises a genuine SOT death and native State36 in the weak party."""
from dataclasses import replace
from types import SimpleNamespace
import unittest

import test_coliseum_terentatek_runtime as fixture
from test_coliseum_upgrades import setUpModule


class TerentatekDotOpeningDeath(unittest.TestCase):
    def test_seed8_death_wait_completes_without_replaying_sot_and_serializes_actual_score(self):
        initial,squad = fixture.party()
        options = fixture.options()
        # The observed metadata enables Overcharge; this weak fixture has no
        # applied groups, so its native stats and seeded death remain fixed.
        self.assertIs(options['settings'].values['EraOverchargeEnabled'],True)
        battle = fixture.decode(fixture.native_battle())
        battle[1] = [8]  # The only input change from the sanitized weak fixture.
        report = fixture.runner.run(fixture.shared.encode_message(battle),squad,initial,
                                    fixture.shared.NOW,fixture.MISSION,**options)
        self.assertTrue(report['completedEncounter'],report['blockers'])
        self.assertEqual((report['encounterStatus'],report['score'],report['turns'],report['actions']),
                         (3,2234,12,25))
        runtime = report['runtime']
        opening_deaths = [row for row in runtime.trace if row.get('action') == 'native opening state executed'
                          and row.get('state') == 34 and row.get('boundary') == 'death-sequence']
        waits = [row for row in runtime.trace if row.get('action') == 'native opening state executed'
                 and row.get('state') == 36]
        self.assertTrue(opening_deaths)
        self.assertTrue(any(row.get('requestedState') == 36 for row in opening_deaths))
        self.assertEqual(len(waits),1)
        self.assertEqual(waits[0]['boundary'],'awaiting native idle state')
        self.assertTrue(all(key not in waits[0] for key in ('bound','draw','maximum')))
        # Wait36 must not dispatch the start-of-turn condition again or draw
        # another quota. Actual native death callbacks determine the terminal
        # transition; this test assigns no state, health, death or outcome.
        starts = sum(row.get('action') == 'native opening state executed' and row.get('state') == 34
                     for row in runtime.trace)
        self.assertEqual(sum(row.get('event') == 25 and 'recipient' in row for row in runtime.trace),starts)
        self.assertEqual(sum(row.get('action') == 'native random draw' and row.get('kind') == 'actionBudget'
                             for row in runtime.trace),starts)
        self.assertEqual(runtime.deaths['K2SO:LOANED'].effect,'generic_bleed_damage')
        self.assertTrue(runtime.deaths['K2SO:LOANED'].conditions_replayed)
        self.assertFalse(runtime._pending_death_lifecycle())
        self.assertEqual(runtime.turn_machine.immediate_state,42)

        source = options['settings']
        values = dict(fixture.settings._COMBAT_DEFAULTS,**source.values)
        values = {key:fixture.f32(value) if type(fixture.settings._COMBAT_DEFAULTS[key]) is float else value
                  for key,value in values.items()}
        settings = fixture.settings.CombatSettings(source.source_damage.version,source.metadata_version,
            values,source.source_damage.segmented_content_version)
        environment = SimpleNamespace(runtime=replace(source,values=values),window=options['event_window'],
            qualification=dict(qualified=True,sourceMission=fixture.qualification.qualified_missions('TERENTATEK')['DIFF01']))
        planned = dict(properCombat=True,combatReady=False,mission=dict(fixture.MISSION),squad=squad)
        value = fixture.finish.complete(dict(report,runtime=runtime._copy()),combat_settings=settings,
            finish_settings=options['finish_settings'],event_window=environment.window,
            **fixture.captures.providers(environment,planned,initial))
        payload = fixture.decode(value.payload)
        self.assertEqual(fixture.first(fixture.decode(fixture.first(payload,12)),2),report['score'])
        self.assertEqual(value.score,report['score'])
        self.assertFalse(value.can_submit)


if __name__ == '__main__':unittest.main()
