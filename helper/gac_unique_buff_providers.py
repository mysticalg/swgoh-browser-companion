"""Pinned native rare-buff providers, independent of sessions and quest counts.

DATA classifies real direct effect tags; no synthetic unique-buff wire tag is
introduced. Callers still own unused frozen-roster and battle admission, and
only saved server counters can confirm the Unique Buffs achievement advances.
"""
import gzip
import json
from pathlib import Path

with gzip.open(Path(__file__).with_name('gac-unique-buff-providers.json.gz'), 'rt', encoding='utf8') as stream:
    CATALOGUE = json.load(stream)
if CATALOGUE.get('schema') != 1 or not CATALOGUE.get('version', '').startswith('0.41.1:'):
    raise ValueError('Unsupported native rare-buff provider catalogue')

PROVIDERS = tuple(CATALOGUE['providers'])
ACTUAL_TAGS = frozenset(CATALOGUE['classificationTags'])
ALL_EFFECT_TAGS = frozenset(tag for provider in PROVIDERS for tag in provider['tags'])
PROVENANCE = dict(version=CATALOGUE['version'], sourceSha256=CATALOGUE['sourceSha256'],
                  qualification=CATALOGUE['qualification'])
DATA = {tag: [provider for provider in PROVIDERS if tag in provider['classifications']]
        for tag in sorted(ACTUAL_TAGS)}


def eligible(provider, frozen_unit):
    """Check exact locked native skill tier; this does not establish unusedness."""
    if not isinstance(provider, dict) or not isinstance(frozen_unit, dict):
        return False
    base = frozen_unit.get('base') or str(frozen_unit.get('definition', '')).split(':')[0]
    skills = frozen_unit.get('skills')
    if base != provider.get('unit') or not isinstance(skills, dict):
        return False
    tier = skills.get(provider.get('skill'))
    return type(tier) is int and tier in provider.get('supportedTiers', [])


def tags_for(provider, native_tier):
    """Exact direct-effect tags at the locked tier, including non-featcounter tags."""
    if not isinstance(provider, dict) or type(native_tier) is not int:
        return ()
    row = next((row for row in provider.get('tierEvidence', []) if row['tier'] == native_tier), None)
    return tuple(row['tags']) if row else ()


def providers_for(frozen_unit, tag=None):
    return [provider for provider in (PROVIDERS if tag is None else DATA.get(tag, ()))
            if eligible(provider, frozen_unit)]
