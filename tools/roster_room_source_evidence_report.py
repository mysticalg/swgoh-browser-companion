"""Summarize evidence limits and pin all imported native evaluation code."""
import json,sys
from pathlib import Path
sys.dont_write_bytecode=True
from export_roster_room_source_evidence import ROOT,OUT,sha,write
def main():
    c=json.loads((OUT/'catalogue.json').read_text());amb=[];fallback=[];unresolved=[];errors=[];definitions=set();pose_pending={}
    for key,row in c['models'].items():
        definitions.update(row['definitions']);signatures=[json.dumps(x['signature'],sort_keys=True) for x in row['semanticRenderers']]
        if len(set(signatures))!=len(signatures):amb.append(key)
        if 'envelope' in row['anatomy']['soleMethod'].lower() or 'envelope' in row['anatomy']['headMethod'].lower():fallback.append(key)
        p=json.loads((OUT/row['poseEvidence']['file']).read_text())
        if p.get('sourceZero',{}):
            if p['sourceZero']['unresolvedDirect']:unresolved.append(key)
        if row['poseEvidence']['pending']:pose_pending[key]=row['poseEvidence']['pending']
        errors.extend(x['sourcePositionRecoveryMaxError'] for x in p.get('originalSkinInputs',[]) if x.get('sourcePositionRecoveryMaxError') is not None)
    imports=['tools/extract_cantina_assets.py','tools/export_roster_models.py','tools/export_native_idles.py','tools/export_cantina_mandalorian_locomotion.py','tools/export_cantina_mandalorian_grounded.py']
    write(OUT/'source/verification.json',dict(catalogueSha256=sha((OUT/'catalogue.json').read_bytes()),importedReadOnlyModules={name:sha((ROOT/name).read_bytes()) for name in imports},engine=dict(sha256='3b2f029955ee8fe5db452ef46ac61284a1fd805f9406cb9346f6ddccdc90a324',use='Bounded whitelisted Unicorn arithmetic only; no native DLL load or game process',rvas=['BB33C0','BB35A0','BB38F0','BD6F10']),nativeEvaluationLimit='One zero-time default single state, first 55 body muscles via original native code. Remaining finger muscles are preserved as input; default Avatar fingers are NOT certified clip-driven output. Exact generic channels are separate. No graph/blend/loop/full-Animator parity.',definitionBindings=len(definitions),ambiguousRendererSignatures=amb,bodyEnvelopeProbeFallback=fallback,unresolvedDirectBindings=unresolved,poseEvaluationPending=pose_pending,maxRecoveredOriginalPositionError=max(errors),maxReferenceBoneError=max(r['proof']['referenceBoneMaxError'] for r in c['models'].values()),maxReferenceInverseBindError=max(r['proof']['inverseBindMaxError'] for r in c['models'].values()),maxNativePositionReconstructionError=max(r['proof']['nativeReconstructionMaxError'] for r in c['models'].values())))
    print(json.dumps(dict(models=len(c['models']),definitions=len(definitions),ambiguousRenderers=amb,envelopeFallback=len(fallback),unresolvedDirect=len(unresolved),maxOriginalPositionRecoveryError=max(errors)),indent=2))
if __name__=='__main__':main()
