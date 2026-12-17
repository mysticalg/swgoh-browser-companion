"""Original static roster evidence; no accounts, helper imports or game calls."""
import copy
import gzip
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('manual_roster_extract', ROOT / 'tools/extract_manual_roster.py')
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def field(tag, value):
    def vint(number):
        number &= (1 << 64) - 1
        raw = bytearray()
        while number > 127:
            raw.append((number & 127) | 128); number >>= 7
        raw.append(number)
        return bytes(raw)
    if isinstance(value, str):
        value = value.encode()
    if isinstance(value, int):
        return vint(tag * 8) + vint(value)
    return vint(tag * 8 + 2) + vint(len(value)) + value


class NativeRosterDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / 'assets/manual-battle/roster-native.json').read_text(encoding='utf8'))

    def test_current_native_all_character_scope_and_exact_identities(self):
        self.assertEqual(459, len(self.data['units']))
        self.assertEqual(27, len(self.data['missions']))
        self.assertEqual(1869, len(self.data['abilities']))
        self.assertEqual(1625, len(self.data['skills']))
        self.assertFalse(self.data['nativePlayable'])
        self.assertEqual([], self.data['missingAbilityIds'])
        self.assertEqual([], self.data['missingSkillIds'])
        for base, unit in self.data['units'].items():
            self.assertEqual(base, unit['baseId'])
            self.assertEqual(1, unit['combatType'])
            self.assertTrue(all(identity.split(':')[0] == base for identity in unit['definitionIds']))
            self.assertIn(unit['definitionId'], unit['definitionIds'])
            self.assertNotIn('owned', unit)
            self.assertNotIn('stats', unit)
            self.assertEqual({'neutral': 1, 'light': 2, 'dark': 3}[unit['alignment']], unit['forceAlignment'])
            for reference in unit['abilityReferences']:
                self.assertIn(reference['id'], self.data['abilities'])
            for reference in unit['skillReferences']:
                self.assertIn(reference['id'], self.data['skills'])

    def test_exact_local_models_and_portrait_fallback_no_b1_substitution(self):
        models = {base: unit['modelKind'] for base, unit in self.data['units'].items() if unit['modelKind']}
        self.assertEqual({'ANAKINKNIGHT': 'anakin', 'AHSOKATANO': 'ahsoka',
                          'ASAJVENTRESS': 'ventress', 'DROIDEKA': 'droideka'}, models)
        self.assertEqual('unit.char_b1_battledroid_pre', self.data['units']['B1BATTLEDROIDV2']['prefab'])
        self.assertIsNone(self.data['units']['B1BATTLEDROIDV2']['modelKind'])
        portraits = 0
        for unit in self.data['units'].values():
            if unit['portrait']:
                portraits += 1
                path = ROOT / unit['portrait'].lstrip('/')
                self.assertTrue(path.is_file())
                self.assertEqual(unit['portraitKey'] + '.webp', path.name)
        self.assertEqual(441, portraits)
        self.assertIsNone(tool.local_portrait('../unrelated'))

    def test_native_categories_preserve_rarity_variant_differences(self):
        variants_found = 0
        for unit in self.data['units'].values():
            self.assertTrue(set(unit['commonCategories']) <= set(unit['categories']))
            for identity, categories in unit['categoryVariants'].items():
                variants_found += 1
                self.assertIn(identity, unit['definitionIds'])
                self.assertTrue(set(unit['commonCategories']) <= set(categories))
        self.assertGreater(variants_found, 0)

    def test_native_entry_side_and_minima_from_exact_current_missions(self):
        old = json.loads(gzip.decompress((ROOT / 'helper/campaign-entry.json.gz').read_bytes()))
        for identity, mission in self.data['missions'].items():
            campaign = identity.split(':')[0]
            expected = {'C01L': ('light', 2), 'C01D': ('dark', 3), 'C01H': ('neutral', 1)}[campaign]
            self.assertEqual(expected, (mission['alignment'], mission['forceAlignment']))
            self.assertEqual(1, mission['combatType'])
            self.assertFalse(mission['supplied'])
            self.assertFalse(mission['accountEligibilityKnown'])
            self.assertFalse(mission['nativePlayable'])
            first = copy.deepcopy(mission['requirements'][0])
            self.assertEqual([], first.pop('unknownFields'))
            self.assertEqual(old[identity]['requirements'][0], first)
            if campaign != 'C01H':
                self.assertEqual(['alignment_' + expected[0]], mission['requirements'][1]['categoryId'])
                self.assertEqual('CampaignNode.forceAlignment6', mission['requirements'][1]['inheritedFrom'])
            else:
                self.assertEqual(1, len(mission['requirements']))

    def test_native_cooldown_skill_binding_and_no_execution_claim(self):
        special = self.data['abilities']['specialability_anakinknight01']
        self.assertEqual((3, 1), (special['cooldown'], special['cooldownType']))
        self.assertEqual(7, len(special['tier']))
        self.assertTrue(all(tier['cooldownMaxOverride'] == 3 for tier in special['tier']))
        self.assertEqual('specialability_anakinknight01', self.data['skills']['specialskill_ANAKINKNIGHT01']['abilityId'])
        for ability in self.data['abilities'].values():
            self.assertFalse(ability['executionSupported'])
            self.assertIn(ability['cooldownType'], (1, 2))
            self.assertIsInstance(ability['cooldown'], int)
            self.assertLessEqual(len(ability['name']), 256)

    def test_source_fingerprints_and_native_declarations_are_current(self):
        for source in self.data['sources'] + self.data['codeEvidence']:
            if source['path'].startswith('helper/'):
                raw = (ROOT / source['path']).read_bytes()
                self.assertEqual(source['sha256'], tool.native.sha(raw))
                self.assertEqual(source['bytes'], len(raw))
        types = self.data['nativeDeclarations']['types']
        self.assertIn('ForceAlignment', types['CampaignNode']['fields'])
        self.assertIn('EntryCategoryAllowed', types['CampaignNodeMission']['fields'])
        self.assertIn('MinimumUnitLevel', types['EntryCategoryAllowed']['fields'])
        self.assertEqual(4, len([source for source in self.data['sources'] if source['path'].startswith('installed GameData/')]))

    def test_decoder_rejects_ambiguous_or_wrong_wire_fields(self):
        schema = json.loads(gzip.decompress((ROOT / 'helper/battle-wire-schema.json.gz').read_bytes()))
        for raw in [field(1, 'one') + field(1, 'two'), field(1, 10)]:
            with self.assertRaises(ValueError):
                tool.schema_message(raw, 'Ability', schema)
        parsed = tool.schema_message(field(1, 'synthetic') + field(999, 'opaque'), 'Ability', schema)
        self.assertEqual('synthetic', parsed['id'])
        self.assertEqual(999, parsed['unknownFields'][0]['tag'])
        self.assertNotIn('opaque', json.dumps(parsed))
        entry = tool.decode_entry(field(2, 5) + field(9, -1) + field(7, 1))
        self.assertEqual(-1, entry['maximumReinforcement'])
        self.assertEqual(1, entry['minimumUnitLevel'])

    def test_serial_installed_regeneration_matches_committed_asset(self):
        check = subprocess.run([sys.executable, '-B', 'tools/extract_manual_roster.py', '--check'],
                               cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(0, check.returncode, check.stderr)


if __name__ == '__main__':
    unittest.main()
