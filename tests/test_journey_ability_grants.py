"""Ordinary definition-grant provenance; no native execution/account calls."""
import sys, unittest
from pathlib import Path
from copy import deepcopy
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_ability_grants as grants


class NativeGrantTests(unittest.TestCase):
    def inputs(self):
        data = dict(version='0.41.1:e3_sd4ruRxmH3SwIiNsItA', ability={
            'base': dict(effectReference=[dict(id='plain')], tier=[dict(effectReference=[dict(id='grant')])]),
            'future': dict(effectReference=[dict(id='plain')])},
            effect=dict(plain=dict(type=17), grant=dict(type=19)))
        definitions = dict(a=dict(abilityReferences=[dict(id='base')]), b=dict(abilityReferences=[dict(id='future')]))
        state = dict(playerCells=[dict(definition='a')], encounters=[dict(cells=[]),dict(cells=[dict(definition='b')])])
        return state, definitions, data

    def test_only_base_direct_effects_are_collected_not_tiers_or_children(self):
        state, definitions, data = self.inputs()
        data['effect']['plain']['effectReference'] = [dict(id='grant')]
        self.assertTrue(grants.empty_ordinary_collector(state, definitions, data))

    def test_even_future_encounter_unit_direct_grant_prevents_empty_proof(self):
        state, definitions, data = self.inputs()
        data['ability']['future']['effectReference'] = [dict(id='grant')]
        self.assertFalse(grants.empty_ordinary_collector(state, definitions, data))

    def test_unknown_effect_definition_and_inheritance_are_guarded(self):
        for mutate in (lambda s,d,c:c['effect'].pop('plain'),
                       lambda s,d,c:s['playerCells'][0].update(inheritedSource='unknown'),
                       lambda s,d,c:d['a']['abilityReferences'][0].update(inheritMappingId='mapping'),
                       lambda s,d,c:c.update(version='other')):
            state, definitions, data = self.inputs(); mutate(state,definitions,data)
            with self.assertRaises(grants.UnsupportedAbilityGrants): grants.empty_ordinary_collector(state, definitions, data)


if __name__ == '__main__':unittest.main()
