"""Offline bounded import of installed static GameData. No helper imports or RPCs.

Wire observations are explicit: root 4001 campaign, campaign 6 maps, map 6
difficulties, difficulty 2 nodes, node 4 missions; mission 9 encounters,
16 short-name key, 24 enemy PREVIEWS; encounter 19 identifier. Preview entries
are never treated as squad cells or assigned to encounters.
"""
import argparse, base64, gzip, hashlib, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 32 * 1024 * 1024
MODES = {'C01L': 'Light Side', 'C01D': 'Dark Side', 'C01H': 'Cantina'}
BASES = {'ANAKINKNIGHT', 'AHSOKATANO', 'DROIDEKA', 'ASAJVENTRESS'}

def sha(raw): return hashlib.sha256(raw).hexdigest()

def wire(raw):
    if len(raw) > LIMIT: raise ValueError('Static input exceeds 32 MiB bound')
    pos = 0; out = {}
    def vint():
        nonlocal pos
        value = 0
        for shift in range(0, 70, 7):
            if pos >= len(raw): raise ValueError('Truncated varint')
            b = raw[pos]; pos += 1; value |= (b & 127) << shift
            if b < 128: return value
        raise ValueError('Oversized varint')
    while pos < len(raw):
        tag = vint(); field = tag >> 3; kind = tag & 7
        if not field: raise ValueError('Zero field')
        if kind == 0: value = vint()
        elif kind in (1, 2, 5):
            length = vint() if kind == 2 else 8 if kind == 1 else 4
            if length > len(raw)-pos: raise ValueError('Truncated field')
            value = raw[pos:pos+length]; pos += length
        else: raise ValueError('Unsupported wire type')
        out.setdefault(field, []).append(value)
    return out

def text(row, tag):
    values = row.get(tag, [])
    if len(values) != 1 or not isinstance(values[0], bytes): raise ValueError(f'Expected unique text field {tag}')
    return values[0].decode('utf8')

def compile_catalogue(source, localization):
    if source.get('schema') != 1 or not source.get('version'): raise ValueError('Unknown source schema/version')
    result = []; seen = set()
    for record in source['missions']:
        raw = base64.b64decode(record['wire'], validate=True)
        if sha(raw) != record['sha256']: raise ValueError('Mission integrity mismatch')
        row = wire(raw); parts = record['id'].split(':')
        if len(parts) != 5 or parts[0] not in MODES or parts[1] != 'M01' or parts[3] not in ('4', '5') or text(row, 1) != parts[4]:
            raise ValueError('Mission outside bounded first-map scope')
        if record['id'] in seen: raise ValueError('Duplicate mission')
        seen.add(record['id'])
        name_key = text(row, 16); desc_key = text(row, 3)
        waves = [{'id': text(wire(e), 19), 'units': None} for e in row.get(9, [])]
        if not waves or len(waves) > 8 or len({w['id'] for w in waves}) != len(waves): raise ValueError('Ambiguous encounters')
        previews = []
        for p in row.get(24, []):
            p = wire(p); item = wire(p[1][0])
            previews.append({'definitionId': text(item, 1), 'portrait': text(p, 5), 'prefab': text(p, 6)})
        result.append({'id': record['id'], 'campaign': parts[0], 'mode': MODES[parts[0]], 'map': parts[1], 'node': parts[2],
            'difficulty': int(parts[3]), 'mission': parts[4], 'nameKey': name_key,
            'label': localization.get(name_key, name_key), 'descriptionKey': desc_key,
            'description': localization.get(desc_key, desc_key), 'waves': waves, 'enemyPreviews': previews,
            'nativePlayable': False, 'blockers': ['Per-wave enemy squad cells are absent from this static cache.',
                'Native stats, ability/effect execution, targeting, AI and entry eligibility are unimplemented.',
                'Campaign environments and most exact unit models are unavailable.'],
            'provenance': {'sourceSha256': source['campaignSource']['sha256'], 'missionSha256': record['sha256'],
                'wirePath': record['wirePath'], 'labelSource': 'helper/localization.json.gz (separately pinned; version not established)'}})
    if not 1 <= len(result) <= 48: raise ValueError('Mission count outside bound')
    bindings = []
    for record in source['modelUnits']:
        raw = base64.b64decode(record['wire'], validate=True)
        if sha(raw) != record['sha256']: raise ValueError('Unit integrity mismatch')
        unit = wire(raw); base = text(unit, 26)
        if base not in BASES or text(unit, 1) != base+':ONE_STAR': raise ValueError('Unexpected model identity')
        bindings.append({'baseId': base, 'definitionId': text(unit, 1), 'prefab': text(unit, 2),
            'name': localization.get(text(unit, 4), text(unit, 4)), 'sha256': record['sha256']})
    return {'schema': 1, 'version': source['version'], 'scope': 'M01 only; Light Side / Dark Side / Cantina; difficulty enums 4 and 5',
        'notice': 'Static campaign metadata, not unlocks or playable native combat. Enemy previews are not wave rosters. Local outcomes never affect server quests or accounts.',
        'sources': [source['campaignSource'], source['unitSource'], source['localizationSource']],
        'modelUnits': sorted(bindings, key=lambda r: r['baseId']), 'missions': sorted(result, key=lambda r: r['id'])}

def extract(cache):
    source = {'schema': 1, 'missions': [], 'modelUnits': []}
    # Exactly two allowlisted static chunks, read serially. No cache traversal,
    # credentials, HTTP cache, session data or game process access.
    for suffix, table in [('001BFFC000000000', 4001), ('0000003000000000', 1)]:
        paths = sorted(cache.glob('0.41.1*_'+suffix))
        if len(paths) != 1: raise ValueError('Expected one static chunk for '+suffix)
        path = paths[0]
        if path.stat().st_size > LIMIT: raise ValueError('Static chunk too large')
        raw = path.read_bytes(); version = path.name.rsplit('_', 1)[0]
        if source.get('version', version) != version: raise ValueError('Chunk version mismatch')
        source['version'] = version
        source['campaignSource' if table == 4001 else 'unitSource'] = {'path': 'installed GameData/'+path.name, 'sha256': sha(raw), 'bytes': len(raw)}
        for value in wire(raw).get(table, []):
            row = wire(value)
            if table == 1:
                if text(row, 26) in BASES and text(row, 1) == text(row, 26)+':ONE_STAR':
                    source['modelUnits'].append({'wire': base64.b64encode(value).decode(), 'sha256': sha(value)})
                continue
            campaign = text(row, 1)
            if campaign not in MODES: continue
            for mr in row.get(6, []):
                m = wire(mr)
                if text(m, 1) != 'M01': continue
                for gr in m.get(6, []):
                    g = wire(gr); difficulty = g.get(1, [None])[0]
                    if difficulty not in (4, 5): continue
                    for nr in g.get(2, []):
                        n = wire(nr)
                        for mission in n.get(4, []):
                            identifier = ':'.join([campaign, 'M01', text(n, 1), str(difficulty), text(wire(mission), 1)])
                            source['missions'].append({'id': identifier, 'wire': base64.b64encode(mission).decode(), 'sha256': sha(mission),
                                'wirePath': f'4001[{campaign}]/6[M01]/6[{difficulty}]/2[{text(n,1)}]/4[{text(wire(mission),1)}]'})
        del raw
    return source

def main():
    p = argparse.ArgumentParser(); p.add_argument('--cache', type=Path); p.add_argument('--check', action='store_true'); a = p.parse_args()
    loc_raw = (ROOT/'helper/localization.json.gz').read_bytes(); loc = json.loads(gzip.decompress(loc_raw))
    source_path = ROOT/'assets/manual-battle/campaign-source.json'
    source = extract(a.cache) if a.cache else json.loads(source_path.read_text())
    loc_source = {'path': 'helper/localization.json.gz', 'sha256': sha(loc_raw)}
    if a.cache: source['localizationSource'] = loc_source
    if source['localizationSource'] != loc_source: raise ValueError('Localization source changed')
    catalogue = compile_catalogue(source, loc)
    outputs = {source_path: source, ROOT/'assets/manual-battle/campaign-catalogue.json': catalogue}
    for path, data in outputs.items():
        content = json.dumps(data, indent=2, ensure_ascii=False)+'\n'
        if a.check:
            if path.read_text(encoding='utf8') != content: raise ValueError('Catalogue is stale: '+str(path))
        else:
            path.parent.mkdir(parents=True, exist_ok=True); path.write_text(content, encoding='utf8')
    print(json.dumps({'missions': len(catalogue['missions']), 'version': catalogue['version'], 'nativePlayable': 0}))

if __name__ == '__main__': main()
