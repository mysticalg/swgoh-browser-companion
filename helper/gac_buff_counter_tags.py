"""Native provider/tier co-reported tags; no execution, counts or account access."""
import gzip
import json
from pathlib import Path

with gzip.open(Path(__file__).with_name('gac-buff-counter-tags.json.gz'), 'rt', encoding='utf8') as stream:
    CATALOGUE = json.load(stream)
if CATALOGUE.get('schema') != 1 or not CATALOGUE.get('version', '').startswith('0.41.1:'):
    raise ValueError('Unsupported native buff-counter tag catalogue')
DATA = CATALOGUE['providers']
PROVENANCE = dict(version=CATALOGUE['version'], sourceSha256=CATALOGUE['sourceSha256'],
                  qualification=CATALOGUE['qualification'])


def tags_for(provider, native_tier):
    """Intersected tags shared by every possible counter grant at this tier."""
    if not isinstance(provider, dict) or type(native_tier) is not int:
        return ()
    row = next((row for row in provider.get('tierEvidence', []) if row['tier'] == native_tier), None)
    return tuple(row['commonTags']) if row else ()


def eligible(provider, frozen_unit):
    """Exact frozen unit/skill/tier binding, not evidence a branch executed."""
    if not isinstance(provider, dict) or not isinstance(frozen_unit, dict) or not provider.get('skill'):
        return False
    base = frozen_unit.get('base') or str(frozen_unit.get('definition', '')).split(':')[0]
    skills = frozen_unit.get('skills')
    if base != provider.get('unit') or not isinstance(skills, dict):
        return False
    tier = skills.get(provider['skill'])
    return (type(tier) is int and tier in provider.get('supportedTiers', [])
            and provider.get('counter') in tags_for(provider, tier))


def resolve(counter_tag, provider_ability, frozen_unit):
    """Return the exact admitted provider and common tags, or None."""
    for provider in DATA.get(counter_tag, ()):
        if provider['ability'] == provider_ability and eligible(provider, frozen_unit):
            tier = frozen_unit['skills'][provider['skill']]
            return dict(unit=provider['unit'], ability=provider['ability'], kind=provider['kind'],
                        skill=provider['skill'], counter=counter_tag, nativeTier=tier,
                        tags=tags_for(provider, tier))
    return None
