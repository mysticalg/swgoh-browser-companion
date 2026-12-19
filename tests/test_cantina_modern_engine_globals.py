"""Focused original-byte/serialization/native arithmetic checks. Read-only sources."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from cantina_modern_engine_globals_probe import NativePE
from cantina_modern_engine_globals_export import emulate


class EngineEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = json.loads((ROOT / 'assets/cantina-modern-engine-globals/catalogue.json').read_text())
        cls.pe = NativePE()

    def test_exact_original_native_spans_and_icall_bindings(self):
        pe = self.pe
        self.assertEqual(hashlib.sha256(pe.raw).hexdigest(), self.cat['unityPlayer']['sha256'])
        binaries = {str(pe.path): pe.raw}
        for path in (ROOT / 'work/cantina-modern-engine-globals/native').glob('*.json'):
            span = json.loads(path.read_text())
            begin, end = int(span['beginRva'], 16), int(span['endRva'], 16)
            source = span['sourcePath']
            if source not in binaries:
                binaries[source] = Path(source).read_bytes()
            source_raw = binaries[source]
            self.assertEqual(hashlib.sha256(source_raw).hexdigest(), span['sourceSha256'])
            offset = int(span['fileOffset'], 16)
            raw = source_raw[offset:offset + end - begin]
            self.assertEqual(hashlib.sha256(raw).hexdigest(), span['spanSha256'], path.name)
            self.assertEqual(raw.hex(), span['bytesHex'])
        for pair in self.cat['internalCalls']:
            self.assertEqual(struct.unpack('<Q', pe.read(int(pair['functionPointerRva'], 16), 8))[0] - pe.base,
                             int(pair['functionRva'], 16))
            name_rva = struct.unpack('<Q', pe.read(int(pair['namePointerRva'], 16), 8))[0] - pe.base
            self.assertEqual(pe.read(name_rva, 160).split(b'\0')[0].decode(), pair['name'])
        with self.assertRaises(ValueError):
            pe.read(0x21f3bc8, 8)  # BSS must never be mistaken for original file constants.

    def test_original_arithmetic_not_generic_unity_constants(self):
        self.assertEqual(emulate(self.pe)['result'], [5, 1, 0, 1])
        for record in self.cat['nativeNumericalChecks']['fog'].values():
            self.assertEqual(emulate(self.pe, fog=record['input'])['result'], record['result'])

    def test_original_field_bytes_scene_and_metadata_guards(self):
        for source in self.cat['sources']:
            self.assertEqual(hashlib.sha256(Path(source['path']).read_bytes()).hexdigest(), source['sha256'])
        color = self.cat['projectColorSpace']
        source = next(s for s in self.cat['sources'] if Path(s['path']).name == 'globalgamemanagers')
        with open(source['path'], 'rb') as f:
            f.seek(color['fieldFileByteOffset'])
            self.assertEqual(f.read(4).hex(), color['fieldBytesHex'])
        enum = self.cat['colorSpaceEnum'];raw = Path(enum['metadataPath']).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), enum['metadataSha256'])
        for field in enum['fields']:
            self.assertEqual(raw[field['defaultByteOffset']:field['defaultByteOffset'] + 1].hex(), field['defaultByteHex'])
        self.assertEqual(hashlib.sha256((ROOT / 'assets/cantina-modern/scene-spec.json').read_bytes()).hexdigest(), self.cat['sceneSpecSha256'])


if __name__ == '__main__':
    unittest.main()
