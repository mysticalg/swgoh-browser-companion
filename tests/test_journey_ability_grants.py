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


    def order_fixture(self):
        definition = dict(abilityReferences=[dict(id='z',kind='special'),dict(id='locked',kind='special'),dict(id='a',kind='special'),dict(id='unique-z',kind='unique'),dict(id='unique-a',kind='unique')])
        active = {'unique-a':dict(kind='unique'),'a':dict(kind='special'),'unique-z':dict(kind='unique'),'z':dict(kind='special')}
        kwargs = dict(version='0.41.1:e3_sd4ruRxmH3SwIiNsItA',empty_grants=True,additional_abilities=(),equipped_mods=False,inherited_source=False,resumed=False)
        return definition, active, kwargs

    def test_base_context_order_filters_unlocks_without_dictionary_or_id_sorting(self):
        definition, active, kwargs = self.order_fixture()
        self.assertEqual(grants.ordinary_context_order(definition,active,**kwargs),dict(special=('z','a'),unique=('unique-z','unique-a')))

    def test_order_cannot_omit_unknown_grants_mods_additions_or_resume(self):
        definition, active, kwargs = self.order_fixture()
        for change in (dict(empty_grants=False),dict(empty_grants=None),dict(additional_abilities=None),dict(equipped_mods=None),dict(additional_abilities=('extra',)),dict(equipped_mods=True),dict(inherited_source=True),dict(resumed=True),dict(version='other')):
            with self.subTest(change=change),self.assertRaises(grants.UnsupportedAbilityGrants):
                grants.ordinary_context_order(definition,active,**dict(kwargs,**change))

    def test_context_order_rejects_duplicate_and_unlisted_current_contexts(self):
        definition, active, kwargs = self.order_fixture()
        active['unlisted'] = dict(kind='special')
        with self.assertRaises(grants.UnsupportedAbilityGrants):grants.ordinary_context_order(definition,active,**kwargs)
        del active['unlisted'];definition['abilityReferences'].append(dict(id='z',kind='special'))
        with self.assertRaises(grants.UnsupportedAbilityGrants):grants.ordinary_context_order(definition,active,**kwargs)


if __name__ == '__main__':unittest.main()
