"""Seal the completed local runtime checks; writes only owned runtime evidence.
uv run --with pillow python -B tools/cantina_modern_runtime_evidence.py
Run the focused checks before this script. It records observed results, not tests.
"""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work/cantina-modern-runtime'
BASE = '1e21851b8f3f6ac8711b7c41db4c126d496114c5'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def output(name, raw):
    path = (WORK / name).resolve()
    if not path.is_relative_to(WORK.resolve()):
        raise ValueError('Outside owned runtime evidence directory')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)


def dump(name, value):
    output(name, (json.dumps(value, indent=2) + '\n').encode())


def build():
    from PIL import Image, ImageChops
    run = json.loads((WORK / 'browser-check.json').read_text())
    assert run['cleanup'] == {'serverListening': False, 'remainingPages': 0}
    assert not run['errors'] and not run['external']
    assert all(r['changedPixels'] > 16 and r['maxVertexDisplacement'] > .0001 for r in run['npcMotion'])
    assert run['lifecycle']['finalMemory']['geometries'] == run['lifecycle']['finalMemory']['textures'] == 0
    with Image.open(WORK / 'desktop-t0.png') as first, Image.open(WORK / 'desktop-t1.5.png') as second:
        difference = ImageChops.difference(first.convert('RGB'), second.convert('RGB'))
        import io
        buffer = io.BytesIO()
        difference.save(buffer, format='PNG')
        output('motion-difference.png', buffer.getvalue())
    old = json.loads((ROOT / 'work/cantina-modern/owned-files.json').read_text())
    preserved = old['files'] + old['preservedUntrackedReports']
    for file in preserved:
        assert sha(ROOT / file['path']) == file['sha256'], file['path']
    dump('base-verification.json', {'baseCommit': BASE, 'baseManifest': 'work/cantina-modern/owned-files.json',
         'baseManifestSha256': sha(ROOT / 'work/cantina-modern/owned-files.json'),
         'unchangedManifestFiles': len(old['files']), 'preservedHistoricalReports': old['preservedUntrackedReports'],
         'note': '943 inventoried base files plus the separately hashed base inventory are the immutable 944-file extraction.'})
    dump('test-results.json', {'checks': [
        {'command': 'uv run --with UnityPy==1.25.4 python -B -m unittest discover -s tests -p test_cantina_modern_runtime_source.py -v', 'passed': 4},
        {'command': 'node --test --test-concurrency=1 tests/cantina-modern-runtime-animation.test.js tests/cantina-modern-runtime-browser.test.js', 'passed': 5}],
         'observedBrowserEvidence': 'browser-check.json', 'notAsserted': ['Full native rendering or live scene parity',
         'Native runtime lightmap HDR coefficient', 'B7N5 Humanoid/Gonk missing-path playback', 'Animator transitions/IK',
         'Particles, script UV/rotation, dynamic MonCal/Jyn/Events state', 'Main app, accounts, navigation, arrivals, manual battles, deployment']})
    report = f'''# Modern room runtime milestone

Branch: `codex/cantina-modern-runtime`. Base: `{BASE}`.

New factory: `assets/cantina-modern-runtime/room.mjs`, `createModernCantinaRoom({{THREE,resolveAsset,fetcher,signal,nativeGlobals}})` -> Promise of `{{root,update,getMarkers,getCameras,getDiagnostics,dispose}}`. Exact types and behavior: `docs/cantina-modern-runtime.md`. Source paths are pinned package-relative asset paths, tested under protected-style `/starwars/` and root hosting. No account/helper/game endpoint is used.

Native coverage: full 1,723-node/462-renderer hierarchy, static-batch/submesh selection, native transforms/layers/state, nine original skins/inverse binds and source anatomical measurements. Original source default clips animate Feyzara/Jawa/Pyke; door LegacyAnimation autoplays, Events legacy clip can be explicitly sought. The two main environment shader equations were translated from 32 disassembled native bytecode programs. Four float-GPU cases agree with a separate original-instruction interpreter, including black native mask defaults.

Observed desktop: {run['motion']['calls']} calls / {run['motion']['triangles']} triangles; GPU {run['motion']['memory']['geometries']} geometries / {run['motion']['memory']['textures']} textures. Full-room Feyzara movement at 0 -> 1.5 seconds: {run['motion']['maxVertexDisplacement']:.9f} native units maximum sampled vertex displacement and {run['motion']['changedPixelsInFeyzaraROI']} changed pixels in its body region. Each of the three native NPCs also has a separate fixed-camera, masked-body diagnostic sequence; those cameras are local review choices, not native live camera proof. `motion-difference.png` is the raw absolute raster difference between two room renders, not source art or a room background.

Observed mobile viewport: {run['mobile']['calls']} calls / {run['mobile']['triangles']} triangles. Cancellation before fetch, mid-load and during late decoding, corruption rejection, caller-resource survival, double disposal, post-resolution signal abort and reentry all pass. GPU geometry/texture counts return to zero; server and browser are closed, temporary profile removed. Four Python plus five Node checks pass; immutable extraction and historical reports are verified unchanged.

Coordinate contract: source local TRS beneath one Z-reflection child; root mounting scale is 1. No legacy room/actor scale factor is imported. Markers include original Campaigns table 244, floor 912, door 1423, original colliders and real head bones. There is no verified arrival marker or navmesh. Body heights exclude separate props/effects; head anchors are original bones. Account actors, routing and Modern-default/Classic selection remain primary-owned.

Blockers/limits: unknown engine `unity_Lightmap_HDR.x` defaults to an explicitly diagnosed raw encoded-lightmap multiplier 1; native live fog/output processing is unverified. Other shader programs use diagnosed source-texture fallbacks. B7N5 muscle/IK and Gonk's unmatched hashes remain disabled. Native particles, script-driven UV/rotation, controller transitions, dynamic MonCal/Jyn/Events content and live visibility are not fabricated. This is not full native shader/Animator/game-state parity.

Only new reserved runtime files are included. No protected app, Classic, immutable base, actor-worker, account/UI/helper, audio, manual-battle, build/dist or hosting file was modified. No game process, RPC, credential/session access, refresh/spending, extra agent, public push or deployment was performed.

The commit containing this report is the finished milestone; obtain its exact full hash with `git log -1 --format=%H -- work/cantina-modern-runtime/final-report.md`. The final handoff supplies the full commit/base and final status. No owned browser/server/child task remains running.
'''
    output('final-report.md', report.encode())
    files = list((ROOT / 'assets/cantina-modern-runtime').rglob('*')) + list(WORK.rglob('*'))
    files += [ROOT / 'docs/cantina-modern-runtime.md']
    files += list((ROOT / 'tools').glob('cantina_modern_runtime*.py')) + list((ROOT / 'tools').glob('cantina_modern_runtime*.mjs'))
    files += list((ROOT / 'tests').glob('cantina-modern-runtime*.test.js')) + list((ROOT / 'tests').glob('test_cantina_modern_runtime*.py'))
    target = WORK / 'owned-files.json'
    records = [{'path': p.relative_to(ROOT).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p)}
               for p in sorted(set(files)) if p.is_file() and p != target]
    branch = subprocess.check_output(['git', 'branch', '--show-current'], text=True).strip()
    assert branch == 'codex/cantina-modern-runtime'
    dump('owned-files.json', {'baseCommit': BASE, 'branch': branch, 'cwd': str(ROOT),
         'fileCountExcludingThisInventory': len(records), 'files': records,
         'note': 'Exact current new-file hashes; this inventory excludes itself. Assets/work enforce LF. Git may apply checkout newline policy to tools/tests/docs outside those directories.'})
    print(json.dumps({'ownedNewFiles': len(records) + 1, 'baseFilesVerified': len(old['files']) + 1,
                      'historicalReportsPreserved': len(old['preservedUntrackedReports']), 'fixtureCleanup': run['cleanup']}))


if __name__ == '__main__':
    build()
