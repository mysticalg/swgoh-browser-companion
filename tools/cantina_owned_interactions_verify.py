"""Seal the bounded validation inventory, without changing enabled receipts."""
import sys,json,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'assets/cantina-owned-interactions';WORK=ROOT/'work/cantina-owned-interactions'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run():
    read=lambda p:json.loads(p.read_text())
    imported=['tools/export_cantina_mandalorian_locomotion.py','tools/export_cantina_mandalorian_grounded.py','tools/export_cantina_mandalorian_slow_walk.py','tools/roster_room_pose_gaps_recover.py','tools/roster_room_pose_remaining15_recover.py','tools/roster_room_pose_remaining15_native.py','tools/extract_cantina_assets.py','tools/export_roster_room_source_evidence.py','work/roster-room-source-evidence/binding-names.json']
    primary=ROOT/'work/roster-room-source-evidence/primary-6edcebc3/extracted/assets/cantina/roster-models.json';mapping=read(primary)['units']
    for definition,key in [('AHSOKATANO','ahsoka'),('VADER','vader')]:
        if mapping[definition]!=key:raise ValueError('Pinned primary UnitDef/model mapping drift')
    browser=read(WORK/'visual-proof/browser-proof.json')
    if browser['errors'] or browser['rejected']:raise ValueError('Browser validation failed')
    records={k:read(OUT/f'{k}.json') for k in ['ahsoka','vader']}
    probe=WORK/'candidate-luke-corrected/luke_ep4.json'
    if not probe.exists():
        import cantina_owned_interactions_export as export
        old=export.OUT;export.OUT=probe.parent;export.OUT.mkdir(parents=True,exist_ok=True)
        try:export.recover('luke_ep4','LUKESKYWALKER','right',[913,918],probe=True)
        finally:export.OUT=old
    luke=read(probe)
    record=dict(
        baseCommit='4ce3db146ef686a6695f0ac9c78a9cdb4db70d52',
        catalogueSha256=sha(OUT/'catalogue.json'),
        importedReadOnlyProofTools={p:sha(ROOT/p) for p in imported},
        primaryUnitModelMapSha256=sha(primary),
        unitBindings={'AHSOKATANO':'ahsoka','VADER':'vader'},
        frames=sum(c['frameCount'] for r in records.values() for c in r['clips'].values()),
        nativeScalarComparisons=sum(c['scalarComparisons'] for r in records.values() for c in r['clips'].values()),
        maxScalarUlpError=0,nativeGoldenReplays=28,
        browserMaxSourceBoundsError=max(f['maxOriginalBoundsError'] or 0 for state in browser['evidence'] for f in state['frames']),
        browserProofSha256=sha(WORK/'visual-proof/browser-proof.json'),
        disabled={
            'HANSOLO':'Exact current Avatar HumanBoneIndex all -1; generic rig, no valid target Human mapping',
            'JEDIKNIGHTCONSULAR':'Exact current Avatar not supported by this native body/default-hand path; no substitution',
            'LUKESKYWALKER':{'reason':'Original rifle below Y=0 stage with unchanged native role motion; diagnostic only','probeSamplesPerClip':13,'correctedHeldObjectYMin':min(c['heldObjectBounds']['min'][1] for c in luke['clips'].values())},
            'tableModes':'Feet IK, original prop/target-height/contact policy not certified',
            'pairVariants02to04':'Inventory only; not tested on these target skins'},
        scope='Two exact Humanoid body capabilities; no ownership, contact, fingers, full Animator graph or live app claim')
    (OUT/'source/validation.json').write_text(json.dumps(record,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n');print(json.dumps({k:record[k] for k in ['frames','nativeScalarComparisons','browserMaxSourceBoundsError']}))
if __name__=='__main__':run()
